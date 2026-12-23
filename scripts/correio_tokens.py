#!/usr/bin/env python3
"""Gera os tokens de autor do Correio (C1): um por identidade (carteiro, vigia, claude) em ~/.local/share/agata/correio-tokens.json (0600),
FORA do repositorio. Nunca imprime os valores. Sem --girar nao sobrescreve. Uso: correio_tokens.py gerar [--girar] | estado | --selftest"""
import json
import os
import secrets
import sys
import tempfile
from pathlib import Path

ARQ = Path(os.environ.get("AGATA_CORREIO_TOKENS", Path.home() / ".local/share/agata/correio-tokens.json"))
IDENTIDADES = ("carteiro", "vigia", "claude")


def gerar(girar: bool = False) -> list[str]:
    if ARQ.exists() and not girar:
        return []
    ARQ.parent.mkdir(parents=True, exist_ok=True)
    tmp = ARQ.with_suffix(".tmp")
    tmp.write_text(json.dumps({i: secrets.token_hex(32) for i in IDENTIDADES}), encoding="utf-8")
    os.chmod(tmp, 0o600)
    tmp.replace(ARQ)
    return list(IDENTIDADES)


def main(argv: list[str]) -> int:
    global ARQ
    if "--selftest" in argv:
        ARQ = Path(tempfile.mkdtemp(dir=Path.home() / ".cache")) / "t.json"
        assert gerar() == list(IDENTIDADES) and gerar() == [] and gerar(True) == list(IDENTIDADES)
        assert oct(ARQ.stat().st_mode & 0o777) == "0o600" and len(json.loads(ARQ.read_text())["vigia"]) == 64
        print("selftest ok"); return 0
    if argv[:1] == ["gerar"]:
        print("gerados:", ", ".join(gerar("--girar" in argv)) or "nada (ja existem; use --girar)"); return 0
    print("tokens:", "ativos" if ARQ.exists() else "inexistentes"); return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
