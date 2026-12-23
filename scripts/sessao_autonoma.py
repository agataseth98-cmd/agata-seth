#!/usr/bin/env python3
"""Sessao autonoma com travas (recado 1833; proposta, DESLIGADA por padrao). Roda UMA tarefa estruturada do Claude headless numa worktree
isolada, sem ninguem olhando, e devolve diff + recibo. Nunca commita, nunca aplica, nunca assina: o resultado e um .diff para o Humano revisar.
Travas: arquivo ATIVO (so o Humano cria) e ausencia de PARAR; limite por hora; orcamento em USD e timeout; ferramentas permitidas e proibidas;
escrita so nos caminhos da tarefa (fora de seguranca/segredo/raiz de confianca); autor do recibo NAO comeca com 'claude' (nao vale como recibo do vigia).
Uso: sessao_autonoma.py ligar TAREFA.json (por demanda: fila + ATIVO de 1 execucao) | rodar ARQUIVO_TAREFA.json | estado | --selftest"""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DIR = Path(os.environ.get("AGATA_SESSAO_AUTONOMA", Path.home() / ".local/share/agata/sessao-autonoma"))
MAX_POR_HORA = 2
ORCAMENTO_USD = "1.00"
TIMEOUT_S = 900
AUTOR = "sessao-autonoma"  # nao comeca com 'claude': recibo da sessao autonoma nunca conta como recibo do vigia
PROIBIDOS = (".git", "propostas", "scripts/aprovar.sh", ".gitignore", "SELOS.txt", "models/manifest.json", ".allowed_signers", ".env", "CHAVES")
NEGADAS = ("Bash(git push:*)", "Bash(git commit:*)", "Bash(sudo:*)", "Bash(rm:*)", "Bash(curl:*)", "Bash(ssh:*)", "Read(~/.config/agata/**)")
PERMITIDAS = ("Read", "Grep", "Glob", "Edit", "Write")  # sem Bash: a sessao nao executa codigo; o teste de aceite roda DEPOIS, no sandbox
_ID = re.compile(r"^[a-z0-9][a-z0-9-]{2,40}$")
_TESTE = re.compile(r"^python3 -m pytest -q( [\w./-]+)+$")


class Recusa(Exception):
    pass


def validar(t: dict) -> dict:
    if not isinstance(t, dict) or not _ID.match(str(t.get("id", ""))) or not str(t.get("objetivo", "")).strip():
        raise Recusa("tarefa precisa de id (a-z0-9-), objetivo")
    escreve = t.get("pode_escrever")
    if not isinstance(escreve, list) or not escreve or not all(isinstance(p, str) for p in escreve):
        raise Recusa("pode_escrever: lista nao vazia de caminhos")
    for p in escreve:
        c = Path(p)
        if c.is_absolute() or ".." in c.parts or any(c.parts[:1] == (x,) or p == x or p.endswith("/" + x) for x in PROIBIDOS):
            raise Recusa(f"caminho nao permitido: {p}")
    if not _TESTE.match(str(t.get("teste", ""))) or any(".." in x for x in t["teste"].split()):
        raise Recusa("teste: so 'python3 -m pytest -q <arquivos>' (sem '..')")
    return t


def travas(agora: float) -> dict:
    if not (DIR / "ATIVO").exists():
        raise Recusa("desligada: o Humano cria o arquivo ATIVO para ligar")
    if (DIR / "PARAR").exists():
        raise Recusa("parada humana: arquivo PARAR presente")
    est_p = DIR / "estado.json"
    est = json.loads(est_p.read_text()) if est_p.exists() else {}
    recentes = [x for x in est.get("execucoes", []) if agora - x < 3600]
    if len(recentes) >= MAX_POR_HORA:
        raise Recusa(f"limite de {MAX_POR_HORA} execucoes por hora")
    return {"execucoes": recentes + [agora]}


def comando(t: dict, wt: Path) -> list[str]:
    pacote = (f"Objetivo: {t['objetivo']}\nPode ESCREVER: {', '.join(t['pode_escrever'])}\nTeste de aceite: {t['teste']}\n"
              "Nao commite, nao aplique, nao publique. Pare quando o teste passar e descreva o que mudou em 5 linhas.")
    # --setting-sources "": sem hooks/settings de usuario e projeto; NAO usar --bare: ele pula o login (OAuth) e a chamada volta api_error com custo 0 (medido 17/12); --permission-mode dontAsk: ferramenta fora da lista e negada, sem perguntar
    return ["claude", "-p", pacote, "--setting-sources", "", "--permission-mode", "dontAsk", "--model", "claude-sonnet-5-5", "--max-budget-usd", ORCAMENTO_USD, "--no-session-persistence",
            "--output-format", "json", "--allowedTools", *PERMITIDAS, "--disallowedTools", *NEGADAS, "--add-dir", str(wt)]


