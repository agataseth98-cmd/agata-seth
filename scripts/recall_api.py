#!/usr/bin/env python3
"""RESULTADO 17/12 (NADA FOI ENVIADO A API): ao montar o pacote e ler as 30 perguntas localmente, quase todas sao conversa e voz (continuacao de papo, trechos pessoais,
comandos como "fale um dois tres"), nao consulta a memoria; so ~3 (propostas aguardando assinatura, entrada mais recente, melhores SLMs) sao autocontidas. Rotular isso seria
sem sentido e mandaria fala privada a terceiro, o que o Humano nao pediu. Pacote apagado. Para medir recall real faltam perguntas de consulta: ver fila.
Rotulagem do recall por UM modelo de API do Conselho (decisao do Humano no chat, 17/12/2026: so este teste, 30-40 perguntas reais; nao vira regra geral).
Pacote: 30 perguntas REAIS da Seth (registro_pedidos, ja redigidas; sem os lacos de teste; sem nome pessoal) + 10 de resposta CONHECIDA misturadas (conferencia).
Cada item leva a pergunta e <=6 candidatas (uniao do top-3 de sentido e de grep ponderado) so com numero e titulo. Envio por scripts/convocar.py --publico (Correio, literal).
CRITERIO declarado antes: o modelo e aceito como rotulador se escolhe a entrada certa em >=85% dos itens de resposta conhecida cuja certa esta nas candidatas;
so entao se mede o recall nas reais (uniao@5 contra 80% do n=20). Uso: recall_api.py montar | lote N | medir | --selftest"""
import json
import os
import random
import re
import subprocess
import sys
from pathlib import Path

import recall_busca as rb

PASTA = rb.PASTA
MODELO = "nvidia_nemotron-3.5-super-vl-120b-a12b"
POR_LOTE = 4
TESTE = ("quantos arquivos .js", "qual é o número da entrada mais re", "use a ferramenta glob")


def nomes() -> list[str]:
    f = Path.home() / ".local/share/agata/nomes-pessoais.txt"
    return [n.strip().lower() for n in f.read_text().splitlines() if n.strip()] if f.exists() else []


def limpo(t: str, ns: list[str]) -> bool:
    return not any(n in t.lower() for n in ns)


def reais(n: int = 30) -> list[str]:
    import glob
    ns = nomes(); qs = []
    for f in sorted(glob.glob(os.path.expanduser("~/.local/share/agata/pedidos/*.jsonl"))):
        for l in open(f):
            try: d = json.loads(l)
            except ValueError: continue
            p = d.get("pergunta", "").strip().strip('"')
            if len(p) >= 40 and not d.get("continuacao") and not p.lower().startswith(TESTE) and limpo(p, ns): qs.append(p[:250])
    qs = list(dict.fromkeys(qs)); k = max(1, len(qs) // n); return qs[::k][:n]


def candidatas(q: str) -> list[dict]:
    sem, lex = rb.semantica(q, 3), rb.lexica(q, 3); ns = nomes(); out = []
    for num in dict.fromkeys(sem + lex):
        t = next((rb.corpo(a)[1] for a in rb.VAULT.glob(f"{num:04d}.md")), "") or ""
        t = re.sub(r"[*`]", "", t)[:110]
        if limpo(t, ns): out.append({"n": num, "t": t})
    return out


def montar() -> dict:
    conhecidas = json.loads((PASTA / "perguntas.json").read_text())[:10]
    itens = [{"tipo": "real", "q": q} for q in reais()] + [{"tipo": "conhecida", "q": c["pergunta"], "verdade": c["entrada"]} for c in conhecidas]
    random.Random(5).shuffle(itens)
    for i, it in enumerate(itens, 1): it["id"] = i; it["cands"] = candidatas(it["q"])
    (PASTA / "pacote-api.json").write_text(json.dumps(itens, ensure_ascii=False, indent=1))
    return {"itens": len(itens), "reais": sum(i["tipo"] == "real" for i in itens), "lotes": -(-len(itens) // POR_LOTE)}


def texto_lote(itens: list[dict]) -> str:
    blocos = "\n".join(f"ITEM {i['id']}: {i['q']}\n" + "\n".join(f"  [{c['n']}] {c['t']}" for c in i["cands"]) for i in itens)
    return ("Tarefa de rotulagem. Para cada ITEM, diga quais entradas candidatas de um diario tecnico RESPONDEM a pergunta (so se o titulo indica a resposta; se nenhuma, lista vazia). "
            'Responda SO JSON: {"1":[numeros],"2":[]}.\n' + blocos)


def selftest() -> int:
    assert limpo("ola mundo", ["fulano"]) and not limpo("Fulano disse", ["fulano"])
    t = texto_lote([{"id": 1, "q": "pergunta?", "cands": [{"n": 5, "t": "titulo"}]}]); assert "ITEM 1: pergunta?" in t and "[5] titulo" in t
    print("selftest ok"); return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--selftest"]: sys.exit(selftest())
    if a[:1] == ["montar"]: print(json.dumps(montar())); sys.exit(0)
    if a[:1] == ["lote"]:
        itens = json.loads((PASTA / "pacote-api.json").read_text()); n = int(a[1])
        print(texto_lote(itens[(n - 1) * POR_LOTE:n * POR_LOTE])); sys.exit(0)
    print(__doc__); sys.exit(2)
