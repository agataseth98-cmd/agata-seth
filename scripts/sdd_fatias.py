#!/usr/bin/env python3
"""Criterio de quando o orquestrador FATIA em paralelo em vez de listar tasks (fila melhoria:sdd-fatias-paralelas, recado 2203, ideia 3).
REGRA PROPOSTA, declarada ANTES de medir (17/12/2026): fatiar em paralelo (subagentes baratos em worktrees proprias) so quando o trabalho tem >=3 FATIAS onde (a) cada fatia
mexe num conjunto de arquivos DISJUNTO das outras (grupos por pasta de 2 niveis), (b) cada fatia tem >=10 linhas de codigo e teste proprio, (c) nenhuma depende da saida de outra.
Senao: sequencial, um unico executor. Proxy de MEDIDA nos ultimos 200 commits: commit de codigo que mexe em >=3 grupos de pasta distintos, cada um com >=10 linhas de codigo (a/b;
a (c) nao se le do git). ACEITE da regra: fatiavel em 3% a 25% dos commits de codigo (excecao, nao norma: fora disso a regra e inutil ou vira cerimonia).
LIMITE: o proxy mede o POTENCIAL de fatiar, nao o ganho; o lote paralelo real (tempo em paralelo vs sequencial) NAO foi rodado (exige subagentes). Uso: sdd_fatias.py [N=200] | --selftest"""
import sys
from pathlib import Path

import sdd_criterio as sc


def grupo(p: str) -> str:
    return "/".join(Path(p).parts[:-1][:2]) or "."


def fatiavel(arqs: list[tuple[str, int, bool]]) -> bool:
    por: dict[str, int] = {}
    for p, n, _ in arqs:
        if sc.e_codigo(p): por[grupo(p)] = por.get(grupo(p), 0) + n
    return sum(1 for n in por.values() if n >= 10) >= 3


def historico(n: int) -> dict:
    tot = cod = fat = 0; ex = []
    for h in sc.sh("git", "log", f"-n{n}", "--no-merges", "--format=%h").split():
        arqs = []
        for l in sc.sh("git", "show", "--format=", "--numstat", h).splitlines():
            p = l.split("\t")
            if len(p) == 3 and p[0].isdigit(): arqs.append((p[2], int(p[0]) + int(p[1]), False))
        tot += 1
        if not any(sc.e_codigo(p) for p, _, _ in arqs): continue
        cod += 1
        if fatiavel(arqs): fat += 1; ex.append(h)
    return {"commits": tot, "de_codigo": cod, "fatiaveis": fat, "taxa_sobre_codigo": round(fat / cod, 3) if cod else None, "exemplos": ex[:4]}


def selftest() -> int:
    assert fatiavel([("scripts/a.py", 20, False), ("redesign/x/b.py", 15, False), ("config/c.sh", 12, False)])
    assert not fatiavel([("scripts/a.py", 20, False), ("scripts/b.py", 90, False), ("redesign/x/c.py", 15, False)])      # so 2 grupos
    assert not fatiavel([("scripts/a.py", 20, False), ("redesign/x/b.py", 5, False), ("config/c.sh", 4, False)])         # fatias pequenas
    print("selftest ok"); return 0


if __name__ == "__main__":
    if "--selftest" in sys.argv: sys.exit(selftest())
    print(historico(int(sys.argv[1]) if len(sys.argv) > 1 else 200))