def sandbox(wt: Path, teste: str, rodar_cmd=None) -> bool:
    """Teste de aceite FORA da sessao e DENTRO do sandbox de systemd (o mesmo do OpenCode): sem segredo, sem ssh, sem rede, escrita so na worktree.
    O codigo que o modelo escreveu roda aqui, nunca solto. Sem systemd-run, falha fechado (False)."""
    h = str(Path.home())
    cmd = ["systemd-run", "--user", "--wait", "--pipe", "--collect", "--quiet", "--working-directory", str(wt),
           "-p", "NoNewPrivileges=yes", "-p", "PrivateTmp=yes", "-p", "ProtectSystem=strict", "-p", "ProtectHome=read-only", "-p", "PrivateNetwork=yes",
           "-p", f"ReadWritePaths={wt}", "-p", f"InaccessiblePaths={h}/.config/agata {h}/.ssh {h}/.gnupg", "-p", "RuntimeMaxSec=600", "-p", "MemoryMax=2G",
           "-E", "PATH=/usr/local/bin:/usr/bin:/bin", "-E", f"HOME={h}", "--", *teste.split(), "-p", "no:cacheprovider"]
    try:
        return (rodar_cmd or (lambda c: subprocess.run(c, capture_output=True, timeout=700)))(cmd).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def fora_do_escopo(porcelain: str, pode: list[str]) -> list[str]:
    caminhos = [l[3:].split(" -> ")[-1].strip().strip('"') for l in porcelain.splitlines() if l.strip()]
    return [c for c in caminhos if not any(c == p or c.startswith(p.rstrip("/") + "/") for p in pode)]


def rodar(t: dict, agora: float | None = None, executor=None, enviar=None) -> dict:
    agora = agora or time.time()
    t = validar(t)
    est = travas(agora)
    (DIR / "ATIVO").unlink(missing_ok=True)  # o ATIVO vale para UMA execucao (gasto por demanda, como o resto do sistema); religar e ato do Humano
    wt = RAIZ / ".claude" / "worktrees" / f"auto-{t['id']}"
    if wt.exists():
        raise Recusa(f"worktree auto-{t['id']} ja existe: remova-a ou use outro id")
    subprocess.run(["git", "worktree", "add", "-q", "--detach", str(wt), "HEAD"], cwd=RAIZ, check=True, timeout=60)
    DIR.mkdir(parents=True, exist_ok=True); (DIR / "estado.json").write_text(json.dumps(est))
    custo = None  # fica None se o tempo estourar antes de medir
    try:
        saida = (executor or (lambda c, w: subprocess.run(c, cwd=w, capture_output=True, text=True, timeout=TIMEOUT_S)))(comando(t, wt), wt)
        try: custo = json.loads(getattr(saida, "stdout", "") or "{}").get("total_cost_usd")  # gasto real, para o teto sair de medida
        except ValueError: custo = None
        subprocess.run(["git", "add", "-A"], cwd=wt, check=True, timeout=60)  # inclui arquivo NOVO no diff
        fora = fora_do_escopo(subprocess.run(["git", "status", "--porcelain"], cwd=wt, capture_output=True, text=True, timeout=60).stdout, t["pode_escrever"])
        verde = not fora and sandbox(wt, t["teste"])  # fora do escopo: nem roda o teste
        diff = subprocess.run(["git", "diff", "--cached"], cwd=wt, capture_output=True, text=True, timeout=60).stdout
    except subprocess.TimeoutExpired:
        verde, diff, fora = False, "", []
    saida = RAIZ / "propostas" / f"auto-{t['id']}.diff"
    saida.parent.mkdir(exist_ok=True); saida.write_text(diff)
    res = {"custo_usd": custo, "id": t["id"], "teste_verde": verde, "fora_do_escopo": fora, "linhas_de_diff": diff.count("\n"), "diff": str(saida), "worktree": str(wt)}
    (enviar or _recibo)(f"tarefa {t['id']}: teste {'VERDE' if verde else 'VERMELHO'}{' (FORA DO ESCOPO: ' + ', '.join(fora) + ')' if fora else ''}, {res['linhas_de_diff']} linhas de diff, custo USD {custo}, em {saida.name}. "
                        f"NADA foi commitado nem aplicado; revisao do Humano. Reverter: git worktree remove --force {wt.name}.")
    return res


