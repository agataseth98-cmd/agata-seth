#!/usr/bin/env python3
"""Registro de melhorias (aprimoramento, recado 1819; Humano 17/12/2026: 'siga no registro de melhorias'). So leitura, derivado do que ja existe:
FEITAS = commits recentes de feat/fix/test, cada um com: teste (tocou arquivo de teste ou selftest), reversao (linha 'Reverter:' na mensagem);
ABERTAS = itens 'melhoria:*' da fila de correcao. Nada e gravado nem inventado; commit sem teste ou sem reversao aparece marcado, nao escondido.
Uso: melhorias.py [N commits, padrao 30] | --selftest"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
RAIZ = Path(__file__).resolve().parents[1]
TIPOS = ("feat", "fix", "test")


def _git(*a: str) -> str:
    return subprocess.run(["git", *a], cwd=RAIZ, capture_output=True, text=True, timeout=30).stdout


def feitas(n: int = 30, log: str | None = None, arquivos=None, asserts=None) -> list[dict]:
    """log: saida de 'git log --format=%h%x1f%s%x1f%b%x1e'; arquivos(sha) -> lista de caminhos. Injetaveis para teste."""
    log = log if log is not None else _git("log", f"-{n}", "--format=%h%x1f%s%x1f%b%x1e")
    arquivos = arquivos or (lambda sha: _git("show", "--name-only", "--format=", sha).split())
    # shortcut: 'assert' em linha adicionada conta como selftest; uma linha basta, nao mede cobertura. Upgrade: ler o teste de aceite da spec
    asserts = asserts or (lambda sha: any(l.startswith("+") and " assert " in l + " " for l in _git("show", "--format=", "-U0", sha).splitlines()))
    out = []
    for bloco in log.split("\x1e"):
        if not bloco.strip():
            continue
        sha, assunto, corpo = (bloco.strip("\n").split("\x1f") + ["", ""])[:3]
        if assunto.split(":")[0] not in TIPOS:
            continue
        arq = arquivos(sha)
        out.append({"sha": sha, "assunto": assunto[:90], "tipo": assunto.split(":")[0],
                    "teste": assunto.startswith("test") or any("test" in a or "selftest" in a for a in arq) or asserts(sha),
                    "reversao": "reverter:" in corpo.lower() or "revert" in corpo.lower()})
    return out


def abertas(fila: list[dict]) -> list[dict]:
    return [x for x in fila if x.get("estado") == "aberto" and str(x.get("origem", "")).startswith("melhoria:")]


def texto(f: list[dict], a: list[dict]) -> str:
    sem = [x for x in f if not (x["teste"] and x["reversao"])]
    l = [f"# Melhorias: {len(f)} feitas ({len(f) - len(sem)} com teste e reversao), {len(a)} abertas", "", "## Abertas"]
    l += [f"- {x['origem']}: {x['erro'][:100]}" for x in a] or ["- nenhuma"]
    l += ["", "## Feitas (T=teste R=reversao registrada)"]
    l += [f"- {x['sha']} [{'T' if x['teste'] else '-'}{'R' if x['reversao'] else '-'}] {x['assunto']}" for x in f] or ["- nenhuma"]
    if sem:
        l += ["", f"## Atencao: {len(sem)} sem teste ou sem reversao no commit (marcados '-')"]
    return "\n".join(l)


def selftest() -> int:
    log = "aaa\x1ffeat: x\x1fReverter: git revert aaa\x1e" + "bbb\x1ffix: y\x1f\x1e" + "ccc\x1fdocs: z\x1f\x1e" + "ddd\x1ftest: w\x1fRevert: ok\x1e"
    f = feitas(log=log, arquivos=lambda s: {"aaa": ["scripts/x.py", "redesign/t/test_x.py"], "bbb": ["scripts/y.py"], "ddd": ["t.py"]}[s], asserts=lambda s: s == "bbb")
    assert [x["sha"] for x in f] == ["aaa", "bbb", "ddd"], f            # docs fora
    assert (f[0]["teste"], f[0]["reversao"]) == (True, True) and (f[1]["teste"], f[1]["reversao"]) == (True, False) and f[2]["teste"]
    a = abertas([{"estado": "aberto", "origem": "melhoria:a", "erro": "e"}, {"estado": "fechado", "origem": "melhoria:b"}, {"estado": "aberto", "origem": "decisao:c"}])
    assert [x["origem"] for x in a] == ["melhoria:a"]
    t = texto(f, a)
    assert "[TR] feat: x" in t and "[T-] fix: y" in t and "Atencao: 1 sem" in t
    print("selftest ok"); return 0


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    import fila_correcao
    print(texto(feitas(int(argv[0]) if argv else 30), abertas(fila_correcao.carregar())))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
