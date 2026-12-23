#!/usr/bin/env python3
"""Cascata da memoria (quente -> morno -> frio), em duas etapas.

preparar --pacote DIR: copia as camadas para DIR/novo, tira do morno as entradas
ja identicas a um bloco frio, roda migrar_periodo.py --aplicar ate "nada a migrar"
(teto de 30), confere com verificar_migracao_periodo.py e grava
propostas/cascata-memoria-AAAAMMDD.diff. Nada de canon e escrito fora disso.
aplicar --pacote DIR --diff ARQ: so aplica com propostas/APROVADO-<nome> assinado
pelo Humano (ssh; raiz de confianca = HEAD:propostas/.allowed_signers). Falha antes
do commit restaura tudo.
--selftest: prova os dois caminhos num repo git temporario (chave descartavel).
"""
import argparse
import difflib
import hashlib
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import datetime
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
RAIZ_PADRAO = SCRIPTS.parent
NS = "agata-aprovacao-p8"
PRINCIPAL = "agata-humano"
MAX_PASSADAS = 30
CO_AUTOR = "Co-Authored-By: Claude Haiku 5.5 <noreply@anthropic.com>"
MARCA_DIFF = re.compile(r"cascata-memoria-\d{8}\.diff")
PADRAO_ARQ = re.compile(r"MEMÓRIAS\.md|MEMORIAS-MORNO\.md|memoria/frio/MEMORIAS-FRIO-[A-Za-z0-9._-]+\.md")
QUENTE, MORNO = "MEMÓRIAS.md", "MEMORIAS-MORNO.md"


class Falha(Exception):
    pass


def _modulo(nome):
    spec = importlib.util.spec_from_file_location(nome, SCRIPTS / f"{nome}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MIG = _modulo("migrar_periodo")
VER = _modulo("verificar_migracao_periodo")


def _ler(p: Path) -> str:
    return p.read_bytes().decode("utf-8")


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def sha_txt(t: str) -> str:
    return hashlib.sha256(t.encode("utf-8")).hexdigest()


def gravar(p: Path, dados: bytes) -> None:
    """Escrita atomica: temporario no mesmo diretorio e os.replace."""
    p.parent.mkdir(parents=True, exist_ok=True)
    modo = p.stat().st_mode & 0o777 if p.exists() else 0o644
    fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=".cascata-")
    with os.fdopen(fd, "wb") as f:
        f.write(dados)
    os.chmod(tmp, modo)
    os.replace(tmp, p)


def _run(args, **kw) -> str:
    r = subprocess.run(args, capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL, **kw)
    if r.returncode != 0:
        raise Falha(f"{args[0]} saiu {r.returncode}: {(r.stderr or r.stdout).strip()[-300:]}")
    return r.stdout


def _frio_rels(base: Path) -> list[str]:
    return [f"memoria/frio/{p.name}" for p in sorted((base / "memoria/frio").glob("MEMORIAS-FRIO-*.md"))]


def camadas(base: Path) -> list[str]:
    return [QUENTE, MORNO, *_frio_rels(base)]


def pecas(texto: str) -> list[str]:
    bloco, entradas = VER.dividir(texto)
    return [VER.normalizar(p) for p in ([bloco] if bloco else []) + entradas]


def removidas_do_morno(morno: str, frios: list[str]) -> list[str]:
    """Entradas do morno ja identicas a um bloco frio: saem do morno, nao vao a bloco novo."""
    no_frio = set()
    for t in frios:
        no_frio.update(pecas(t))
    _, entradas = VER.dividir(morno)
    return [e for e in entradas if VER.normalizar(e) in no_frio]


def desduplicar(novo: Path) -> list[str]:
    morno = _ler(novo / MORNO)
    rem = removidas_do_morno(morno, [_ler(novo / r) for r in _frio_rels(novo)])
    if rem:
        txt = morno
        for e in rem:
            i = txt.index(e)
            txt = txt[:i] + txt[i + len(e):]
        if len(VER.dividir(txt)[1]) != len(VER.dividir(morno)[1]) - len(rem):
            raise Falha("desduplicacao tocou entradas alem das removidas")
        gravar(novo / MORNO, txt.encode("utf-8"))
    return rem


