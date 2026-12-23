#!/usr/bin/env python3
"""Dry-run de limpeza de worktrees (fila 1748ba1f62): LISTA as worktrees cujo HEAD ja e ancestral de main e que nao tem mudanca nao commitada
(copia garantida no historico). NUNCA remove nada: imprime o comando de remocao para o Humano decidir. Uso: limpar_worktrees.py | --selftest"""
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def git(*a, cwd=RAIZ) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, timeout=60)


def worktrees() -> list[dict]:
    out, atual = [], {}
    for l in git("worktree", "list", "--porcelain").stdout.splitlines() + [""]:
        if not l:
            if atual: out.append(atual)
            atual = {}
        else:
            k, _, v = l.partition(" "); atual[k] = v
    return out


def removiveis(wts: list[dict], eh_ancestral=None, limpa=None) -> list[dict]:
    eh_ancestral = eh_ancestral or (lambda h: git("merge-base", "--is-ancestor", h, "main").returncode == 0)
    limpa = limpa or (lambda p: git("status", "--porcelain", cwd=p).stdout.strip() == "")
    return [w for w in wts if Path(w["worktree"]) != RAIZ and "HEAD" in w and eh_ancestral(w["HEAD"]) and limpa(w["worktree"])]


def selftest() -> int:
    w = [{"worktree": str(RAIZ), "HEAD": "a"}, {"worktree": "/x/1", "HEAD": "b"}, {"worktree": "/x/2", "HEAD": "c"}, {"worktree": "/x/3", "HEAD": "d"}]
    r = removiveis(w, lambda h: h in "bc", lambda p: p != "/x/2")
    assert [x["worktree"] for x in r] == ["/x/1"]  # raiz nunca; nao ancestral fora; suja fora
    print("selftest ok"); return 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    todas = worktrees(); r = removiveis(todas)
    print(f"{len(todas) - 1} worktrees; {len(r)} com HEAD em main e sem mudanca (dry-run, nada removido):")
    for w in r:
        print(f"  git worktree remove {w['worktree']}")
