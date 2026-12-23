#!/usr/bin/env python3
"""Prototipo estatico da pagina Inicio (spec BOOT-HOME-SAUDE-SPEC B4-B7; item uiux-prototipo-antes-painel). NAO toca o painel vivo.
Gera redesign/inovacao/prototipo-inicio/{index.html,inicio.css} com dados REAIS (inventario ultimo.json + fila de correcao) cozidos no HTML:
sem JS, sem style inline (CSP do painel). Regras de honestidade: numero so com hora; 'funciona' so com prova; 'velho' se >24 h; noticias sem fonte nao aparecem.
Uso: prototipo_inicio.py [--selftest]"""
import html, json, sys
from datetime import datetime
from pathlib import Path
RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "redesign/inovacao/prototipo-inicio"
INV = Path.home() / ".local/share/agata/inventario/ultimo.json"
ORDEM = ["quebrado", "nao medido", "responde", "funciona"]
ROTULO = {"funciona": "funciona", "responde": "so responde", "quebrado": "quebrado", "nao medido": "nao medido"}
E = html.escape

def veredito(recs):
    est = {r["estado"] for r in recs}
    if "quebrado" in est: return "quebrado"
    return "atencao" if est - {"funciona"} else "saudavel"

def velho(hora, agora): return (agora - datetime.fromisoformat(hora)).total_seconds() > 86400

def valida(recs):  # B7: 'funciona' sem prova derruba a pagina
    for r in recs:
        assert r["estado"] != "funciona" or (r.get("prova") or "").startswith("FUNCAO:"), f"{r['recurso']}: funciona sem prova de funcao"
        assert r.get("hora"), f"{r['recurso']}: sem hora"

def pagina(recs, fila, agora):
    valida(recs); v = veredito(recs)
    cont = {e: sum(r["estado"] == e for r in recs) for e in ORDEM}
    hora = max(r["hora"] for r in recs)
    texto_v = {"saudavel": "Saudavel", "atencao": "Atencao", "quebrado": "Quebrado"}[v]
    cards = "".join(
        f'<li class="card e-{r["estado"].replace(" ", "-")}"><div class="topo"><h3>{E(r["recurso"])}</h3><span class="pilula">{E(ROTULO[r["estado"]])}</span></div>'
        f'<p class="prova">{E(r["prova"])}</p><p class="hora">medido {E(r["hora"][11:16])}{" · VELHO" if velho(r["hora"], agora) else ""}</p></li>'
        for e in ORDEM for r in recs if r["estado"] == e)
    prox = "".join(f'<li><span class="origem">{E(f["origem"])}</span> {E(f["erro"][:110])}…</li>' for f in fila[:4])
    nav = "".join(f'<li><a href="#{i}" aria-label="{n}"{" aria-current=\"page\"" if i == "inicio" else ""}><span class="ic" aria-hidden="true">{ic}</span><span class="tx">{n}</span></a></li>'
                  for i, n, ic in [("inicio", "Inicio", "◉"), ("conversas", "Conversas", "✉"), ("recursos", "Recursos", "▦"), ("config", "Configuracoes", "⚙")])
    return f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Agata · Inicio (prototipo)</title><link rel="stylesheet" href="inicio.css"></head><body>
