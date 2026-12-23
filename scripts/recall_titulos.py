#!/usr/bin/env python3
"""Opcao D do recall (decisao relatada pela Seth em 2227; a confirmacao do Humano NO CHAT ainda e exigida antes de qualquer envio): um modelo de API escreve a PERGUNTA a partir
so do TITULO de uma entrada do canon; a entrada de origem e a resposta conhecida; mede-se o recall das duas buscas como em recall_busca.py. Egresso: SO titulos (ate 40,
sem nome pessoal), nunca o corpo; por scripts/convocar.py --publico (Correio, literal, visivel ao Humano). Este script so MONTA os lotes e MEDE; nao envia nada.
CRITERIO declarado antes: (1) so conta pergunta que NAO repete >=50% das palavras do titulo (anti-vazamento); (2) compara uniao@5 com a linha de base n=20 (80%); (3) vies declarado:
o titulo faz parte do texto indexado, entao o recall tende a ser otimista. Uso: recall_titulos.py montar | medir RESPOSTAS.json | --selftest"""
import json
import random
import re
import sys
from pathlib import Path

import recall_api as ra
import recall_busca as rb

PASTA = rb.PASTA
POR_LOTE = 20


def titulos(n: int = 40) -> list[dict]:
    ns = ra.nomes(); out = []
    for a in sorted(rb.VAULT.glob("*.md")):
        num, t, _ = rb.corpo(a); t = re.sub(r"[*`\\]", "", t).strip()
        if 60 <= len(t) <= 220 and ra.limpo(t, ns): out.append({"n": num, "t": t})
    random.Random(23).shuffle(out); return sorted(out[:n], key=lambda x: x["n"])


def texto_lote(itens: list[dict]) -> str:
    return ("Para cada TITULO de um diario tecnico, escreva UMA pergunta curta em portugues comum cuja resposta seria o assunto dele. Nao copie palavras raras nem nomes de arquivo do titulo; "
            'parafraseie. Responda SO JSON {"numero":"pergunta"}.\n' + "\n".join(f"{i['n']}: {i['t']}" for i in itens))


def montar() -> dict:
    it = titulos(); PASTA.mkdir(parents=True, exist_ok=True)
    (PASTA / "titulos.json").write_text(json.dumps(it, ensure_ascii=False))
    lotes = [it[i:i + POR_LOTE] for i in range(0, len(it), POR_LOTE)]
    for k, l in enumerate(lotes, 1): (PASTA / f"lote-titulos-{k}.txt").write_text(texto_lote(l))
    return {"titulos": len(it), "lotes": len(lotes), "tamanho_lote_1": len(texto_lote(lotes[0]))}


def medir(resp: dict) -> dict:
    t = {str(i["n"]): i["t"] for i in json.loads((PASTA / "titulos.json").read_text())}
    ok = [(int(n), q) for n, q in resp.items() if n in t and rb.sobreposicao(q, t[n]) < 0.5]
    r = {"validas": len(ok), "descartadas_por_vazamento": len(resp) - len(ok), "semantica@5": 0, "lexica@5": 0, "uniao@5": 0}
    for n, q in ok:
        a, b = n in rb.semantica(q), n in rb.lexica(q); r["semantica@5"] += a; r["lexica@5"] += b; r["uniao@5"] += a or b
    return r


def selftest() -> int:
    assert len(titulos()) <= 40 and all(60 <= len(i["t"]) <= 220 for i in titulos()) and titulos() == titulos()
    assert "1: titulo" in texto_lote([{"n": 1, "t": "titulo"}])
    print("selftest ok"); return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--selftest"]: sys.exit(selftest())
    if a[:1] == ["montar"]: print(json.dumps(montar())); sys.exit(0)
    if a[:1] == ["medir"] and len(a) > 1: print(json.dumps(medir(json.loads(Path(a[1]).read_text())))); sys.exit(0)
    print(__doc__); sys.exit(2)
