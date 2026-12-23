#!/usr/bin/env python3
"""Sincronia painel x sistema (item melhoria:auditoria-painel-sincronia). So leitura: GET no painel (:20146) e systemctl --user is-active / inventario de funcao (ultimo.json); nada e escrito no sistema.
Compara CADA afirmacao de estado que o painel faz por recurso com a realidade medida agora. Tipos de divergencia: UNIDADE (painel 'ok' e a unidade nao esta ativa, ou 'sob_demanda' e esta falhada),
SUPERAFIRMA (painel diz 'ok' e o inventario so provou 'responde'/'nao medido'), CI (head ou resultado diferente do ultimo.json), VIGIA (equipe aponta vigia em falha e a unidade esta ativa).
Uso: painel_sincronia.py [--json] | --selftest"""
import json, subprocess, sys, urllib.request
from pathlib import Path
import os
PAINEL = os.environ.get("AGATA_PAINEL_URL", "http://127.0.0.1:20146")  # porta de teste: AGATA_PAINEL_URL=http://127.0.0.1:20171
INV = Path.home() / ".local/share/agata/inventario/ultimo.json"
# capacidade do painel -> recurso do inventario que a sustenta (None = sem recurso mapeado)
CAP = {"conversar": "seth-gateway", "ouvir": None, "buscar": None, "verificar": "seth-verificador", "navegar": "navegador-mcp", "rota": "omniroute", "acrescentar": "seth-escriba"}

def g(rota): return json.load(urllib.request.urlopen(PAINEL + rota, timeout=20))
def ativa(u): return subprocess.run(["systemctl", "--user", "is-active", u], capture_output=True, text=True).stdout.strip()

def comparar_unidade(painel, real):
    """painel: ok|sob_demanda|warning|...; real: saida de is-active."""
    if painel == "ok" and real != "active": return "UNIDADE", f"painel 'ok' mas a unidade esta '{real}'"
    if painel == "sob_demanda" and real in ("failed", "activating"): return "UNIDADE", f"painel 'sob_demanda' mas a unidade esta '{real}'"
    return None

def comparar_funcao(painel, estado_inv):
    if painel == "ok" and estado_inv in ("responde", "nao medido"): return "SUPERAFIRMA", f"painel 'ok'; inventario so prova '{estado_inv}' (funcao nao provada)"
    if painel == "ok" and estado_inv == "quebrado": return "SUPERAFIRMA", "painel 'ok'; inventario diz 'quebrado'"
    return None

def auditar():
    inv = {x["recurso"]: x for x in json.loads(INV.read_text())}; out = []; n = 0
    def reg(tela, item, painel, tipo_msg, ev):
        if tipo_msg: out.append({"tela": tela, "item": item, "painel": painel, "tipo": tipo_msg[0], "divergencia": tipo_msg[1], "evidencia": ev})
    st = g("/api/status")
    for s in st["services"]:
        n += 1; u = s["unit"]; r = ativa(u); reg("Panorama/servicos", u, s["state"], comparar_unidade(s["state"], r), f"is-active={r}")
        rec = {"omniroute.service": "omniroute", "omniroute-sanitizer.service": "sanitizador-omniroute", "seth-gateway.service": "seth-gateway", "seth-verificador.service": "seth-verificador"}.get(u)
        if rec in inv: n += 1; reg("Panorama/servicos", u, s["state"], None if s.get("funcao") else comparar_funcao(s["state"], inv[rec]["estado"]), f"inventario {rec}={inv[rec]['estado']}: {inv[rec]['prova'][:70]}")
    for i in g("/api/details")["integrations"]:
        n += 1; r = ativa(i["unit"]); reg("Sistema/integracoes", i["unit"], i["state"], comparar_unidade(i["state"], r), f"is-active={r}")
    for c in g("/api/capacidades")["items"]:
        rec = CAP.get(c["id"])
        if rec in inv: n += 1; reg("Sistema/capacidades", c["id"], c["state"], None if c.get("funcao") else comparar_funcao(c["state"], inv[rec]["estado"]), f"{rec}: {inv[rec]['estado']} ({inv[rec]['prova'][:60]})")
    ci = g("/api/ci"); real = json.loads((Path.home() / ".cache/agata/ci/ultimo.json").read_text()); n += 1
    if ci["head"] != real["head"][:8] or ci["falha"] != sum(not p["ok"] for p in real["passos"]):
        reg("Qualidade/ci", "ultimo CI", ci["head"], ("CI", f"painel head {ci['head']} x arquivo {real['head'][:8]}"), "ultimo.json")
    eq = g("/api/equipe")
    for v in json.dumps(eq).split('"unit": "')[1:]:
        u = v.split('"')[0]
        if u.startswith("agata-vigia@"): n += 1; r = ativa(u); reg("Sistema/equipe", u, "warning", ("VIGIA", f"painel aponta '{u}' em alerta e a unidade esta '{r}'") if r == "active" else None, f"is-active={r}")
    return n, out

def selftest():
    assert comparar_unidade("ok", "inactive")[0] == "UNIDADE" and comparar_unidade("ok", "active") is None and comparar_unidade("sob_demanda", "inactive") is None
    assert comparar_unidade("sob_demanda", "failed")[0] == "UNIDADE"
    assert comparar_funcao("ok", "responde")[0] == "SUPERAFIRMA" and comparar_funcao("ok", "funciona") is None and comparar_funcao("warning", "responde") is None
    print("selftest ok")

if __name__ == "__main__":
    if "--selftest" in sys.argv: selftest(); sys.exit(0)
    n, d = auditar()
    if "--json" in sys.argv: print(json.dumps({"comparacoes": n, "divergencias": d}, ensure_ascii=False, indent=1)); sys.exit(0)
    print(f"{n} comparacoes, {len(d)} divergencias")
    for x in d: print(f"[{x['tipo']}] {x['tela']} · {x['item']}: {x['divergencia']} | {x['evidencia']}")
