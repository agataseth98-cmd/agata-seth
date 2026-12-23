#!/usr/bin/env python3
"""Gasto do gateway por dia, modelo e rota, lido do registro de uso (so leitura).
O registro NAO guarda tokens (so latencia, rota e status): o que sai daqui sao CHAMADAS reais e uma ESTIMATIVA de tokens
da hidratacao da Seth, rotulada como estimativa. Fonte da estimativa: medido em 16/12/2026, um pedido 'seth-*' = 8353 tokens
de prompt (cache de prefixo ~99%). Lacuna e proposta: o gateway registrar prompt/completion/cached por chamada.
Uso: gasto_tokens.py [AAAA-MM-DD ...]   (padrao: todos os dias do diretorio) | --selftest"""
import collections
import json
import os
import sys
import tempfile
from pathlib import Path

DIR = Path(os.environ.get("AGATA_USO_DIR", Path.home() / ".local/share/agata/uso"))
TOKENS_HIDRATACAO = 8353  # estimativa por pedido seth-* (medida 16/12/2026), nao e leitura do registro


def ler(dias: list[str] | None = None) -> list[dict]:
    out = []
    for f in sorted(DIR.glob("*.jsonl")):
        if dias and f.stem not in dias:
            continue
        for l in f.read_text(encoding="utf-8").splitlines():
            try:
                out.append(json.loads(l))
            except ValueError:
                pass
    return out


def resumo(rows: list[dict]) -> dict:
    por = collections.defaultdict(lambda: {"chamadas": 0, "ok": 0, "lat": 0.0})
    for r in rows:
        k = (r.get("modelo_pedido") or "?", r.get("modelo_real") or "(nao registrado)")
        c = por[k]; c["chamadas"] += 1; c["ok"] += r.get("status") == "ok"; c["lat"] += float(r.get("latencia_s") or 0)
    seth = [r for r in rows if (r.get("modelo_pedido") or "").startswith("seth-")]
    reais = [r for r in seth if float(r.get("latencia_s") or 0) >= 0.5]  # <0.5 s nao e resposta de modelo: teste ou resposta imediata
    teste = sum(1 for r in rows if r.get("modelo_pedido") == "laco-sem-rota" or "selftest" in (r.get("modelo_real") or ""))
    return {"por_modelo": dict(por), "pedidos_seth": len(seth), "pedidos_seth_com_modelo": len(reais), "linhas_de_teste": teste,
            "tokens_hidratacao_estimados": len(reais) * TOKENS_HIDRATACAO}


def selftest() -> int:
    global DIR
    DIR = Path(tempfile.mkdtemp(dir=Path.home() / ".cache"))
    (DIR / "2026-01-01.jsonl").write_text('{"modelo_pedido":"seth-rapido","status":"ok","latencia_s":2}\n{"modelo_pedido":"x","modelo_real":"x","status":"erro","latencia_s":1}\nlixo\n')
    r = resumo(ler())
    assert r["pedidos_seth"] == 1 and r["pedidos_seth_com_modelo"] == 1 and r["tokens_hidratacao_estimados"] == TOKENS_HIDRATACAO and sum(c["chamadas"] for c in r["por_modelo"].values()) == 2
    print("selftest ok"); return 0


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    r = resumo(ler(argv or None))
    print(f"{'modelo pedido':34} {'modelo real':32} {'chamadas':>8} {'ok':>4} {'lat media s':>11}")
    for (p, m), c in sorted(r["por_modelo"].items(), key=lambda x: -x[1]["chamadas"]):
        print(f"{p[:34]:34} {m[:32]:32} {c['chamadas']:>8} {c['ok']:>4} {c['lat'] / c['chamadas']:>11.1f}")
    print(f"\npedidos seth-*: {r['pedidos_seth']}, dos quais {r['pedidos_seth_com_modelo']} com latencia de modelo (>=0.5 s); "
          f"linhas de teste no registro: {r['linhas_de_teste']}\ntokens de hidratacao ESTIMADOS (so os {r['pedidos_seth_com_modelo']}): "
          f"{r['tokens_hidratacao_estimados']:,}, a {TOKENS_HIDRATACAO} por pedido; o registro nao guarda tokens")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