def passadas(novo: Path) -> int:
    for n in range(1, MAX_PASSADAS + 1):
        r = subprocess.run([sys.executable, str(novo / "scripts/migrar_periodo.py"), "--aplicar"],
                           capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL)
        if r.returncode != 0:
            raise Falha(f"migrar_periodo saiu {r.returncode}: {r.stderr.strip()[-300:]}")
        if "nada a migrar" in r.stdout:
            return n - 1
        if "aplicado." not in r.stdout:
            raise Falha(f"saida inesperada do migrar_periodo na passada {n}")
    raise Falha(f"teto de {MAX_PASSADAS} passadas estourado")


def conteudo(textos: list[str]) -> Counter:
    c = Counter()
    for t in textos:
        c.update(pecas(t))
    return c


def diferencas(antes: Counter, depois: Counter) -> list[str]:
    out = [f"perdido: {k[:60]!r}" for k in antes if k not in depois]
    out += [f"inventado: {k[:60]!r}" for k in depois if k not in antes]
    out += [f"duplicado a mais: {k[:60]!r}" for k in depois if k in antes and depois[k] > antes[k]]
    return out


def conferir(raiz: Path, novo: Path, efetivo: Path) -> None:
    # Verificador por numero (antes = efetivo, pos-dedup); conteudo contra a raiz original,
    # tolerando so a queda de copia que a dedup removeu (a entrada tem gemea no frio).
    falhas, novos = VER.verificar([str(efetivo / r) for r in camadas(efetivo)],
                                  [str(novo / r) for r in camadas(novo)])
    if novos:
        falhas.append(f"entradas sem origem: {novos}")
    falhas += diferencas(conteudo([_ler(raiz / r) for r in camadas(raiz)]),
                         conteudo([_ler(novo / r) for r in camadas(novo)]))
    if falhas:
        raise Falha("conferencia reprovou: " + " | ".join(falhas[:5]))


def _montar_diff(raiz: Path, novo: Path) -> str:
    cab = []
    for rel in camadas(novo):
        if (raiz / rel).is_file() and sha(raiz / rel) == sha(novo / rel):
            continue
        ignorado = subprocess.run(["git", "-C", str(raiz), "check-ignore", "-q", "--", rel], stdin=subprocess.DEVNULL).returncode
        if ignorado != 0:
            raise Falha(f"{rel} mudou e nao e ignorado pelo git; fora do escopo")
        cab.append(f"# {sha(novo / rel)}  {rel}")
    for rel in (QUENTE, MORNO):
        cab += [f"# base {sha_txt(p)}" for p in pecas(_ler(raiz / rel))]
    corpo = []
    for s in ("SELOS.txt", "SELOS.chain"):
        antigo, novo_l = _ler(raiz / s).splitlines(True), _ler(novo / s).splitlines(True)
        if antigo != novo_l:
            corpo += difflib.unified_diff(antigo, novo_l, f"a/{s}", f"b/{s}")
    return "".join(linha + "\n" for linha in cab) + "".join(corpo)


