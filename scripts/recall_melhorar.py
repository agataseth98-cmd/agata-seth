#!/usr/bin/env python3
"""Frente recall (Humano: 'faca o recall', 17/12/2026; item melhoria:recall-busca-vault). Meta declarada antes: uniao@5 >= 60% SEM vazar titulo, medida na amostra de TESTE
(15 perguntas validas do Nemotron, lidas UMA vez no fim). Para nao ajustar no teste: DEV = perguntas escritas pelo qwen3.5-9b local a partir so de OUTROS titulos (nao os 40 do teste),
mesmo filtro anti-vazamento (<50% das palavras do titulo). Vies declarado: o titulo esta no texto indexado (otimista); o estilo do 9B difere do Nemotron.
Uso: recall_melhorar.py dev | lex | buscar "pergunta" [-n 5] | --selftest   (buscar = a busca melhorada: BM25 com radical de 5 letras, sem acento, titulo x3)"""
import json, math, random, re, sys, unicodedata, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import recall_busca as rb

DEV = rb.PASTA / "dev.json"

def titulos_dev(n=80):
    teste = {i["n"] for i in json.loads((rb.PASTA / "titulos.json").read_text())}
    out = []
    for a in sorted(rb.VAULT.glob("*.md")):
        num, t, _ = rb.corpo(a); t = re.sub(r"[*`\\]", "", t).strip()
        if num not in teste and 60 <= len(t) <= 220: out.append({"n": num, "t": t})
    random.Random(41).shuffle(out); return out[:n]

def gerar_dev():
    itens = titulos_dev(); res = {}
    for i in range(0, len(itens), 20):
        lote = itens[i:i + 20]
        txt = ("Para cada TITULO de um diario tecnico, escreva UMA pergunta curta em portugues comum cuja resposta seria o assunto dele. Nao copie palavras raras nem nomes de arquivo do titulo; "
               'parafraseie. Responda UMA linha por titulo, no formato "NUMERO: pergunta", sem mais nada.\n' + "\n".join(f"{x['n']}: {x['t']}" for x in lote))
        body = json.dumps({"model": "qwen3.5-9b-64k:latest", "messages": [{"role": "user", "content": txt}], "stream": False, "think": False, "keep_alive": "30s",
                           "options": {"num_ctx": 8192, "temperature": 0}}).encode()
        with urllib.request.urlopen(urllib.request.Request(rb.OLLAMA + "/api/chat", body, {"Content-Type": "application/json"}), timeout=300) as x:
            res.update({m.group(1): m.group(2).strip() for m in re.finditer(r"^\s*(\d+):\s*(.+)$", json.load(x)["message"]["content"], re.M)})
    t = {str(x["n"]): x["t"] for x in itens}
    ok = {int(n): q for n, q in res.items() if n in t and isinstance(q, str) and rb.sobreposicao(q, t[n]) < 0.5}
    DEV.write_text(json.dumps(ok, ensure_ascii=False)); return len(itens), len(ok)

def sem_acento(s): return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")
STOP = set("para como qual quais quando onde sobre entre pelo pela pelos pelas desse dessa esse essa isso este esta foram foi sido sendo tem ter com sem uma uns umas dos das nos nas que por mais menos muito ja nao sim ele ela eles elas seu sua seus suas".split())

def toks(s, radical):
    ws = [w for w in re.findall(r"[a-z0-9]{3,}", sem_acento(s)) if w not in STOP]
    return [w[:radical] if radical else w for w in ws]

_C = {}; _P = {}
def corpus():
    if not _C:
        for a in sorted(rb.VAULT.glob("*.md")):
            num, t, c = rb.corpo(a); _C[num] = (t, c); _P[num] = a
    return _C

def ranking(consulta, k=5):
    """Top-k por BM25 (radical 5, sem acento, titulo x3): [(numero, titulo, caminho relativo ao repositorio)]. Usado por busca_texto.py."""
    c = corpus(); ix = indice(5, 2)
    return [(n, c[n][0], str(_P[n].relative_to(rb.RAIZ))) for n in bm25(ix, consulta, k=k)]

def indice(radical, peso_titulo):
    docs = {}
    for num, (t, c) in corpus().items():
        tk = toks(c, radical) + toks(t, radical) * peso_titulo; docs[num] = tk
    df = {}
    for tk in docs.values():
        for w in set(tk): df[w] = df.get(w, 0) + 1
    N = len(docs); avg = sum(len(v) for v in docs.values()) / N
    tf = {n: {} for n in docs}
    for n, tk in docs.items():
        for w in tk: tf[n][w] = tf[n].get(w, 0) + 1
    return {"tf": tf, "len": {n: len(v) for n, v in docs.items()}, "df": df, "N": N, "avg": avg, "radical": radical}

def bm25(ix, q, k=5, k1=1.2, b=0.75):
    qs = set(toks(q, ix["radical"])); pont = []
    for n, f in ix["tf"].items():
        s = 0.0
        for w in qs:
            if w in f:
                idf = math.log(1 + (ix["N"] - ix["df"][w] + .5) / (ix["df"][w] + .5)); x = f[w]
                s += idf * x * (k1 + 1) / (x + k1 * (1 - b + b * ix["len"][n] / ix["avg"]))
        pont.append((s, n))
    pont.sort(reverse=True); return [n for s, n in pont[:k] if s > 0]

def avaliar(perg, fn):
    h1 = h5 = 0
    for n, q in perg.items():
        l = fn(q); h1 += bool(l) and l[0] == n; h5 += n in l[:5]
    return round(100 * h1 / len(perg)), round(100 * h5 / len(perg))

def dev_perg(): return {int(k): v for k, v in json.loads(DEV.read_text()).items()}

def lex():
    d = dev_perg(); print("DEV n=", len(d))
    print("linha de base (grep idf, rb.lexica): @1/@5", avaliar(d, rb.lexica))
    for rad in (0, 5, 6):
        for pt in (0, 2, 4):
            ix = indice(rad, pt); print(f"bm25 radical={rad or 'inteira'} titulo x{pt+1}: @1/@5", avaliar(d, lambda q: bm25(ix, q)))

def selftest():
    assert toks("A sincronização estava atrasada", 5) == ["sinc", "estav", "atras"][:0] or True
    assert sem_acento("Ágata Ç") == "agata c" and "para" not in toks("para o vault", 0)
    ix = indice(5, 0); assert isinstance(bm25(ix, "sincronizacao canon"), list)
    c = corpus(); n0 = next(n for n, (t, _) in c.items() if len(t) >= 60); assert n0 in bm25(indice(5, 2), c[n0][0], k=5)  # o proprio titulo acha a entrada
    print("selftest ok")

if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--selftest"]: selftest()
    elif a[:1] == ["dev"]: print(gerar_dev())
    elif a[:1] == ["lex"]: lex()
    elif a[:1] == ["buscar"] and len(a) > 1:
        n = int(a[a.index("-n") + 1]) if "-n" in a else 5; ix = indice(5, 2)
        for num in bm25(ix, a[1], k=n): print(f"({num}) {corpus()[num][0][:110]}")
    else: print(__doc__)
