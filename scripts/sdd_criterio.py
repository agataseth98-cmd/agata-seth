#!/usr/bin/env python3
"""Criterio de quando SDD (spec.md + acceptance.json antes do codigo) VALE e quando e excesso (fila melhoria:sdd-criterio-quando-vale, recado 2193; ideia 3, 'uso seletivo').
REGRA PROPOSTA, declarada ANTES de medir (17/12/2026): um commit exige SDD se (a) CRIA arquivo de codigo novo com >=150 linhas, ou (b) muda >=4 arquivos de codigo
fora de tests, ou (c) muda >=200 linhas de codigo fora de tests. 'Codigo' = .py .sh .rs .js .ts .cjs fora de tests/ e docs. Todo o resto (docs, config, canon, skills, tests,
ajuste pequeno) dispensa SDD e fica com selftest. ACEITE da regra: exigir SDD em 10% a 40% dos commits de codigo (o video fala em ~30% das tarefas; fora dessa faixa a regra e
ou frouxa demais ou vira cerimonia). Segundo dado, so informativo: dos commits que exigem, quantos tocam um componente que ja tem spec (redesign/<comp>/spec/spec.md).
Limite: proxy por tamanho; nao mede risco (seguranca/segredo ja tem P-8 por outro caminho). Uso: sdd_criterio.py [N=200] | --selftest"""
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
COD = re.compile(r"\.(py|sh|rs|js|ts|cjs)$")


def e_codigo(p: str) -> bool:
    return bool(COD.search(p)) and "/tests/" not in "/" + p and not Path(p).name.startswith("test_") and not p.startswith(("docs/", "extras/", ".claude/worktrees/"))


def exige(arqs: list[tuple[str, int, bool]]) -> bool:
    """arqs = [(caminho, linhas_mudadas, e_novo)]. Aplica (a)(b)(c)."""
    cod = [(p, n, novo) for p, n, novo in arqs if e_codigo(p)]
    return any(novo and n >= 150 for _, n, novo in cod) or len(cod) >= 4 or sum(n for _, n, _ in cod) >= 200


def sh(*a: str) -> str:
    return subprocess.run(a, cwd=RAIZ, capture_output=True, text=True).stdout


def historico(n: int) -> dict:
    tot = cod = req = com_spec = 0; ex = []
    for h in sh("git", "log", f"-n{n}", "--no-merges", "--format=%h").split():
        novos = set(sh("git", "show", "--format=", "--diff-filter=A", "--name-only", h).split())
        arqs = []
        for l in sh("git", "show", "--format=", "--numstat", h).splitlines():
            p = l.split("\t")
            if len(p) == 3 and p[0].isdigit(): arqs.append((p[2], int(p[0]) + int(p[1]), p[2] in novos))
        tot += 1
        if not any(e_codigo(p) for p, _, _ in arqs): continue
        cod += 1
        if exige(arqs):
            req += 1
            comps = {Path(p).parts[1] for p, _, _ in arqs if p.startswith("redesign/") and len(Path(p).parts) > 2 and e_codigo(p)}
            com_spec += any((RAIZ / "redesign" / c / "spec/spec.md").exists() for c in comps); ex.append(h)
    return {"commits": tot, "de_codigo": cod, "exigem_sdd": req, "taxa_sobre_codigo": round(req / cod, 3) if cod else None,
            "taxa_sobre_todos": round(req / tot, 3) if tot else None, "tocam_componente_com_spec": com_spec, "exemplos": ex[:5]}


def selftest() -> int:
    assert exige([("scripts/x.py", 160, True)]) and not exige([("scripts/x.py", 100, True)])
    assert exige([(f"scripts/a{i}.py", 5, False) for i in range(4)]) and not exige([(f"scripts/a{i}.py", 5, False) for i in range(3)])
    assert exige([("a.py", 120, False), ("b.py", 90, False)]) and not exige([("tests/test_a.py", 500, True), ("docs/x.md", 900, False)])
    assert not e_codigo("redesign/x/tests/test_y.py") and e_codigo("redesign/x/y.py") and not e_codigo("README.md")
    print("selftest ok"); return 0


if __name__ == "__main__":
    if "--selftest" in sys.argv: sys.exit(selftest())
    print(historico(int(sys.argv[1]) if len(sys.argv) > 1 else 200))
