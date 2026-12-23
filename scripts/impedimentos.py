#!/usr/bin/env python3
"""Impedimentos por funcao (decisao do Humano, 16/12/2026): modelo que erra numa funcao sai dela ate provar correcao
em teste com gabarito. Registro (modelo, funcao, erro, evidencia, substituto) em ~/.local/share/agata/impedimentos.json (0600).
Liberar exige a prova: --gabarito com o resumo do teste (X/N) e todos passando; texto de recado nao libera.
Uso: impedimentos.py registrar --modelo M --funcao F --erro E --evidencia V [--substituto S]
     impedimentos.py liberar --modelo M --funcao F --gabarito "N/N" --prova REF
     impedimentos.py falha --modelo M --funcao F --erro E --evidencia V [--substituto S]   (3 evidencias distintas = impedido)
     impedimentos.py verificar --modelo M --funcao F   (saida 1 se impedido) | listar | --selftest"""
import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

ARQ = Path(os.environ.get("AGATA_IMPEDIMENTOS", Path.home() / ".local/share/agata/impedimentos.json"))
FUNCOES = ("verificacao-memoria", "tarefa-factual", "codigo", "revisao")  # lista fechada: funcao nova entra aqui, de proposito
LIMITE_FALHAS = 3  # recado 1698 (Seth, nao confirmado no chat): tres falhas com evidencia distinta tiram o modelo da funcao
_ID = re.compile(r"^[A-Za-z0-9._:/ -]{1,120}$")