def preparar(raiz: Path, pacote: Path):
    raiz, pacote = raiz.resolve(), pacote.resolve()
    for rel in (QUENTE, MORNO, "SELOS.txt", "SELOS.chain"):
        if not (raiz / rel).is_file():
            raise Falha(f"camada ausente em {raiz}: {rel}")
    if subprocess.run(["git", "-C", str(raiz), "diff", "--quiet", "HEAD", "--", "SELOS.txt", "SELOS.chain"], stdin=subprocess.DEVNULL).returncode != 0:
        raise Falha("SELOS.txt/SELOS.chain diferem do HEAD; comite antes de preparar")
    diff = raiz / "propostas" / f"cascata-memoria-{datetime.now():%Y%m%d}.diff"
    if diff.exists():
        raise Falha(f"{diff} ja existe; nao sobrescrevo")
    frios = [_ler(raiz / r) for r in _frio_rels(raiz)]
    if not removidas_do_morno(_ler(raiz / MORNO), frios):
        dry = subprocess.run([sys.executable, str(raiz / "scripts/migrar_periodo.py")],
                             capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL)
        if dry.returncode != 0:
            raise Falha(f"migrar_periodo (so leitura) saiu {dry.returncode}")
        if "nada a migrar" in dry.stdout:
            print("nada a migrar: nenhum arquivo gravado")
            return None
    novo, efetivo = pacote / "novo", pacote / "efetivo"
    if novo.exists():
        raise Falha(f"{novo} ja existe; escolha outro --pacote")
    for d in ("scripts", ".githooks"):
        shutil.copytree(raiz / d, novo / d, ignore=shutil.ignore_patterns("__pycache__"))
    for rel in [*camadas(raiz), "SELOS.txt", "SELOS.chain"]:
        (novo / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(raiz / rel, novo / rel)
    rem = desduplicar(novo)
    for rel in camadas(novo):
        (efetivo / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(novo / rel, efetivo / rel)
    n = passadas(novo)
    if n == 0 and not rem:
        print("nada a migrar: nenhum arquivo gravado")
        return None
    conferir(raiz, novo, efetivo)
    gravar(diff, _montar_diff(raiz, novo).encode("utf-8"))
    novos = [r for r in camadas(novo) if r not in camadas(raiz)]
    print(f"preparado: {n} passada(s); {len(rem)} entrada(s) do morno ja estavam no frio; "
          f"blocos novos {novos}; diff {diff}")
    return diff


def _ler_diff(diff: Path):
    linhas = _ler(diff).splitlines(True)
    n = 0
    while n < len(linhas) and linhas[n].startswith("#"):
        n += 1
    cab = []
    for linha in linhas[:n]:
        if m := re.fullmatch(r"# ([0-9a-f]{64})  (.+)\n", linha):
            cab.append(("arq", m.group(2), m.group(1)))
        elif m := re.fullmatch(r"# base ([0-9a-f]{64})\n", linha):
            cab.append(("base", "", m.group(1)))
        else:
            raise Falha("linha de cabecalho desconhecida no .diff")
    return cab, "".join(linhas[n:])


def _restaurar(raiz, pacote, ts, bak, alterados, criados, movidos, staged):
    if staged:
        subprocess.run(["git", "-C", str(raiz), "reset", "-q", "--", *staged], capture_output=True, stdin=subprocess.DEVNULL)
    for origem, alvo in reversed(movidos):
        if alvo.exists():
            shutil.move(str(alvo), str(origem))
    for rel in alterados:
        gravar(raiz / rel, (bak / rel).read_bytes())
    for f in criados:
        if f.exists():
            (pacote / f"restaurado-{ts}").mkdir(parents=True, exist_ok=True)
            shutil.move(str(f), str(pacote / f"restaurado-{ts}" / f.name))


def aplicar(raiz: Path, pacote: Path, diff_arg) -> None:
    raiz, pacote = raiz.resolve(), pacote.resolve()
    diff = Path(diff_arg)
    diff = (diff if diff.is_absolute() else raiz / diff).resolve()
    if diff.parent != (raiz / "propostas").resolve() or not MARCA_DIFF.fullmatch(diff.name):
        raise Falha("diff precisa estar em propostas/ e se chamar cascata-memoria-AAAAMMDD.diff")
    if not diff.is_file():
        raise Falha(f"{diff} nao existe")
    nome = diff.stem
    aprov = raiz / "propostas" / f"APROVADO-{nome}"
    if not aprov.is_file():
        raise Falha(f"sem assinatura: falta propostas/APROVADO-{nome}")
    dsha = sha(diff)
    texto = _ler(aprov)
    m = re.search(r"^diff-sha256: ([0-9a-f]{64})$", texto, re.M)
    if not m or m.group(1) != dsha:
        raise Falha("diff-sha256 do APROVADO nao confere com o .diff")
    sig = re.search(r"-----BEGIN SSH SIGNATURE-----.*?-----END SSH SIGNATURE-----", texto, re.S)
    if not sig:
        raise Falha("APROVADO sem assinatura ssh")
    signers = _run(["git", "-C", str(raiz), "show", "HEAD:propostas/.allowed_signers"])
    with tempfile.TemporaryDirectory(prefix="cascata-assin-") as td:
        td = Path(td)
        (td / "signers").write_text(signers, encoding="utf-8")
        (td / "sig").write_text(sig.group(0) + "\n", encoding="utf-8")
        r = subprocess.run(["ssh-keygen", "-Y", "verify", "-f", str(td / "signers"), "-I", PRINCIPAL,
                            "-n", NS, "-s", str(td / "sig")],
                           input=f"{dsha}  {nome}", capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise Falha("assinatura invalida para este .diff")

    cab, corpo = _ler_diff(diff)
    novo = pacote / "novo"
    arqs = [(rel, h) for t, rel, h in cab if t == "arq"]
    for rel, h in arqs:
        if not PADRAO_ARQ.fullmatch(rel):
            raise Falha(f"caminho fora do escopo no .diff: {rel!r}")
        if not (novo / rel).is_file() or sha(novo / rel) != h:
            raise Falha(f"{rel}: pacote nao bate com o hash do .diff")
    base = Counter(h for t, _, h in cab if t == "base")
    atual = Counter(sha_txt(p) for r in (QUENTE, MORNO) for p in pecas(_ler(raiz / r)))
    if base != atual:
        raise Falha("quente/morno mudaram desde a preparacao; gere o pacote de novo")
    criados = [raiz / rel for rel, _ in arqs if rel.startswith("memoria/frio/")]
    for f in criados:
        if f.exists():
            raise Falha(f"{f.name} ja existe no raiz")
    alterados = [rel for rel, _ in arqs if not rel.startswith("memoria/frio/")]
    if corpo.strip():
        alterados += ["SELOS.txt", "SELOS.chain"]
    if subprocess.run(["git", "-C", str(raiz), "diff", "--cached", "--quiet"], stdin=subprocess.DEVNULL).returncode != 0:
        raise Falha("ha mudanca no indice (staged); nao aplico")

    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    bak = pacote / f"backup-{ts}"
    for rel in alterados:
        gravar(bak / rel, (raiz / rel).read_bytes())
    patch = bak / "selos.patch"
    if corpo.strip():
        gravar(patch, corpo.encode("utf-8"))
        _run(["git", "-C", str(raiz), "apply", "--check", str(patch)])

    dest = raiz / "propostas" / "aplicadas"
    movidos, staged = [], []
    try:
        if (dest / diff.name).exists() or (dest / aprov.name).exists():
            raise Falha("ja existe em propostas/aplicadas/")
        for rel, _ in arqs:
            gravar(raiz / rel, (novo / rel).read_bytes())
        if corpo.strip():
            _run(["git", "-C", str(raiz), "apply", str(patch)])
            for s in ("SELOS.txt", "SELOS.chain"):
                if sha(raiz / s) != sha(novo / s):
                    raise Falha(f"{s} depois do git apply difere do pacote")
        _run(["bash", "scripts/selar.sh", "--check"], cwd=str(raiz))
        dest.mkdir(parents=True, exist_ok=True)
        for origem in (diff, aprov):
            alvo = dest / origem.name
            shutil.move(str(origem), str(alvo))
            movidos.append((origem, alvo))
        staged = ["SELOS.txt", "SELOS.chain", *(str(a.relative_to(raiz)) for _, a in movidos)]
        _run(["git", "-C", str(raiz), "add", "-f", "--", *staged])
        # o .diff da proposta costuma estar versionado: o caminho antigo sai no mesmo commit
        antigos = [str(o.relative_to(raiz)) for o, _ in movidos]
        staged += antigos
        _run(["git", "-C", str(raiz), "rm", "--cached", "-q", "--ignore-unmatch", "--", *antigos])
        msg = f"selo: cascata de memoria {datetime.now():%Y-%m-%d} (assinado pelo Humano)\n\n{CO_AUTOR}"
        _run(["git", "-C", str(raiz), "commit", "-q", "-m", msg])
    except BaseException as exc:
        _restaurar(raiz, pacote, ts, bak, alterados, criados, movidos, staged)
        raise Falha(f"{exc}; estado anterior restaurado") from exc

    for f in criados:
        tag = f"{f.stem}-final"
        if subprocess.run(["git", "-C", str(raiz), "rev-parse", "-q", "--verify", f"refs/tags/{tag}"],
                          capture_output=True, stdin=subprocess.DEVNULL).returncode != 0:
            if subprocess.run(["git", "-C", str(raiz), "tag", tag], stdin=subprocess.DEVNULL).returncode != 0:
                print(f"AVISO: commit feito, tag falhou; rode: git tag {tag}")
    head = _run(["git", "-C", str(raiz), "rev-parse", "--short", "HEAD"]).strip()
    print(f"aplicado: commit {head}; tags {[f.stem + '-final' for f in criados]}")
    print(f"reverter: git revert {head}; copiar {bak}/{{{QUENTE},{MORNO}}} de volta para a raiz; "
          f"mover para fora de memoria/frio/ os blocos {[f.name for f in criados]}")


# ---------------------------------------------------------------- selftest

def _escrever(p: Path, texto: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(texto, encoding="utf-8")


def _entrada(n: int) -> str:
    return f"({n}) FATO — 01/01/2000\ncorpo {n}\n\n"


def _montar(base: Path, pub: str) -> Path:
    repo = base / "repo"
    for d in ("scripts", ".githooks", "propostas"):
        (repo / d).mkdir(parents=True)
    for n in ("migrar_periodo.py", "verificar_migracao_periodo.py", "selar.sh", "cascata_memoria.py"):
        shutil.copy2(SCRIPTS / n, repo / "scripts" / n)
    _escrever(repo / ".githooks/gerar-hidratacao.sh", "JANELA_ORCAMENTO_CHARS=300\n")
    _escrever(repo / ".githooks/pre-commit", '#!/bin/sh\n[ -n "$CASCATA_FORCAR_FALHA" ] && exit 1\nexit 0\n')
    (repo / ".githooks/pre-commit").chmod(0o755)
    _escrever(repo / ".gitignore", "MEMÓRIAS.md\nMEMORIAS-MORNO.md\nmemoria/frio/\npropostas/\n")
    _escrever(repo / "propostas/.allowed_signers", f"{PRINCIPAL} {pub}\n")
    cab_camada = f"# camada\n\n{MIG.MARCADOR} -- nao editar -->\n\n"
    # frio A e B repetem (1), como os blocos de 07/12 do real; frio A tem (5)
    _escrever(repo / "memoria/frio/MEMORIAS-FRIO-2000-01-01.md",
              "# frio A\n\n" + "".join(_entrada(n) for n in (1, 2, 5)))
    _escrever(repo / "memoria/frio/MEMORIAS-FRIO-2000-01-02.md",
              "# frio B\n\n" + "".join(_entrada(n) for n in (1, 3)))
    # morno tem (5), identica ao frio A: deve sair do morno, nao ir a bloco novo
    _escrever(repo / MORNO, cab_camada + _entrada(5) + "".join(_entrada(n) for n in range(1000, 1400)))
    _escrever(repo / QUENTE, cab_camada + "".join(_entrada(n) for n in range(2000, 2011)))
    _run(["bash", "scripts/selar.sh", "memoria/frio/MEMORIAS-FRIO-2000-01-01.md"], cwd=str(repo))
    _run(["bash", "scripts/selar.sh", "memoria/frio/MEMORIAS-FRIO-2000-01-02.md"], cwd=str(repo))
    _run(["bash", "scripts/selar.sh", "--iniciar-cadeia"], cwd=str(repo))
    g = ["git", "-C", str(repo)]
    _run([*g, "init", "-q"])
    for k, v in [("user.name", "selftest"), ("user.email", "selftest@invalid"),
                 ("commit.gpgsign", "false"), ("tag.gpgSign", "false"),
                 ("core.hooksPath", str(repo / ".githooks"))]:
        _run([*g, "config", k, v])
    _run([*g, "add", "-f", ".gitignore", "scripts", ".githooks", "propostas/.allowed_signers",
          "SELOS.txt", "SELOS.chain"])
    _run([*g, "commit", "-q", "-m", "base do selftest"])
    return repo


def _estado(repo: Path) -> dict:
    alvos = ["SELOS.txt", "SELOS.chain", *camadas(repo)]
    e = {a: sha(repo / a) for a in alvos}
    e["HEAD"] = _run(["git", "-C", str(repo), "rev-parse", "HEAD"]).strip()
    e["tags"] = _run(["git", "-C", str(repo), "tag"]).split()
    e["status"] = _run(["git", "-C", str(repo), "status", "--porcelain"])
    return e


def _afirma(ok: bool, msg: str) -> None:
    if not ok:
        raise AssertionError(msg)
    print(f"PASS {msg}")


def _recusa(fn, trecho: str) -> None:
    try:
        fn()
    except Falha as exc:
        _afirma(trecho in str(exc), f"recusou ({trecho}): {exc}")
        return
    raise AssertionError(f"esperava recusa ({trecho}) e aplicou")


def _assinar(chave: Path, diff: Path, aprov: Path) -> None:
    msg = chave.parent / f"msg-{chave.name}.txt"
    msg.write_text(f"{sha(diff)}  {diff.stem}", encoding="utf-8")
    _run(["ssh-keygen", "-Y", "sign", "-f", str(chave), "-n", NS, str(msg)])
    sig = Path(str(msg) + ".sig").read_text(encoding="utf-8")
    gravar(aprov, f"diff-sha256: {sha(diff)}\n{sig}".encode("utf-8"))


def selftest() -> int:
    with tempfile.TemporaryDirectory(prefix="cascata-selftest-") as tmp:
        t = Path(tmp)
        chave, intrusa = t / "chave", t / "intrusa"
        for k in (chave, intrusa):
            _run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "selftest", "-f", str(k)])
        repo = _montar(t, (t / "chave.pub").read_text(encoding="utf-8").strip())
        originais = {r: _ler(repo / r) for r in camadas(repo)}
        antes = _estado(repo)
        pac = t / "pac"

        diff = preparar(repo, pac)
        _afirma(diff is not None and diff.is_file(), "preparar gravou o .diff")
        _afirma(_estado(repo) == antes, "preparar nao escreveu em camada, SELOS, HEAD nem tags")
        chunk = [r for r in camadas(pac / "novo") if r not in originais]
        _afirma(len(chunk) >= 2, f"congelamento em mais de uma passada/bloco: {len(chunk)} blocos novos")
        _afirma("corpo 5\n" not in _ler(pac / "novo" / MORNO), "entrada 5 (gemea no frio) saiu do morno")
        _afirma(all("corpo 5\n" not in _ler(pac / "novo" / c) for c in chunk), "entrada 5 nao foi para bloco novo")
        texto = _ler(diff)
        _afirma(all(f"# {sha(pac / 'novo' / c)}  {c}" in texto for c in chunk), "diff traz hash de cada bloco novo")
        _afirma(texto.count("# base ") == len(pecas(originais[QUENTE])) + len(pecas(originais[MORNO])),
                "diff traz uma ancora '# base' por entrada de quente e morno")
        _afirma("+++ b/SELOS.txt" in texto, "diff traz SELOS.txt")

        aprov = repo / "propostas" / f"APROVADO-{diff.stem}"
        _recusa(lambda: aplicar(repo, pac, diff), "sem assinatura")
        _recusa(lambda: aplicar(repo, pac, repo / "propostas" / "outro.diff"), "se chamar")
        _assinar(intrusa, diff, aprov)
        _recusa(lambda: aplicar(repo, pac, diff), "assinatura invalida")
        _assinar(chave, diff, aprov)
        gravar(aprov, _ler(aprov).replace(sha(diff), "0" * 64).encode("utf-8"))
        _recusa(lambda: aplicar(repo, pac, diff), "diff-sha256")
        _assinar(chave, diff, aprov)
        _afirma(_estado(repo) == antes, "recusas nao mexeram nas camadas nem no SELOS")

        pre_aplicar = _estado(repo)
        os.environ["CASCATA_FORCAR_FALHA"] = "1"
        try:
            _recusa(lambda: aplicar(repo, pac, diff), "restaurado")
        finally:
            os.environ.pop("CASCATA_FORCAR_FALHA", None)
        _afirma(_estado(repo) == pre_aplicar, "falha no commit: camadas, SELOS, HEAD e tags identicos")
        _afirma(diff.is_file() and aprov.is_file(), "falha no commit: diff e APROVADO voltaram a propostas/")
        _afirma(not any((repo / "propostas/aplicadas").glob("*")), "falha no commit: aplicadas/ vazio")
        _run(["git", "-C", str(repo), "diff", "--cached", "--quiet"])
        _afirma(not any((repo / c).exists() for c in chunk)
                and len(list(pac.glob("restaurado-*/MEMORIAS-FRIO-*.md"))) == len(chunk),
                "falha no commit: blocos novos saíram do raiz para o pacote")

        head_antes = _estado(repo)["HEAD"]
        aplicar(repo, pac, diff)
        _afirma(_run(["git", "-C", str(repo), "rev-parse", "HEAD"]).strip() != head_antes, "commit feito")
        _afirma(_run(["git", "-C", str(repo), "log", "-1", "--format=%s"]).startswith("selo: cascata"),
                "mensagem do commit")
        tags = _run(["git", "-C", str(repo), "tag"]).split()
        _afirma(all(f"{Path(c).stem}-final" in tags for c in chunk), "tag -final de cada bloco novo")
        _afirma((repo / "propostas/aplicadas" / diff.name).is_file() and not diff.exists(),
                "diff movido para aplicadas/")
        _run(["bash", "scripts/selar.sh", "--check"], cwd=str(repo))
        _afirma(True, "selar.sh --check depois do commit")
        finais = {r: _ler(repo / r) for r in camadas(repo)}
        dif = diferencas(conteudo(list(originais.values())), conteudo(list(finais.values())))
        _afirma(not dif, f"nenhuma entrada perdida, inventada ou duplicada: {dif}")
        _afirma("corpo 5\n" in finais[f"memoria/frio/{Path(repo / 'memoria/frio/MEMORIAS-FRIO-2000-01-01.md').name}"],
                "gemea de (5) continua no frio")
        _afirma(not aprov.exists() and (repo / "propostas/aplicadas" / aprov.name).is_file(),
                "APROVADO arquivado em aplicadas/")

        _afirma(preparar(repo, t / "pac2") is None and not (t / "pac2").exists(),
                "segunda preparacao: nada a migrar, nada gravado")
    print("selftest: OK")
    return 0


def main(argv=None) -> int:
    comum = argparse.ArgumentParser(add_help=False)
    comum.add_argument("--raiz", type=Path, default=RAIZ_PADRAO)
    ap = argparse.ArgumentParser(description="Cascata da memoria: preparar e aplicar (assinado).")
    ap.add_argument("--selftest", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("preparar", parents=[comum])
    p.add_argument("--pacote", required=True, type=Path)
    a = sub.add_parser("aplicar", parents=[comum])
    a.add_argument("--pacote", required=True, type=Path)
    a.add_argument("--diff", required=True)
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    try:
        if args.cmd == "preparar":
            preparar(args.raiz, args.pacote)
        elif args.cmd == "aplicar":
            aplicar(args.raiz, args.pacote, args.diff)
        else:
            ap.error("informe preparar, aplicar ou --selftest")
    except Falha as exc:
        print(f"FALHA cascata_memoria: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
