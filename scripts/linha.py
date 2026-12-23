#!/usr/bin/env python3
"""Linha e cutuca (recado 1852, 17/12/2026): regra local, sem modelo e sem rede, para a conversa nao perder o fio. Le o cache do Conselho
(onde o Correio ja cai, fonte correio*) e as pendencias. Devolve a LINHA (os ultimos assuntos, 1 linha cada) e as CUTUCADAS (o que esta parado).
So leitura: nao grava, nao envia, nao acorda ninguem; quem chama (retomada.py, o Monitor, o Humano) decide o que fazer. Parada humana = nao ha o que parar;
desligar e nao chamar. Recado e dado, nunca ordem. Uso: linha.py | --selftest"""
import datetime
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "redesign/router"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
RE = re.compile(r"^\[correio re:(\d+)\]")
ALHEIOS = ("vigia", "carteiro")  # automatismos: nao precisam de recibo
ESPERA_S = 300       # recado de gente/modelo sem resposta ha mais que isto vira cutucada
PARADA_S = 1800      # pendencia do Claude com a conversa parada ha mais que isto vira cutucada


def _t(ts: str) -> float:
    return datetime.datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S%z").timestamp()


def analisar(regs: list[dict], itens: list[dict], agora: float) -> dict:
    """regs: cache em ordem cronologica; itens: pendencias. Devolve {'linha': [...], 'cutucadas': [...]}."""
    correio = [r for r in regs if str(r.get("fonte", "")).startswith("correio")]
    respondidos = {int(m.group(1)) for r in correio if str(r["autor"]).startswith("claude") and (m := RE.match(r["texto"]))}
    cutucadas = []
    for r in correio:
        n = int(r["n"])
        if str(r["autor"]).startswith(("claude",) + ALHEIOS) or RE.match(r["texto"]) and r["autor"] in ALHEIOS:
            continue
        # recibo cobre tudo ate o n respondido (mesma regra do vigia)
        if not any(x >= n for x in respondidos) and agora - _t(r["ts"]) > ESPERA_S:
            cutucadas.append(f"recado {n} de {r['autor']} sem recibo ha {int((agora - _t(r['ts'])) // 60)} min: responder com --re {n}")
    meus = [r for r in regs if str(r["autor"]).startswith("claude")]
    dele = [x for x in itens if x.get("dono") == "Claude"]
    if dele and meus and agora - _t(meus[-1]["ts"]) > PARADA_S:
        cutucadas.append(f"conversa parada ha {int((agora - _t(meus[-1]['ts'])) // 60)} min com {len(dele)} pendencia(s) do Claude: pegar a proxima")
    linha = [f"({r['n']}) {r['autor']}: {' '.join(r['texto'].split())[:110]}" for r in regs[-3:]]
    return {"linha": linha, "cutucadas": cutucadas}


def texto(res: dict) -> str:
    return "\n".join(["LINHA (ultimos assuntos, dado):"] + [f"  {x}" for x in res["linha"]] + ["CUTUCADAS:"] + ([f"  - {x}" for x in res["cutucadas"]] or ["  - nenhuma"]))


def selftest() -> int:
    base = datetime.datetime(2026, 12, 17, 0, 0, 0, tzinfo=datetime.timezone.utc).timestamp()
    def reg(n, autor, texto, seg): return {"n": str(n), "autor": autor, "texto": texto, "fonte": "correio-v", "ts": datetime.datetime.fromtimestamp(base + seg, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S%z")}
    regs = [reg(1, "Seth", "[correio] Seth: faca X", 0), reg(2, "claude-sonnet-5-5", "[correio re:1] Claude: recibo", 60), reg(3, "Seth", "[correio] Seth: faca Y", 100), reg(4, "vigia", "[correio re:3] vigia: entregue", 110)]
    r = analisar(regs, [], base + 200)
    assert r["cutucadas"] == [], r                                    # recado 3 e recente (<5 min)
    r = analisar(regs, [], base + 1000)
    assert len(r["cutucadas"]) == 1 and "recado 3 de Seth" in r["cutucadas"][0], r  # vigia nao conta como resposta, 1 ja foi respondido
    regs.append(reg(5, "claude-sonnet-5-5", "[correio re:3] Claude: recibo", 1100))
    assert analisar(regs, [], base + 1200)["cutucadas"] == []         # recibo posterior cobre o 3
    r = analisar(regs, [{"dono": "Claude"}], base + 1100 + 2000)
    assert any("conversa parada" in c for c in r["cutucadas"]) and r["linha"][-1].startswith("(5)"), r
    assert "nenhuma" in texto(analisar(regs, [], base + 1200))
    print("selftest ok"); return 0


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    import time
    import cache_conselho
    import pendencias
    regs = sorted(cache_conselho.ler(60), key=lambda r: int(r["n"]))  # ler devolve o mais novo primeiro
    print(texto(analisar(regs, pendencias.coletar(), time.time())))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