def carregar() -> list[dict]:
    try:
        return json.loads(ARQ.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def _gravar(itens: list[dict]) -> None:
    ARQ.parent.mkdir(parents=True, exist_ok=True)
    tmp = ARQ.with_suffix(".tmp"); tmp.write_text(json.dumps(itens, ensure_ascii=False, indent=1), encoding="utf-8"); os.chmod(tmp, 0o600)
    tmp.replace(ARQ)


def registrar(modelo: str, funcao: str, erro: str, evidencia: str, substituto: str = "") -> dict:
    if funcao not in FUNCOES or not _ID.match(modelo):
        raise ValueError(f"funcao deve ser uma de {FUNCOES} e modelo um id valido")
    it = {"modelo": modelo, "funcao": funcao, "estado": "impedido", "erro": erro[:300], "evidencia": evidencia[:300],
          "substituto": substituto, "desde": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    _gravar([x for x in carregar() if not (x["modelo"] == modelo and x["funcao"] == funcao)] + [it])
    return it


def falha(modelo: str, funcao: str, erro: str, evidencia: str, substituto: str = "", ao_impedir=None) -> dict:
    """Conta uma falha; a mesma evidencia nao conta duas vezes. Na LIMITE_FALHAS-esima, registra o impedimento;
    sem substituto, chama ao_impedir(modelo, funcao) para o sistema abrir a eleicao de um."""
    if funcao not in FUNCOES or not _ID.match(modelo) or not evidencia.strip():
        raise ValueError("falha exige funcao da lista, modelo valido e evidencia")
    itens = carregar()
    it = next((x for x in itens if x["modelo"] == modelo and x["funcao"] == funcao and x["estado"] == "falha"), None)
    if it is None:
        it = {"modelo": modelo, "funcao": funcao, "estado": "falha", "evidencias": [], "erro": erro[:300]}; itens.append(it)
    if evidencia[:300] not in it["evidencias"]:
        it["evidencias"].append(evidencia[:300])
    if len(it["evidencias"]) < LIMITE_FALHAS:
        _gravar(itens); return it
    _gravar([x for x in itens if x is not it])
    im = registrar(modelo, funcao, erro, " | ".join(it["evidencias"]), substituto)
    if not substituto and ao_impedir:
        ao_impedir(modelo, funcao)
    return im


def impedido(*nomes: str, funcao: str) -> bool:
    """True se algum dos nomes do modelo (id, modelo) esta impedido nessa funcao."""
    return any(x["estado"] == "impedido" and x["funcao"] == funcao and x["modelo"] in nomes for x in carregar())


def liberar(modelo: str, funcao: str, gabarito: str, prova: str) -> dict:
    m = re.fullmatch(r"(\d+)/(\d+)", gabarito.strip())
    if not m or int(m[1]) != int(m[2]) or int(m[2]) < 5 or not prova.strip():
        raise ValueError("liberar exige gabarito 'N/N' (todos passando, N>=5) e a referencia da prova")
    itens, achou = carregar(), None
    for x in itens:
        if x["modelo"] == modelo and x["funcao"] == funcao and x["estado"] == "impedido":
            x.update(estado="liberado", gabarito=gabarito, prova=prova[:200], liberado_em=time.strftime("%Y-%m-%dT%H:%M:%S%z")); achou = x
    if not achou:
        raise ValueError("nao ha impedimento ativo para esse modelo e funcao")
    _gravar(itens); return achou


def selftest() -> int:
    import tempfile
    global ARQ
    ARQ = Path(tempfile.mkdtemp(dir=Path.home() / ".cache")) / "i.json"
    registrar("qwen3-30b", "tarefa-factual", "data sem fonte", "recado 1579", "nenhum medido")
    assert impedido("x", "qwen3-30b", funcao="tarefa-factual") and not impedido("qwen3-30b", funcao="codigo")
    for ruim in ("3/5", "5/6", "4/4", ""):
        try: liberar("qwen3-30b", "tarefa-factual", ruim, "bench-1"); raise SystemExit("deveria recusar " + ruim)
        except ValueError: pass
    try: liberar("qwen3-30b", "tarefa-factual", "5/5", ""); raise SystemExit("sem prova deveria recusar")
    except ValueError: pass
    liberar("qwen3-30b", "tarefa-factual", "5/5", "bench-1")
    assert not impedido("qwen3-30b", funcao="tarefa-factual")
    chamadas = []
    for ev in ("a", "a", "b"):  # a repetida nao conta: 2 distintas, ainda livre
        falha("m9", "codigo", "erro", ev, ao_impedir=lambda *x: chamadas.append(x))
    assert not impedido("m9", funcao="codigo") and not chamadas
    falha("m9", "codigo", "erro", "c", ao_impedir=lambda *x: chamadas.append(x))
    assert impedido("m9", funcao="codigo") and chamadas == [("m9", "codigo")]
    try: falha("m9", "codigo", "e", " "); raise SystemExit("sem evidencia deveria recusar")
    except ValueError: pass
    try: registrar("m", "funcao-inventada", "e", "v"); raise SystemExit("funcao fora da lista")
    except ValueError: pass
    print("selftest ok"); return 0


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    p = argparse.ArgumentParser(); sub = p.add_subparsers(dest="c", required=True)
    for nome, campos in (("registrar", ("modelo", "funcao", "erro", "evidencia", "substituto")), ("liberar", ("modelo", "funcao", "gabarito", "prova")),
                         ("verificar", ("modelo", "funcao")), ("falha", ("modelo", "funcao", "erro", "evidencia", "substituto")), ("listar", ())):
        s = sub.add_parser(nome)
        for c in campos:
            s.add_argument("--" + c, required=c not in ("substituto",), default="")
    a = p.parse_args(argv)
    try:
        if a.c == "registrar": print(json.dumps(registrar(a.modelo, a.funcao, a.erro, a.evidencia, a.substituto), ensure_ascii=False))
        elif a.c == "liberar": print(json.dumps(liberar(a.modelo, a.funcao, a.gabarito, a.prova), ensure_ascii=False))
        elif a.c == "falha":
            import fila_correcao
            print(json.dumps(falha(a.modelo, a.funcao, a.erro, a.evidencia, a.substituto, lambda m, f: fila_correcao.registrar(
                f"eleger-substituto:{f}", f"{m} impedido em {f} sem substituto eleito: eleger outro", "impedimentos.falha")), ensure_ascii=False))
        elif a.c == "verificar":
            im = impedido(a.modelo, funcao=a.funcao); print("impedido" if im else "livre"); return 1 if im else 0
        else:
            for x in carregar(): print(x["estado"], x["modelo"], x["funcao"], "|", x["erro"][:60], "| substituto:", x.get("substituto") or "nenhum")
    except ValueError as e:
        print("recusado:", e, file=sys.stderr); return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
