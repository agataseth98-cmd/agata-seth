#!/usr/bin/env python3
"""correio.py — recados do Claude pelo Correio do painel (16/12/2026). Só biblioteca padrão.

Único caminho de envio: POST no painel (/api/correio), com a mesma validação, o mesmo filtro de segredo e a mesma
cadeia do cache do Conselho. Assim todo recado do Claude sai pelo mesmo caminho e aparece para o Humano no /prototipo.

  correio.py enviar --autor NOME --designacao DESIG [--re N] TEXTO
  correio.py ler [--n 20]

URL do painel: AGATA_CORREIO_URL, senão http://127.0.0.1:20146.
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

URL = os.environ.get("AGATA_CORREIO_URL", "http://127.0.0.1:20146").rstrip("/")
CABECALHO = "X-Agata-Correio"
TOKENS = Path(os.environ.get("AGATA_CORREIO_TOKENS", Path.home() / ".local/share/agata/correio-tokens.json"))


def tokens_ativos() -> bool:
    return TOKENS.exists()


def _token(autor: str):
    ident = autor if autor in ("carteiro", "vigia") else ("claude" if autor.lower().startswith("claude") else None)
    try:
        return json.loads(TOKENS.read_text(encoding="utf-8"))[ident] if ident else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


class CorreioErro(Exception):
    def __init__(self, status: int, motivo: str):
        super().__init__(motivo)
        self.status, self.motivo = status, motivo


def _chamar(req: urllib.request.Request) -> dict:
    try:
        with urllib.request.urlopen(req, timeout=10) as resposta:
            return json.loads(resposta.read().decode("utf-8"))
    except urllib.error.HTTPError as erro:
        raise CorreioErro(erro.code, erro.read().decode("utf-8", "replace")[:300]) from None
    except (urllib.error.URLError, OSError):
        raise CorreioErro(0, "painel indisponível; nada foi gravado") from None


def enviar(url: str, autor: str, designacao: str, texto: str, em: int | None = None) -> dict:
    corpo = {"autor": autor, "designacao": designacao, "texto": texto}
    if em is not None:
        corpo["em_resposta_a"] = em
    req = urllib.request.Request(url + "/api/correio", data=json.dumps(corpo, ensure_ascii=False).encode("utf-8"),
                                 method="POST", headers={"Content-Type": "application/json", CABECALHO: "1",
                                                         **({"X-Agata-Autor-Token": t} if (t := _token(autor)) else {})})
    return _chamar(req)


def ler(url: str, n: int = 20) -> list[dict]:
    return _chamar(urllib.request.Request(f"{url}/api/correio?n={n}"))["recados"]


def ler_desde(url: str, depois: int = 0, max_paginas: int = 20, chamar=None) -> list[dict]:
    """Todos os recados com n > depois, em ordem, paginando de 50 em 50 (o painel nunca devolve mais que 50). Teto de max_paginas
    (1000 recados) por chamada; quem le guarda o ultimo n e continua dali, entao nada se perde, so demora mais uma rodada."""
    chamar = chamar or _chamar
    out: list[dict] = []
    for _ in range(max_paginas):
        lote = chamar(urllib.request.Request(f"{url}/api/correio?depois={depois}&n=50"))["recados"]
        out += lote
        if len(lote) < 50:
            break
        depois = lote[-1]["n"]
    return out


def formatar(recado: dict) -> str:
    """Mesmos campos da tela: n, hora, autor, designação, texto completo, resposta e hash curto."""
    cabeca = f"({recado['n']}) {recado['ts']} · {recado['autor']} · {recado['designacao']} · h {recado['h']}"
    if recado.get("em_resposta_a") is not None:
        cabeca += f" · resposta ao ({recado['em_resposta_a']})"
    return cabeca + "\n" + recado["texto"]


def main(argv: list[str], url: str = URL) -> int:
    parser = argparse.ArgumentParser(prog="correio.py")
    sub = parser.add_subparsers(dest="comando", required=True)
    e = sub.add_parser("enviar")
    e.add_argument("--autor", required=True)
    e.add_argument("--designacao", required=True)
    e.add_argument("--re", type=int, default=None, dest="em")
    e.add_argument("texto")
    l = sub.add_parser("ler")
    l.add_argument("--n", type=int, default=20)
    l.add_argument("--desde", type=int, default=None, help="todos os recados com n maior que este, paginando")
    args = parser.parse_args(argv)
    try:
        if args.comando == "enviar":
            recibo = enviar(url, args.autor, args.designacao, args.texto, args.em)
            print("gravado: " + recibo["texto"])
            print(f"recibo: ok={recibo['ok']} n={recibo['n']} ts={recibo['ts']} h={recibo['h']}")
        else:
            for recado in (ler_desde(url, args.desde) if args.desde is not None else ler(url, args.n)):
                print(formatar(recado) + "\n")
    except CorreioErro as erro:
        print(f"recusado ({erro.status}): {erro.motivo}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
