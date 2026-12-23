#!/usr/bin/env python3
"""O sistema e esqueleto para terceiros (decisao do Humano, 16/12/2026): nome pessoal do Humano nao entra nos arquivos novos.
Os nomes ficam FORA do repositorio, em ~/.local/share/agata/nomes-pessoais.txt (uma linha por nome, 0600); o repositorio nunca os
guarda e esta saida nunca os repete: so arquivo e linha. Historico append-only (propostas, MEMORIAS, logs) e perfis de caminho ficam fora do escopo.
Uso: conferir_anonimato.py [arquivo ...] (padrao: AGENTS.md, skills, republica, scripts/*.py) | --selftest ; saida 1 se achar."""
import os
import re
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
LISTA = Path(os.environ.get("AGATA_NOMES_PESSOAIS", Path.home() / ".local/share/agata/nomes-pessoais.txt"))
PADRAO = ["AGENTS.md", ".agents/skills/*/SKILL.md", "redesign/republica/*.md", "redesign/republica/tests/*.py", "scripts/*.py", "scripts/*.sh"]


def nomes() -> list[str]:
    try:
        return [x.strip() for x in LISTA.read_text(encoding="utf-8").splitlines() if x.strip()]
    except OSError:
        return []


def achar(arquivos: list[Path], ns: list[str]) -> list[tuple[str, int]]:
    rx = re.compile("|".join(re.escape(n) for n in ns), re.I) if ns else None
    out = []
    for a in arquivos:
        if rx is None or not a.is_file():
            continue
        for i, l in enumerate(a.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            if rx.search(l):
                out.append((str(a.relative_to(RAIZ)) if a.is_relative_to(RAIZ) else str(a), i))
    return out


def selftest() -> int:
    d = Path(tempfile.mkdtemp(dir=Path.home() / ".cache")); f = d / "x.md"; f.write_text("ok\nfala com Fulano Teste aqui\n")
    assert achar([f], ["fulano teste"]) == [(str(f), 2)] and achar([f], []) == [] and achar([f], ["ninguem"]) == []
    print("selftest ok"); return 0


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    ns = nomes()
    if not ns:
        print("sem lista de nomes em", LISTA, "(nada a conferir)"); return 0
    arqs = [Path(a) for a in argv] or [p for g in PADRAO for p in RAIZ.glob(g)]
    achados = achar(arqs, ns)
    for arq, n in achados:
        print(f"{arq}:{n}: nome pessoal")
    print(f"{len(achados)} ocorrencia(s) em {len(arqs)} arquivo(s)")
    return 1 if achados else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
