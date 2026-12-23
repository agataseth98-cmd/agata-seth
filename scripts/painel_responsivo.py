#!/usr/bin/env python3
"""Responsivo do painel (auditoria, item auditoria-painel-responsivo). So leitura: abre /prototipo no chromium headless com perfil NOVO e vazio (nunca o do Humano), por GET,
em 360, 768 e 1280 px e, a 1280, com a barra lateral recolhida (localStorage 'agata-sidebar-collapsed'). Mede: rolagem horizontal da pagina e elementos da barra cortados
(scrollWidth > clientWidth sem reticencias, ou saindo da largura da barra; titulo truncado com reticencias e desenho, nao conta). CRITERIO declarado antes: sem rolagem horizontal da pagina e 0 elementos cortados na barra, em cada configuracao.
Uso: painel_responsivo.py [--selftest]   (rodar com redesign/mcp/navegador/.venv/bin/python)"""
import json, sys
from pathlib import Path
URL = "http://127.0.0.1:20146/prototipo"
CONFS = [("360", 360, 800, False), ("768", 768, 900, False), ("1280", 1280, 900, False), ("1280-recolhida", 1280, 900, True)]
JS = """() => {
  const sb = document.querySelector('.sidebar'); const r = sb ? sb.getBoundingClientRect() : null; const cortados = [];
  if (sb) sb.querySelectorAll('*').forEach(e => { const b = e.getBoundingClientRect(); if (b.width < 2 || b.height < 2) return;
    const cs = getComputedStyle(e); if (cs.display === 'none' || cs.visibility === 'hidden') return;
    if ((e.scrollWidth > e.clientWidth + 1 && cs.overflowX !== 'visible' && cs.textOverflow !== 'ellipsis') || b.right > r.right + 1)
      cortados.push((e.tagName + '.' + (e.className || '').toString().split(' ')[0] + ' "' + (e.textContent || '').trim().slice(0, 18) + '"')); });
  return {rolagem_horizontal: document.documentElement.scrollWidth > window.innerWidth + 1, largura_barra: r ? Math.round(r.width) : null, cortados: cortados.slice(0, 12), n_cortados: cortados.length};
}"""

def conferir(r): return (not r["rolagem_horizontal"]) and r["n_cortados"] == 0

def selftest():
    assert conferir({"rolagem_horizontal": False, "n_cortados": 0}) and not conferir({"rolagem_horizontal": True, "n_cortados": 0}) and not conferir({"rolagem_horizontal": False, "n_cortados": 2})
    print("selftest ok")

if __name__ == "__main__":
    if "--selftest" in sys.argv: selftest(); sys.exit(0)
    from playwright.sync_api import sync_playwright
    pasta = Path("/tmp/claude-1000/s/453529444052/scratchpad/resp"); pasta.mkdir(exist_ok=True); res = {}
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path="/usr/bin/chromium", headless=True, args=["--no-sandbox"])
        for nome, w, h, rec in CONFS:
            ctx = b.new_context(viewport={"width": w, "height": h}); pg = ctx.new_page()
            if rec: pg.add_init_script("localStorage.setItem('agata-sidebar-collapsed','true')")
            pg.goto(URL, wait_until="load", timeout=20000); pg.wait_for_timeout(1500)
            r = pg.evaluate(JS); r["passa"] = conferir(r); res[nome] = r
            pg.screenshot(path=str(pasta / f"{nome}.png")); ctx.close()
        b.close()
    print(json.dumps(res, ensure_ascii=False, indent=1))
