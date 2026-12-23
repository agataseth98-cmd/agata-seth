#!/usr/bin/env python3
"""Inventario de recursos com SONDA REAL (frente de auditoria, AUDITORIA-RECURSOS-17-12.md; semente do B1 do boot).
CRITERIO (declarado antes, refinado depois do 1o resultado): responde = a porta devolveu o codigo esperado AGORA (prova gravada); funciona = so quando uma sonda de FUNCAO
(pergunta com resposta conhecida) passou: nenhuma existe ainda aqui; quebrado = a sonda falhou; nao medido = sem sonda (unidade ativa NAO prova funciona). So leitura: GET em 127.0.0.1 e systemctl is-active. Saida: tabela + JSON em ~/.local/share/agata/inventario/ultimo.json.
Uso: inventario_recursos.py [--funcao] [--fichas] [--selftest]   (--funcao roda as sondas de funcao: ~15 s, usa o ollama local)"""
import json, subprocess, sys, time, urllib.request, urllib.error
from datetime import datetime
from pathlib import Path

# (recurso, unidade systemd ou "", porta, rota, codigos esperados, o que o codigo prova)
SONDAS = [
    ("seth-gateway", "seth-gateway.service", 20126, "/", {200}, "gateway responde"),
    ("sanitizador-omniroute", "omniroute-sanitizer.service", 20127, "/", {403}, "recusa sem credencial, como projetado"),
    ("omniroute", "omniroute.service", 20128, "/", {200, 307}, "roteador responde"),
    ("painel-operacional", "painel-operacional.service", 20146, "/", {200, 302}, "painel responde (302 para /prototipo)"),
    ("correio-api", "painel-operacional.service", 20146, "/api/correio", {200}, "API do Correio lista recados"),
    ("seth-verificador", "seth-verificador.service", 20141, "/", {200}, "verificador read-only responde"),
    ("seth-escriba", "seth-escriba.service", 20140, "/health", {200}, "health do escriba"),
    ("voz-piper", "piper-tts.service", 8890, "/health", {200}, "health do TTS"),
    ("ollama", "", 11434, "/api/tags", {200}, "lista de modelos locais"),
    ("predator-console", "", 20616, "/", {200, 403}, "responde (403 sem credencial)"),
]
SEM_SONDA = [("carteiro", "carteiro.service"), ("agata-monitor", "agata-monitor.service"), ("vigia", "vigia.service"),              ("navegador-mcp", ""), ("openvino-embeddings", "openvino-embeddings.service"), ("laya-roteador", "laya-roteador.service")]

def estado(codigo, esperado):
    return "responde" if codigo in esperado else "quebrado"

def codigo_http(porta, rota):
    class Sem(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k): return None
    try:
        return urllib.request.build_opener(Sem).open(f"http://127.0.0.1:{porta}{rota}", timeout=4).status
    except urllib.error.HTTPError as e: return e.code
    except Exception as e: return f"erro:{type(e).__name__}"

def ativa(u):
    return subprocess.run(["systemctl", "--user", "is-active", u], capture_output=True, text=True).stdout.strip() if u else "-"

def aplicar_funcao(out):
    """Sobe de 'responde'/'nao medido' para 'funciona' (ou 'quebrado') quando a sonda de FUNCAO (scripts/sondas_funcao.py) existe para o recurso."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))  # com python -I o diretorio do script nao entra no path
    import sondas_funcao
    for n, v in sondas_funcao.executar().items():
        for x in out:
            if x["recurso"] == n:
                x["estado"] = "nao medido" if v["ok"] is None else "funciona" if v["ok"] else "quebrado"; x["prova"] = "FUNCAO: " + v["prova"]
    return out

def rodar():
    hora = datetime.now().astimezone().isoformat(timespec="seconds"); out = []
    for nome, un, porta, rota, esp, prova in SONDAS:
        c = codigo_http(porta, rota)
        out.append({"recurso": nome, "unidade": ativa(un), "estado": estado(c, esp), "prova": f"GET :{porta}{rota} -> {c} ({prova})", "hora": hora})
    for nome, un in SEM_SONDA:
        out.append({"recurso": nome, "unidade": ativa(un), "estado": "nao medido", "prova": "sem sonda funcional; unidade ativa nao prova funciona", "hora": hora})
    d = Path.home() / ".local/share/agata/inventario"; d.mkdir(parents=True, exist_ok=True)
    if "--funcao" in sys.argv: aplicar_funcao(out)
    tmp = d / "ultimo.json.tmp"; tmp.write_text(json.dumps(out, ensure_ascii=False, indent=1)); tmp.replace(d / "ultimo.json")  # atomico: o painel le em paralelo
    return out

def desc(u):
    return subprocess.run(["systemctl", "--user", "show", "-p", "Description", "--value", u], capture_output=True, text=True).stdout.strip() if u else ""

def fichas(r):
    """Ficha de 4 campos por recurso (o que e, como usa, metrica, estado medido). O que e = Description da unidade; sem unidade: 'nao levantado'. Metrica: so a que existe de fato."""
    por = {s[0]: s for s in SONDAS}; un = {n: u for n, u in SEM_SONDA}; L = ["# Fichas de recurso (geradas por scripts/inventario_recursos.py --fichas)", "",
        "Tutorial em 5 passos: 1) rode `python3 scripts/inventario_recursos.py` (so leitura); 2) leia o campo Estado medido: `responde` = a porta respondeu agora; `funciona` = uma pergunta com resposta conhecida passou (ainda nenhum); `quebrado` = a sonda falhou; `nao medido` = sem sonda; 3) unidade ativa NAO prova que funciona; 4) metrica `nao levantada` = o recurso nao expoe numero; 5) corrija o que estiver quebrado pela fila (`scripts/fila_correcao.py`).", ""]
    for x in r:
        n = x["recurso"]; u = por[n][1] if n in por else un.get(n, ""); porta = f"http://127.0.0.1:{por[n][2]}{por[n][3]}" if n in por else "servico interno, sem endereco sondado"
        L += [f"## {n}", f"- **O que e:** {desc(u) or 'nao levantado (sem unidade de usuario)'}", f"- **Como usa:** {porta}", "- **Metrica disponivel:** nao levantada" + (" (o agata-monitor coleta metricas do sistema em JSON)" if n == "agata-monitor" else ""),
              f"- **Estado medido:** {x['estado']} — {x['prova']} ({x['hora']})", ""]
    return "\n".join(L)

def selftest():
    assert estado(200, {200}) == "responde" and estado(500, {200}) == "quebrado" and estado("erro:URLError", {200}) == "quebrado"
    assert all(s[4] for s in SONDAS) and len({s[0] for s in SONDAS} & {s[0] for s in SEM_SONDA}) == 0
    print("selftest ok")

if __name__ == "__main__":
    if "--selftest" in sys.argv: selftest(); sys.exit(0)
    r = rodar()
    if "--fichas" in sys.argv: Path("redesign/inovacao/FICHAS-RECURSOS.md").write_text(fichas(r)); print("fichas gravadas")
    for x in r: print(f"{x['estado']:10} {x['recurso']:22} unidade={x['unidade']:9} {x['prova']}")
    print({e: sum(x["estado"] == e for x in r) for e in ("responde", "funciona", "quebrado", "nao medido")})
