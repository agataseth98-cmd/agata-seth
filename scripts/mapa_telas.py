#!/usr/bin/env python3
"""Mapa de telas do painel (auditoria, pergunta 5 da entrevista): lista as secoes e subtelas de /prototipo, e testa por GET (so leitura) cada endpoint /api que o JS usa e
que NAO parece acao. Criterio: endpoint responde = codigo 200 agora; erro = outro codigo (anotado). NAO prova que a tela funciona (renderizacao e dado certo exigem navegador).
shortcut: GET sem parametro dá 404 em rota que so aceita POST ou exige query (historia/texto, seth/conversas/busca, importantes/estado, seth/pastas, wiki/search, seth/conversa): nao e defeito; classificar por metodo quando virar sonda de funcao.
Dono = autor do ultimo commit do arquivo da tela (git log), nao suposto. Uso: mapa_telas.py [--selftest]"""
import json, re, subprocess, sys, urllib.error, urllib.request
from pathlib import Path
BASE = "http://127.0.0.1:20146"; PAINEL = Path("redesign/painel_operacional")
ACAO = re.compile(r"executar|upload|apagar|purgar|restaurar|importar|editar|decisao|ouvir|ditado|chat|conversar|despertar|abrir|trazer|organizar|verify|selected|parar|voz-audio|exportar|item")

def acao(rota): return bool(ACAO.search(rota))

def get(rota):
    try: return urllib.request.urlopen(BASE + rota, timeout=6).status
    except urllib.error.HTTPError as e: return e.code
    except Exception as e: return f"erro:{type(e).__name__}"

def dono(arq):
    r = subprocess.run(["git", "log", "-1", "--format=%an %ad", "--date=short", "--", str(arq)], capture_output=True, text=True).stdout.strip()
    return r or "?"

def rodar():
    html = urllib.request.urlopen(BASE + "/prototipo", timeout=8).read().decode()
    secoes = []
    for m in re.finditer(r'<section[^>]*id="([^"]+)"[^>]*>(?=(.{0,400}))', html, re.S):
        tit = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(2))).strip()
        secoes.append({"id": m.group(1), "inicio_do_texto": tit[:70]})
    subs = sorted(set(re.findall(r'data-ancora="([^"]+)"', html)))
    rotas = sorted({r for f in PAINEL.glob("*.js") for r in re.findall(r"/api/[a-z0-9_/-]*", f.read_text())})
    leitura = [r for r in rotas if not acao(r)]; res = {r: get(r) for r in leitura}
    return {"secoes": secoes, "subtelas": subs, "rotas_total": len(rotas), "rotas_acao_nao_testadas": [r for r in rotas if acao(r)],
            "rotas_leitura": res, "dono_prototipo_js": dono(PAINEL / "prototipo.js"), "dono_prototipo_css": dono(PAINEL / "prototipo.css")}

def selftest():
    assert acao("/api/seth/conversa/apagar") and acao("/api/nova-versao/executar") and not acao("/api/status") and not acao("/api/correio")
    print("selftest ok")

if __name__ == "__main__":
    if "--selftest" in sys.argv: selftest(); sys.exit(0)
    d = rodar(); out = Path.home() / ".local/share/agata/inventario/mapa-telas.json"; out.parent.mkdir(parents=True, exist_ok=True); out.write_text(json.dumps(d, ensure_ascii=False, indent=1))
    ok = [r for r, c in d["rotas_leitura"].items() if c == 200]; mal = {r: c for r, c in d["rotas_leitura"].items() if c != 200}
    print(f"secoes={len(d['secoes'])} subtelas={len(d['subtelas'])} rotas={d['rotas_total']} testadas(leitura)={len(d['rotas_leitura'])} 200={len(ok)} outras={len(mal)} acao(nao testadas)={len(d['rotas_acao_nao_testadas'])}")
    print("outras:", mal); print("dono js:", d["dono_prototipo_js"], "| css:", d["dono_prototipo_css"])
