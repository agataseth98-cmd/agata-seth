#!/usr/bin/env python3
"""Quanto do trafego da Seth se repete (fila c22c690320, passo 6 da auditoria; so leitura de registro_pedidos, nenhum texto sai, so contagens).
CRITERIO declarado ANTES de medir (17/12/2026): cache de respostas so vale o custo se >= 15% das perguntas NAO triviais (>= 40 chars, nao continuacao) repetem
uma pergunta ANTERIOR (similaridade de palavras >= 0.8) E essas respostas dependem pouco do estado (nao medivel aqui: limite declarado). Abaixo disso, nao fazer.
Uso: repeticao_pedidos.py | --selftest"""
import glob
import json
import os
import re
import sys


def pal(t: str) -> set:
    return set(re.findall(r"[a-záéíóúâêôãõç0-9]{3,}", t.lower()))


def jac(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a | b else 0.0


def medir(perguntas: list[str], lim: float = 0.8) -> dict:
    vistas: list[set] = []; rep = 0
    for p in perguntas:
        s = pal(p)
        if any(jac(s, v) >= lim for v in vistas): rep += 1
        vistas.append(s)
    return {"n": len(perguntas), "repetem": rep, "taxa": round(rep / len(perguntas), 3) if perguntas else None}


def carregar() -> tuple[list[str], list[str]]:
    todas, nt = [], []
    for f in sorted(glob.glob(os.path.expanduser("~/.local/share/agata/pedidos/*.jsonl"))):
        for l in open(f):
            try: d = json.loads(l)
            except ValueError: continue
            p = d.get("pergunta", "")
            if d.get("continuacao"): continue
            todas.append(p)
            if len(p) >= 40: nt.append(p)
    return todas, nt


def selftest() -> int:
    assert medir(["abra a fila agora por favor", "abra a fila agora por favor", "outra coisa totalmente diferente aqui"]) == {"n": 3, "repetem": 1, "taxa": 0.333}
    assert medir([])["taxa"] is None and jac(set(), set()) == 0.0
    print("selftest ok"); return 0


if __name__ == "__main__":
    if "--selftest" in sys.argv: sys.exit(selftest())
    todas, nt = carregar()
    print(json.dumps({"todas": medir(todas), "nao_triviais": medir(nt), "nao_triviais_lim0.6": medir(nt, 0.6)}))
