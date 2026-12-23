#!/usr/bin/env python3
"""Publicacao em lote (decisao do Humano, 17/12/2026, opcao B): empurra a main para o GitHub so se TODOS os portoes passarem; nunca force; so fast-forward.
Portoes: (1) main, origin acessivel e origin/main ancestral de HEAD; (2) varredura de segredo sobre o diff do lote; (3) anonimato: so ocorrencia NOVA acima do baseline
(config/anonimato-baseline.json); (4) CI local (usa o resumo se for do HEAD e sem falha, senao roda scripts/ci_sdd_local.sh). Falha de qualquer um: NAO envia, grava no
cache do Conselho e avisa pelo Correio. Uso: publicar.py [--executar] [--sem-ci] | --selftest. Sem --executar e DRY-RUN (roda os portoes, nao envia)."""
import json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
RAIZ = Path(__file__).resolve().parents[1]
BASE = RAIZ / "config/anonimato-baseline.json"

def sh(cmd, cwd=RAIZ, t=1800, **k):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=t, **k)

def novos(atual: dict, base: dict) -> list[str]:
    return [f"{f}: {n} (baseline {base.get(f, 0)})" for f, n in sorted(atual.items()) if n > base.get(f, 0)]

def contar(saida: str) -> dict:
    c = {}
    for l in saida.splitlines():
        m = re.match(r"(.+?):\d+: ", l)
        if m: c[m.group(1)] = c.get(m.group(1), 0) + 1
    return c

def g_git():
    if sh(["git", "branch", "--show-current"]).stdout.strip() != "main": return "nao esta na main"
    if sh(["git", "fetch", "-q", "origin", "main"], t=120).returncode: return "origin inacessivel"
    if sh(["git", "merge-base", "--is-ancestor", "origin/main", "HEAD"]).returncode: return "origin/main nao e ancestral de HEAD (divergiu): nao faz force"
    return ""

def g_segredo(head):
    tmp = tempfile.mkdtemp(prefix="publicar-", dir=os.environ.get("TMPDIR", "/tmp")); wt = Path(tmp) / "wt"
    try:
        if sh(["git", "worktree", "add", "-q", "--detach", str(wt), "origin/main"]).returncode: return "worktree temporario falhou"
        sh(["git", "read-tree", "-u", "--reset", head], cwd=wt)  # HEAD do wt = origin/main; indice = lote
        r = sh(["bash", "-c", f"source {RAIZ}/scripts/varredura_segredo.sh && checar_segredo"], cwd=wt, t=300)
        return "" if r.returncode == 0 else ("varredura de segredo achou algo: " + (r.stdout + r.stderr)[-300:].replace("\n", " "))
    finally:
        sh(["git", "worktree", "remove", "--force", str(wt)]); shutil.rmtree(tmp, ignore_errors=True)

def g_anonimato():
    r = sh(["python3", "scripts/conferir_anonimato.py"], t=300); base = json.loads(BASE.read_text())["contagens"]
    n = novos(contar(r.stdout), base)
    return ("anonimato: ocorrencia nova em " + "; ".join(n)) if n else ""

def g_ci(head, sem_ci):
    if sem_ci: return ""
    u = Path.home() / ".cache/agata/ci/ultimo.json"
    try:
        d = json.loads(u.read_text())
        if str(d.get("head", "")).startswith(head[:7]) and not d.get("falha"): return ""
    except Exception: pass
    r = sh(["bash", "scripts/ci_sdd_local.sh"], t=1700)
    return "" if r.returncode == 0 else "CI local falhou: " + (r.stdout + r.stderr)[-300:].replace("\n", " ")

def avisar(msg):
    sh(["python3", "redesign/router/cache_conselho.py", "anotar", "--autor", "publicar.py", "--tipo", "fato", msg], t=60)

def main(a):
    head = sh(["git", "rev-parse", "HEAD"]).stdout.strip(); falhas = []
    e = g_git()
    if e: falhas.append(e)
    else:
        n = int(sh(["git", "rev-list", "--count", "origin/main..HEAD"]).stdout.strip() or 0)
        if n == 0: print("nada a publicar"); return 0
        for nome, f in (("segredo", lambda: g_segredo(head)), ("anonimato", g_anonimato), ("ci", lambda: g_ci(head, "--sem-ci" in a))):
            e = f(); print(f"portao {nome}: {'FALHOU' if e else ('PULADO (--sem-ci)' if nome == 'ci' and '--sem-ci' in a else 'OK')}")
            if e: falhas.append(e); break
    if falhas:
        avisar("PUBLICACAO BLOQUEADA (nada enviado): " + " | ".join(falhas)); print("BLOQUEADO:", *falhas, sep="\n  "); return 1
    if "--executar" not in a: print(f"DRY-RUN ok: {n} commits passariam nos portoes (use --executar)"); return 0
    r = sh(["git", "push", "origin", "main"], t=300)
    avisar(f"PUBLICACAO: {n} commits de {head[:8]} enviados (fast-forward, sem force)" if r.returncode == 0 else "PUBLICACAO FALHOU no push: " + r.stderr[-200:])
    print(r.stdout + r.stderr); return r.returncode

def selftest():
    assert novos({"a": 2, "b": 1}, {"a": 2}) == ["b: 1 (baseline 0)"] and novos({"a": 1}, {"a": 2}) == []
    assert contar("x/y.py:3: nome pessoal\nx/y.py:9: nome pessoal\n19 ocorrencia(s)") == {"x/y.py": 2}
    print("selftest ok")

if __name__ == "__main__":
    if "--selftest" in sys.argv: selftest(); sys.exit(0)
    sys.exit(main(sys.argv[1:]))
