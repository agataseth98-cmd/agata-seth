#!/usr/bin/env python3
"""Fila de correcao automatica (decisao do Humano, 16/12/2026: erro percebido entra em sequencia de correcao, nada some).
Detectores (vigia: servico que falhou; carteiro: chat do Conselho em erro) chamam registrar(); o mesmo erro aberto nao
duplica (conta ocorrencias). A FRAQUEZAS.md continua curada por quem corrige: esta fila e o que o sistema viu SOZINHO.
Arquivo de dados (0600), fora do repositorio. Uso: fila_correcao.py listar | registrar --origem O --erro E --evidencia V
     | fechar ID --evidencia V | --selftest"""
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

ARQ = Path(os.environ.get("AGATA_FILA_CORRECAO", Path.home() / ".local/share/agata/fila-correcao.json"))


def carregar() -> list[dict]:
    try:
        return json.loads(ARQ.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def _gravar(itens: list[dict]) -> None:
    ARQ.parent.mkdir(parents=True, exist_ok=True)
    tmp = ARQ.with_suffix(".tmp"); tmp.write_text(json.dumps(itens, ensure_ascii=False, indent=1), encoding="utf-8"); os.chmod(tmp, 0o600)
    tmp.replace(ARQ)


def _id(origem: str, erro: str) -> str:
    return hashlib.sha256((origem + "|" + re.sub(r"\d+", "#", erro)).encode()).hexdigest()[:10]  # numeros variam (acao, hora): mesmo erro


def registrar(origem: str, erro: str, evidencia: str, agora: float | None = None) -> bool:
    """True se abriu item novo; False se o mesmo erro ja estava aberto (so conta a ocorrencia)."""
    itens, i = carregar(), _id(origem, erro)
    for x in itens:
        if x["id"] == i and x["estado"] == "aberto":
            t = agora or time.time()
            if t - x["ultima"] >= 300:  # recontar a cada volta do detector (10 s) inflaria o numero e gravaria o disco sem parar
                x["ocorrencias"] += 1; x["ultima"] = t; _gravar(itens)
            return False
    itens.append({"id": i, "origem": origem[:80], "erro": erro[:300], "evidencia": evidencia[:300], "estado": "aberto", "ocorrencias": 1,
                  "aberto_em": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "ultima": agora or time.time()})
    _gravar(itens); return True


def fechar(id_: str, evidencia: str) -> bool:
    itens, achou = carregar(), False
    for x in itens:
        if x["id"] == id_ and x["estado"] == "aberto" and evidencia.strip():
            x.update(estado="fechado", fechamento=evidencia[:300], fechado_em=time.strftime("%Y-%m-%dT%H:%M:%S%z")); achou = True
    if achou:
        _gravar(itens)
    return achou


def selftest() -> int:
    global ARQ
    ARQ = Path(tempfile.mkdtemp(dir=Path.home() / ".cache")) / "f.json"
    assert registrar("servico:x.service", "falhou (exit 1)", "systemctl --failed") is True
    assert registrar("servico:x.service", "falhou (exit 1)", "systemctl --failed") is False and carregar()[0]["ocorrencias"] == 1  # volta de 10 s nao recontou
    assert registrar("servico:x.service", "falhou (exit 1)", "systemctl --failed", agora=time.time() + 400) is False and carregar()[0]["ocorrencias"] == 2
    assert registrar("conselho:zai", "error acao 12 timeout", "v") and registrar("conselho:zai", "error acao 99 timeout", "v") is False  # numero nao separa
    assert not fechar(carregar()[0]["id"], "") and fechar(carregar()[0]["id"], "corrigido, teste verde")
    assert registrar("servico:x.service", "falhou (exit 1)", "de novo") is True  # fechado e reaberto e novo item
    print("selftest ok"); return 0


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    if argv[:1] == ["listar"]:
        for x in carregar():
            print(x["estado"], x["id"], x["origem"], f"x{x['ocorrencias']}", "|", x["erro"][:70])
        return 0
    if argv[:1] == ["fechar"] and len(argv) == 4 and argv[2] == "--evidencia":
        print("fechado" if fechar(argv[1], argv[3]) else "nao encontrado ou sem evidencia"); return 0
    if argv[:1] == ["registrar"] and len(argv) == 7:
        d = dict(zip(argv[1::2], argv[2::2])); print("novo" if registrar(d["--origem"], d["--erro"], d["--evidencia"]) else "ja aberto"); return 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
