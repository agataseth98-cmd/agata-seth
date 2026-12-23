#!/usr/bin/env python3
"""Sondas de FUNCAO (item melhoria:sondas-de-funcao): pergunta com resposta conhecida, so leitura/local, sem gasto e sem egresso. Um recurso so e 'funciona' se a sonda passar AGORA.
CRITERIO declarado antes: >=5 recursos com sonda passando E controle negativo (a mesma sonda com resposta errada de proposito) FALHA em todas; senao a sonda nao mede nada.
Sondas: verificador (git_log contem o HEAD), painel (/api/status traz o HEAD), correio (recado 2366 de h conhecido existe: append-only), ollama (qwen3.5-9b: 2+3), voz-piper (WAV valido),
vigia (entregou recado da Seth nas ultimas 2 h). Mais 3 (17/12): carteiro (heartbeat + ultimo recado), monitor (coleta recente), navegador-mcp (handshake MCP + tools/list, sem abrir navegador). Nao medidos: gateway (chat chama modelo de nuvem), embeddings e laya-roteador (subir exige carregar modelo/unidade sob demanda).
Uso: sondas_funcao.py [--controle-negativo] | --selftest"""
import json, re, subprocess, sys, urllib.request
from datetime import datetime, timedelta
RAIZ = __file__.rsplit("/scripts/", 1)[0]

def head(): return subprocess.run(["git", "rev-parse", "--short=8", "HEAD"], cwd=RAIZ, capture_output=True, text=True).stdout.strip()
def req(url, corpo=None, t=60):
    r = urllib.request.Request(url, data=json.dumps(corpo).encode() if corpo is not None else None, headers={"Content-Type": "application/json"})
    return urllib.request.urlopen(r, timeout=t).read()

def s_verificador(esp=None):
    esp = esp or head(); txt = req("http://127.0.0.1:20141/verificar", {"comando": "git_log", "n": 3}).decode(errors="replace")
    return esp[:7] in txt, f"git_log traz {esp[:7]}"
def s_painel(esp=None):
    esp = esp or head(); c = json.loads(req("http://127.0.0.1:20146/api/status")).get("commit", "")
    return c[:7] == esp[:7], f"/api/status commit={c} esperado={esp[:7]}"
def s_correio(esp="2ddc96d5baaa"):
    out = subprocess.run(["python3", "scripts/correio.py", "ler", "--desde", "2365"], cwd=RAIZ, capture_output=True, text=True, timeout=60).stdout
    return f"(2366)" in out and f"h {esp}" in out, f"recado 2366 com h {esp}"
class Pulado(Exception): pass
def mem_livre_mib(): return int(next(l for l in open("/proc/meminfo") if l.startswith("MemAvailable")).split()[1]) // 1024
def s_ollama(esp="5"):
    # a queda de 17/12 foi falta de memoria ao subir modelo grande: com o timer de 15 min, so carrega o 9B se houver folga
    if mem_livre_mib() < 10240: raise Pulado(f"memoria livre {mem_livre_mib()} MiB < 10240: sonda pulada para nao repetir a queda")
    d = json.loads(req("http://127.0.0.1:11434/api/chat", {"model": "qwen3.5-9b-64k:latest", "stream": False, "think": False, "keep_alive": "30s", "options": {"temperature": 0, "num_predict": 12},
        "messages": [{"role": "user", "content": "Quanto e 2+3? Responda so o numero."}]}, 180))["message"]["content"]
    return d.strip().startswith(esp), f"resposta={d.strip()[:20]!r} esperado={esp}"
def s_piper(esp=b"RIFF"):
    w = req("http://127.0.0.1:8890/v1/audio/speech", {"input": "teste", "response_format": "wav"}, 90)
    return w[:4] == esp and len(w) > 2000, f"{len(w)} bytes, inicio={w[:4]!r}"
def s_vigia(esp=2):
    out = subprocess.run(["python3", "scripts/correio.py", "ler", "--n", "40"], cwd=RAIZ, capture_output=True, text=True, timeout=60).stdout
    ts = [datetime.fromisoformat(m) for m in re.findall(r"^\(\d+\) (\S+) · vigia ·", out, re.M)]
    ok = bool(ts) and datetime.now().astimezone() - max(ts) < timedelta(hours=esp)
    return ok, f"ultima entrega do vigia: {max(ts).isoformat(timespec='minutes') if ts else 'nenhuma'}"
