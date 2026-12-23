#!/usr/bin/env python3
"""conflito_tarefas.py — quais tarefas podem rodar em paralelo (16/12/2026). So biblioteca padrao, sem modelo.

  conflito_tarefas.py pacote1.json pacote2.json ...

Dois pacotes colidem se um ESCREVE em arquivo que o outro escreve ou le. Ler com ler nao colide. Saida: as 'ondas'
(cada onda roda em paralelo; uma onda so começa quando a anterior termina e o resultado foi aplicado). Exit 0 se
todas cabem numa onda, 1 se ha colisao (e imprime quem colide e em que arquivo).
"""
import json
import sys
from pathlib import Path


def conjuntos(p: dict) -> tuple[set, set]:
    return {a["caminho"] for a in p["escrita"]}, {a["caminho"] for a in p["leitura"]}


def colisao(a: dict, b: dict) -> list[str]:
    ea, la = conjuntos(a)
    eb, lb = conjuntos(b)
    return sorted((ea & eb) | (ea & lb) | (eb & la))


def ondas(pacotes: list[dict]) -> list[list[dict]]:
    """Gulosa e estavel: cada pacote vai para a primeira onda sem colisao com os ja la."""
    saida: list[list[dict]] = []
    for p in pacotes:
        for onda in saida:
            if not any(colisao(p, q) for q in onda):
                onda.append(p)
                break
        else:
            saida.append([p])
    return saida


def main(argv: list[str]) -> int:
    if not argv:
        print("uso: conflito_tarefas.py pacote.json ...", file=sys.stderr)
        return 2
    pacotes = [json.loads(Path(f).read_text(encoding="utf-8")) for f in argv]
    ids = [p["id"] for p in pacotes]
    if len(set(ids)) != len(ids):
        print("recusado: ids de pacote repetidos", file=sys.stderr)
        return 2
    colidem = [(a["id"], b["id"], colisao(a, b)) for i, a in enumerate(pacotes) for b in pacotes[i + 1:] if colisao(a, b)]
    for a, b, arqs in colidem:
        print(f"COLIDEM {a} x {b}: {', '.join(arqs)}")
    for n, onda in enumerate(ondas(pacotes), 1):
        print(f"onda {n} (paralelo): {', '.join(p['id'] for p in onda)}")
    return 1 if colidem else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