<nav class="barra" aria-label="Principal"><ul>{nav}</ul></nav>
<main><p class="aviso">PROTOTIPO estatico. Dados reais medidos em {E(hora[:16].replace("T"," "))}; nada aqui age sobre o sistema.</p>
<section class="veredito v-{v}" aria-labelledby="t-v"><h1 id="t-v">{texto_v}</h1>
<p>{cont["funciona"]} funcionam · {cont["responde"]} so respondem · {cont["quebrado"]} quebrados · {cont["nao medido"]} nao medidos</p>
<p class="hora">medida as {E(hora[11:16])} · fonte: inventario de recursos com sondas de funcao</p></section>
<section aria-labelledby="t-r"><h2 id="t-r">Recursos (os que precisam de voce primeiro)</h2><ul class="grade">{cards}</ul></section>
<section aria-labelledby="t-n"><h2 id="t-n">Noticias</h2><p class="vazio">Nenhuma fonte configurada. Item sem fonte e sem data nao aparece (B5). Escolher a fonte e decisao do Humano.</p></section>
<section aria-labelledby="t-s"><h2 id="t-s">Sugestoes</h2><p class="vazio">0 sugestoes: sugestao exige uma fonte de noticia (B6), e nao ha fonte. Nada e aplicado sozinho.</p>
<h3 class="sub">Proximos da fila de correcao (abertos, ate 4 de {len(fila)})</h3><ul class="fila">{prox}</ul></section></main></body></html>"""

CSS = """:root{--paper:#0a0f14;--sheet:#131a22;--line:#1e2a36;--ink:#f0f2f4;--muted:#8a95a3;--teal:#7fd3c2;--ok:#8fd69a;--gold:#e2b873;--rose:#ec8f86;--blue:#8dbdf0}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;display:flex;min-height:100vh}
.barra{width:220px;flex:none;background:var(--sheet);border-right:1px solid var(--line);padding:16px 8px}.barra ul{list-style:none;margin:0;padding:0;display:grid;gap:4px}
.barra a{display:flex;align-items:center;gap:12px;min-height:44px;padding:0 12px;border-radius:10px;color:var(--ink);text-decoration:none}
.barra a:hover,.barra a:focus-visible{background:var(--line);outline:2px solid var(--teal)}.barra a[aria-current]{color:var(--teal)}.ic{width:24px;text-align:center;flex:none}
main{flex:1;min-width:0;max-width:960px;margin:0 auto;padding:16px}h1{font-size:2rem;margin:0}h2{font-size:1.1rem;color:var(--teal);margin:24px 0 8px}h3{margin:0;font-size:1rem}
.aviso{font-size:.85rem;color:var(--muted);border:1px dashed var(--line);padding:8px;border-radius:8px}.hora,.prova,.vazio,.origem{color:var(--muted);font-size:.85rem;margin:4px 0}
.veredito{background:var(--sheet);border-radius:14px;padding:16px;border-left:6px solid var(--gold)}.v-saudavel{border-color:var(--ok)}.v-quebrado{border-color:var(--rose)}
.grade{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:12px}
.card{background:var(--sheet);border:1px solid var(--line);border-radius:12px;padding:12px;min-width:0}.topo{display:flex;flex-wrap:wrap;justify-content:space-between;gap:8px;align-items:flex-start}
.topo h3{overflow-wrap:break-word;min-width:0}.pilula{font-size:.75rem;border:1px solid currentColor;border-radius:999px;padding:2px 8px;white-space:nowrap}
.e-funciona .pilula{color:var(--ok)}.e-responde .pilula{color:var(--blue)}.e-quebrado .pilula{color:var(--rose)}.e-nao-medido .pilula{color:var(--gold)}.prova{overflow-wrap:anywhere}
.fila{padding-left:18px}.fila li{margin:6px 0;overflow-wrap:anywhere}.sub{margin-top:16px;color:var(--muted)}
@media (max-width:900px){.barra{width:64px;padding:16px 4px}.barra a{justify-content:center;padding:0}.tx{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}}
@media (max-width:520px){body{flex-direction:column}.barra{width:auto;border-right:0;border-bottom:1px solid var(--line);padding:4px}.barra ul{grid-auto-flow:column;grid-auto-columns:1fr}}
@media (prefers-reduced-motion:no-preference){.barra a{transition:background .15s}}"""

def selftest():
    a = datetime.fromisoformat("2026-12-17T18:00:00-03:00")
    ok = {"recurso": "a", "estado": "funciona", "prova": "FUNCAO: x", "hora": "2026-12-17T17:00:00-03:00"}
    assert veredito([ok]) == "saudavel" and veredito([ok, {**ok, "estado": "responde"}]) == "atencao" and veredito([ok, {**ok, "estado": "quebrado"}]) == "quebrado"
    assert velho("2026-12-16T10:00:00-03:00", a) and not velho(ok["hora"], a)
    try: valida([{**ok, "prova": "porta respondeu"}]); raise SystemExit("B7 nao derrubou")
    except AssertionError: pass
    assert "style=" not in pagina([ok], [{"origem": "o", "erro": "e"}], a) and "<script" not in pagina([ok], [], a)
    print("selftest ok")

if __name__ == "__main__":
    if "--selftest" in sys.argv: selftest(); sys.exit(0)
    sys.path.insert(0, str(RAIZ / "scripts")); import fila_correcao as f
    recs = json.loads(INV.read_text()); fila = [y for y in f.carregar() if y["estado"] == "aberto"]
    SAIDA.mkdir(parents=True, exist_ok=True)
    (SAIDA / "index.html").write_text(pagina(recs, fila, datetime.now().astimezone()), encoding="utf-8"); (SAIDA / "inicio.css").write_text(CSS, encoding="utf-8")
    print("gerado", SAIDA, "veredito", veredito(recs), "recursos", len(recs))