def _ultimo_correio():
    out = subprocess.run(["python3", "scripts/correio.py", "ler", "--n", "1"], cwd=RAIZ, capture_output=True, text=True, timeout=60).stdout
    return int(re.search(r"^\((\d+)\)", out, re.M).group(1))
def s_carteiro(esp=None):  # heartbeat: estado regravado ha <10 min E ja processou o recado mais recente do Correio (folga 3: chegam recados durante a leitura)
    import os, time
    arq = os.path.expanduser("~/.local/share/agata/carteiro.json"); idade = time.time() - os.stat(arq).st_mtime
    n = json.load(open(arq))["ultimo_n"]; esp = esp if esp is not None else _ultimo_correio()
    return idade < 600 and n >= esp - 3, f"carteiro.json regravado ha {idade:.0f}s, ultimo_n={n}, correio em {esp}"
def s_monitor(esp=300):  # a coleta de metricas e recente e tem memoria total > 0
    m = json.loads(req("http://127.0.0.1:20146/api/monitor"))["metrics"]
    idade = (datetime.now().astimezone() - datetime.fromisoformat(m["timestamp"])).total_seconds()
    return idade < esp and m["memory"]["total_kb"] > 0, f"coleta ha {idade:.0f}s (limite {esp}s), memoria total {m['memory']['total_kb']//1024} MiB"
def s_navegador(esp="navegar"):  # handshake MCP + lista de ferramentas; NAO abre navegador nem chama ferramenta
    h = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    def rpc(corpo, sessao=None):
        r = urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:20136/mcp", json.dumps(corpo).encode(), {**h, **({"mcp-session-id": sessao} if sessao else {})}), timeout=20)
        return r.headers.get("mcp-session-id"), r.read().decode()
    sid, _ = rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "sonda", "version": "1"}}})
    rpc({"jsonrpc": "2.0", "method": "notifications/initialized"}, sid)
    _, txt = rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, sid)
    nomes = [t["name"] for t in json.loads(next(l[5:] for l in txt.splitlines() if l.startswith("data:")))["result"]["tools"]]
    return esp in nomes, f"{len(nomes)} ferramentas MCP; '{esp}' {'presente' if esp in nomes else 'ausente'}"
SONDAS = {"seth-verificador": (s_verificador, "deadbeef"), "painel-operacional": (s_painel, "deadbeef"), "correio-api": (s_correio, "000000000000"),
          "ollama": (s_ollama, "7"), "carteiro": (s_carteiro, 10**9), "agata-monitor": (s_monitor, 0), "navegador-mcp": (s_navegador, "ferramenta_inexistente"), "voz-piper": (s_piper, b"XXXX"), "vigia": (s_vigia, 0)}

def executar(negativo=False):
    out = {}
    for n, (f, errado) in SONDAS.items():
        try: ok, prova = f(errado) if negativo else f()
        except Pulado as e: ok, prova = None, str(e)
        except Exception as e: ok, prova = False, f"erro:{type(e).__name__}: {str(e)[:60]}"
        out[n] = {"ok": ok, "prova": prova}
    return out

def selftest():
    assert SONDAS and all(len(v) == 2 for v in SONDAS.values()) and "gateway" not in SONDAS
    global mem_livre_mib; antigo, mem_livre_mib = mem_livre_mib, lambda: 100
    try: assert executar()["ollama"]["ok"] is None  # pouca memoria: pula, nao falha
    finally: mem_livre_mib = antigo
    print("selftest ok")

if __name__ == "__main__":
    if "--selftest" in sys.argv: selftest(); sys.exit(0)
    neg = "--controle-negativo" in sys.argv; r = executar(neg)
    for n, v in r.items(): print(f"{'pulada' if v['ok'] is None else 'PASSA' if v['ok'] else 'falha'} {n:20} {v['prova']}")
    p = sum(v["ok"] is True for v in r.values()); print(f"{'NEGATIVO' if neg else 'REAL'}: {p}/{len(r)} passam", "(esperado 0)" if neg else "")
