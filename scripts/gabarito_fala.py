#!/usr/bin/env python3
"""Gabarito de FALA (frente Seth viva, F1; spec redesign/inovacao/SETH-VIVA-NUANCE-SPEC.md). So texto, modelo local; mede os itens 2, 4 e 8 por turno.
CRITERIO declarado antes de medir: com o aviso de sistema do canal de voz (v0) e com v0+frase de fala viva (v1), em 12 falas do Humano:
 (8) resposta <=25 palavras; (4) no maximo 1 pergunta e ela <=15 palavras; (2) nas falas AFIRMATIVAS, a 1a frase tem <=5 palavras e reusa >=1 palavra de 4+ letras da fala.
 v1 so vale se passar >=90% em (8) e (4) e >=70% em (2), e nao ficar pior que v0 em nenhum. Itens 1,3,5,9 (rosto, full-duplex) NAO sao medidos aqui: exigem audio/imagem.
Uso: gabarito_fala.py [--selftest] [--modelo qwen3.5-9b-64k]"""
import json, re, sys, urllib.request
sys.path.insert(0, "redesign/sentidos")
FALAS = [("Hoje terminei o relatorio da auditoria e estou cansado.", 1), ("Acho que o painel esta confuso demais.", 1),
         ("Quero que o sistema suba sozinho no boot.", 1), ("A barra lateral minimizada esta quebrada.", 1),
         ("Estou pensando em usar a plataforma da Nuance.", 1), ("O recall da busca ficou muito baixo.", 1),
         ("Como esta a saude do sistema agora?", 0), ("Qual modelo voce recomenda para a rotulagem?", 0),
         ("Pode explicar o que e o P-29?", 0), ("Preciso decidir entre duas opcoes de memoria.", 1),
         ("Nao entendi o que a auditoria vai fazer.", 1), ("Fala o que falta na fila.", 0)]
V1 = (" Fale como numa conversa: comece com uma reacao de ate cinco palavras que repita uma palavra dita pelo usuario; depois no maximo uma frase; "
      "total ate vinte palavras; no maximo uma pergunta curta.")

V2 = (" Fale como numa conversa: comece com uma reacao de ate cinco palavras, terminada em PONTO (nunca em interrogacao), que repita uma palavra dita pelo usuario; "
      "depois no maximo uma frase; total ate vinte palavras; faca uma pergunta so quando faltar algo, e no maximo uma, curta.")

def palavras(t): return re.findall(r"\w+", t, re.U)
def frases(t): return [f.strip() for f in re.split(r"(?<=[.!?])\s+", t.strip()) if f.strip()]

def medir(fala, afirmativa, resp):
    fs = frases(resp); perg = [f for f in fs if f.endswith("?")]
    r = {"i8": len(palavras(resp)) <= 25, "i4": len(perg) <= 1 and all(len(palavras(q)) <= 15 for q in perg)}
    if afirmativa:
        alvo = {p.lower() for p in palavras(fala) if len(p) >= 4}
        r["i2"] = bool(fs) and len(palavras(fs[0])) <= 5 and any(p.lower() in alvo for p in palavras(fs[0]) if len(p) >= 4)
    return r

def chamar(modelo, sistema, fala):
    corpo = {"model": modelo, "stream": False, "think": False, "options": {"temperature": 0.3, "num_predict": 160},
             "messages": [{"role": "system", "content": sistema}, {"role": "user", "content": fala}]}
    req = urllib.request.Request("http://127.0.0.1:11434/api/chat", data=json.dumps(corpo).encode(), headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=180))["message"]["content"].strip()

def rodar(modelo):
    from canal_voz import AVISO_SISTEMA
    out = {}
    for nome, s in (("v0", AVISO_SISTEMA), ("v1", AVISO_SISTEMA + V1), ("v2", AVISO_SISTEMA + V2)):
        tot = {"i8": [0, 0], "i4": [0, 0], "i2": [0, 0]}
        for fala, af in FALAS:
            for k, v in medir(fala, af, chamar(modelo, s, fala)).items(): tot[k][0] += v; tot[k][1] += 1
        out[nome] = {k: f"{a}/{n}" for k, (a, n) in tot.items()}; out[nome + "_pct"] = {k: round(100 * a / n) for k, (a, n) in tot.items()}
    return out

def selftest():
    assert medir("O painel esta confuso demais.", 1, "Confuso mesmo. Quer ver o mapa?") == {"i8": True, "i4": True, "i2": True}
    assert not medir("x", 0, " ".join(["palavra"] * 26))["i8"]
    assert not medir("x", 0, "Qual? Por que? Como?")["i4"]
    assert not medir("O painel esta confuso demais.", 1, "Entendi, isso realmente parece complicado.")["i2"]
    print("selftest ok")

if __name__ == "__main__":
    a = sys.argv[1:]
    if "--selftest" in a: selftest(); sys.exit(0)
    print(json.dumps(rodar(a[a.index("--modelo") + 1] if "--modelo" in a else "qwen3.5-9b-64k"), indent=1))