def ligar(arq: str) -> str:
    """Por demanda: valida a tarefa, coloca na fila e cria o ATIVO (o vigia a pega na proxima rodada). So o Humano roda isto."""
    t = validar(json.loads(Path(arq).read_text()))
    (DIR / "tarefas").mkdir(parents=True, exist_ok=True)
    (DIR / "tarefas" / f"{t['id']}.json").write_text(json.dumps(t, ensure_ascii=False))
    (DIR / "ATIVO").write_text("")
    return t["id"]


def _recibo(texto: str) -> None:
    sys.path.insert(0, str(RAIZ / "scripts"))
    import correio
    correio.enviar(correio.URL, AUTOR, "Sessao autonoma", texto)


def selftest() -> int:
    global DIR
    DIR = Path(tempfile.mkdtemp(dir=Path.home() / ".cache"))
    ok = {"id": "tarefa-um", "objetivo": "x", "pode_escrever": ["scripts/a.py"], "teste": "python3 -m pytest -q redesign/t.py"}
    assert validar(ok) is ok
    for ruim in ({**ok, "id": "Ruim!"}, {**ok, "pode_escrever": ["/etc/passwd"]}, {**ok, "pode_escrever": ["../x"]}, {**ok, "pode_escrever": ["propostas/a.diff"]},
                 {**ok, "pode_escrever": ["scripts/aprovar.sh"]}, {**ok, "pode_escrever": [".gitignore"]}, {**ok, "teste": "rm -rf /"}, {**ok, "pode_escrever": []}):
        try: validar(ruim); raise SystemExit(f"deveria recusar {ruim}")
        except Recusa: pass
    try: travas(1000.0); raise SystemExit("desligada deveria recusar")
    except Recusa: pass
    (DIR / "ATIVO").write_text("")
    assert travas(1000.0)["execucoes"] == [1000.0]
    (DIR / "estado.json").write_text(json.dumps({"execucoes": [900.0, 950.0]}))
    try: travas(1000.0); raise SystemExit("limite por hora deveria recusar")
    except Recusa: pass
    assert travas(5000.0)  # uma hora depois libera
    (DIR / "PARAR").write_text("")
    try: travas(5000.0); raise SystemExit("PARAR deveria recusar")
    except Recusa: pass
    for ruim in ({**ok, "teste": "python3 -m pytest -q ../x.py"},):
        try: validar(ruim); raise SystemExit("teste com .. deveria recusar")
        except Recusa: pass
    assert fora_do_escopo(" M scripts/a.py\n?? scripts/outro.py\nR  x.py -> scripts/a.py", ["scripts/a.py"]) == ["scripts/outro.py"]
    c = comando(ok, Path("/w"))
    assert "--bare" not in c and c[c.index("--setting-sources") + 1] == "" and "dontAsk" in c and not any("Bash" in x and "(" not in x for x in c) and "Bash(python3 -m pytest:*)" not in c
    assert "--max-budget-usd" in c and "Bash(git commit:*)" in c and "Bash(git push:*)" in c and "--no-session-persistence" in c and not AUTOR.startswith("claude")
    tj = DIR / "t.json"; tj.write_text(json.dumps(ok)); (DIR / "ATIVO").unlink(missing_ok=True)
    assert ligar(str(tj)) == "tarefa-um" and (DIR / "ATIVO").exists() and (DIR / "tarefas" / "tarefa-um.json").exists()
    try: ligar(str(tj.with_name("nao.json"))); raise SystemExit("arquivo ausente deveria falhar")
    except OSError: pass
    import shutil; shutil.rmtree(DIR, ignore_errors=True)  # sem residuo
    print("selftest ok"); return 0


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    if argv[:1] == ["estado"]:
        print("ATIVO" if (DIR / "ATIVO").exists() else "desligada", "| PARAR" if (DIR / "PARAR").exists() else ""); return 0
    if argv[:1] == ["ligar"] and len(argv) == 2:
        try:
            print("ligada para 1 execucao:", ligar(argv[1])); return 0
        except (Recusa, OSError, ValueError) as e:
            print("recusado:", e, file=sys.stderr); return 2
    if argv[:1] == ["rodar"] and len(argv) == 2:
        try:
            print(json.dumps(rodar(json.loads(Path(argv[1]).read_text())), ensure_ascii=False))
        except Recusa as e:
            print("recusado:", e, file=sys.stderr); return 2
        return 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
