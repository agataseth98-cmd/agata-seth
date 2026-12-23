#!/usr/bin/env python3
"""Filas da Seth por capacidade (15/12/2026): LOCAL PRIMEIRO, nuvem em cascata por capacidade medida.

Ordem de cada fila-base (rapido, livre, pesado, codigo) = modelos locais, depois a nuvem por nota da comunidade
(config/capivara/comunidade.json) e do uso real (Capivara), SÓ com modelo que respondeu de verdade na conta (teste de 15/12).
Fora das filas: gemini-2.5-flash (descontinuado, a API já o roteia para o 3.5-flash-lite), gemini-3.1-flash-lite (substituído
pelo 3.5-flash-lite) e os 3 modelos NVIDIA que não responderam em 150 s (minimax-m3.1-flash, glm-5.3-flash, qwen4-35b-a3b).
As filas -longo não mudam. Padrão = só mostra o plano. --aplicar grava um backup e faz PUT /api/combos/<id>.
Reverter: PUT do backup (~/.cache/agata/registros/combos-antes-<data>.json) ou `--reverter ARQUIVO`.
Uso: atualizar_filas_capacidade.py [--aplicar | --reverter ARQUIVO] | --selftest
"""
import json
import sys
import time
import urllib.request
from pathlib import Path

OMNI = "http://127.0.0.1:20128"
L30, L9 = "ollama-local/qwen3-30b-a3b-64k:latest", "ollama-local/qwen3.5-9b-64k:latest"
SUPER, ULTRA, BOLT = ("nvidia/nvidia/nemotron-3.5-super-vl-120b-a12b", "nvidia/nvidia/nemotron-3-ultra-550b-a55b",
                      "nvidia/nvidia/nemotron-3.5-bolt-e4b")
KIMI, STEP, INKS, INKM, LAG = ("nvidia/moonshotai/kimi-k3.1-pro", "nvidia/stepfun-ai/step-5-preview",
                               "nvidia/thinkingmachines/inkling-2-small", "nvidia/thinkingmachines/inkling-2-mini",
                               "nvidia/poolside/laguna-xs-2.1")
G35, G3F, GLM, NMC = ("gemini/gemini-3.5-flash-lite", "gemini/gemini-3-flash-preview", "zai/glm-4.7-flash",
                      "openrouter/cohere/north-mini-code:free")
PLANO = {
    "seth-rapido": [L30, L9, G35, SUPER, INKM, LAG, BOLT, GLM],
    "seth-livre": [L30, L9, STEP, INKM, G35, SUPER, INKS, GLM],
    "seth-pesado": [L30, STEP, KIMI, INKS, INKM, SUPER, ULTRA, G35, L9],
    "seth-codigo": [L30, LAG, STEP, INKS, INKM, NMC, BOLT, G3F, SUPER, GLM, L9],
}
FORA = {"gemini/gemini-2.5-flash", "gemini/gemini-3.1-flash-lite", "nvidia/minimaxai/minimax-m3.1-flash",
        "nvidia/z-ai/glm-5.3-flash", "nvidia/qwen/qwen4-35b-a3b"}


def _abrir():
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _combos() -> list[dict]:
    with _abrir().open(OMNI + "/api/combos", timeout=15) as r:
        d = json.load(r)
    return d.get("combos") if isinstance(d, dict) else d


def corpo_novo(atual: dict, modelos: list[str]) -> dict:
    """Combo com a lista nova, no formato do OmniRoute (id estável por posição e modelo; o resto do combo fica igual)."""
    itens = [{"id": f"{atual['name']}-model-{i}-" + "".join(c if c.isalnum() else "-" for c in m), "kind": "model",
              "model": m, "providerId": m.split("/")[0].replace("ollama-local", "ollama-local"), "weight": 0}
             for i, m in enumerate(modelos, 1)]
    return dict(atual, models=itens)


def _put(combo_id, corpo):
    req = urllib.request.Request(f"{OMNI}/api/combos/{combo_id}", json.dumps(corpo).encode(), method="PUT",
                                 headers={"Content-Type": "application/json"})
    with _abrir().open(req, timeout=20) as r:
        return r.status


def main(argv):
    if "--selftest" in argv:
        ok = [all(PLANO[f][0] == L30 for f in PLANO),                       # local primeiro em toda fila
              not any(m in FORA for f in PLANO.values() for m in f),        # nenhum modelo fora da lista
              all(len(set(f)) == len(f) for f in PLANO.values()),           # sem repetição
              corpo_novo({"name": "seth-x", "strategy": "priority"}, [L30, G35])["models"][1]["providerId"] == "gemini"]
        for i, o in enumerate(ok, 1): print("PASS" if o else "FALHA", i)
        return 0 if all(ok) else 1
    atuais = {c["name"]: c for c in _combos()}
    if "--reverter" in argv:
        antes = {c["name"]: c for c in json.load(open(argv[argv.index("--reverter") + 1]))["combos"]}
        for nome in PLANO:
            print(nome, "PUT", _put(atuais[nome]["id"], dict(atuais[nome], models=antes[nome]["models"])))
        return 0
    for nome, novos in PLANO.items():
        velhos = [m["model"] for m in atuais[nome]["models"]]
        print(f"{nome}\n  antes: {velhos}\n  depois: {novos}")
    if "--aplicar" not in argv:
        print("(plano; use --aplicar)")
        return 0
    bk = Path.home() / ".cache/agata/registros" / f"combos-antes-{time.strftime('%Y%m%d-%H%M%S')}.json"
    bk.parent.mkdir(parents=True, exist_ok=True)
    bk.write_text(json.dumps({"combos": list(atuais.values())}, ensure_ascii=False))
    print("backup:", bk)
    for nome, novos in PLANO.items():
        print(nome, "PUT", _put(atuais[nome]["id"], corpo_novo(atuais[nome], novos)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
