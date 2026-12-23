#!/usr/bin/env python3
"""Atualiza capacidades.json com TODOS os modelos da pesquisa (8GB VRAM + 40GB RAM)."""

import json
from pathlib import Path

CAPACIDADES = Path(__file__).resolve().parents[1] / "config" / "capivara" / "capacidades.json"

with open(CAPACIDADES, encoding="utf-8") as f:
    data = json.load(f)

# ============================================================
# FILAS ESPECIALIZADAS COMPLETAS (todos os modelos da pesquisa)
# ============================================================
novas_filas = {
    # --- Autocomplete / snippets rápidos (HumanEval 94.2%) ---
    "seth-rapido": [
        "ollama-local/glm-4.7-flash:latest",        # GLM-4.7-Flash local
        "ollama-local/qwen3.5-9b:latest",           # Qwen3.5-9B (cabe 100% GPU)
        "ollama-local/gemma-4-e4b:latest",          # Gemma 4 E4B (3 GB)
        "zai/glm-4.7-flash",
        "gemini/gemini-3.5-flash-lite",
        "gemini/gemini-3.1-flash-lite",
    ],

    # --- Agentic coding geral / default (SWE-bench 79.2%, DeepSWE 48.2%) ---
    "seth-livre": [
        "ollama-local/inkling-2-mini:latest",       # Inkling 2 Mini
        "ollama-local/qwen3-8-27b:latest",          # Qwen3.8-27B
        "ollama-local/qwen3-6-27b:latest",          # Qwen3.6-27B
        "ollama-local/qwen3-30b-a3b:latest",
        "ollama-local/qwen3.5-9b:latest",
        "gemini/gemini-3.1-flash-lite",
        "gemini/gemini-3.5-flash-lite",
        "gemini/gemini-2.5-flash",
        "zai/glm-4.7-flash",
    ],

    # --- Debug / fixar bugs / codebase profundo (DeepSWE 48.2%, MCP 82.7%) ---
    "seth-debug": [
        "ollama-local/inkling-2-mini:latest",       # Inkling 2 Mini (campeão)
        "ollama-local/qwen3-8-27b:latest",          # Qwen3.8-27B
        "ollama-local/qwen3-6-27b:latest",
        "ollama-local/qwen3-30b-a3b:latest",
        "ollama-local/qwen3.5-9b:latest",
        "gemini/gemini-3.1-flash-lite",
        "gemini/gemini-3.5-flash-lite",
        "gemini/gemini-2.5-flash",
        "zai/glm-4.7-flash",
    ],

    # --- Seguir instruções complexas / IFEval 95.1% ---
    "seth-instrucao": [
        "ollama-local/flint:latest",                # Flint (SWE-bench Pro 89.7%)
        "ollama-local/inkling-2-mini:latest",
        "ollama-local/qwen3-8-27b:latest",
        "ollama-local/qwen3-6-27b:latest",
        "ollama-local/qwen3.5-9b:latest",
        "gemini/gemini-3.1-flash-lite",
        "gemini/gemini-3.5-flash-lite",
        "gemini/gemini-2.5-flash",
        "zai/glm-4.7-flash",
    ],

    # --- Raciocínio profundo / SWE-bench Pro / planejamento ---
    "seth-pesado": [
        "ollama-local/flint:latest",                # Flint
        "ollama-local/qwen3-6-35b-a3b:latest",      # Qwen3.6-35B-A3B
        "ollama-local/qwen3-8-27b:latest",
        "ollama-local/qwen3-6-27b:latest",
        "ollama-local/qwen3.5-9b:latest",
        "gemini/gemini-2.5-flash",
        "gemini/gemini-3.5-flash-lite",
        "zai/glm-4.7-flash",
    ],

    # --- Coding competitivo / algoritmos / terminal (LCB 90.3%, Terminal-Bench 73%) ---
    "seth-codigo": [
        "ollama-local/qwen3-8-27b:latest",          # Qwen3.8-27B (LCB 90.3%)
        "ollama-local/qwen3-6-35b-a3b:latest",      # Qwen3.6-35B-A3B (multimodal 1M)
        "ollama-local/qwen3-6-27b:latest",
        "ollama-local/qwen3.5-9b:latest",
        "ollama-local/flint:latest",
        "zai/glm-4.7-flash",
        "gemini/gemini-3-flash-preview",
        "openrouter/cohere/north-mini-code:free",
    ],

    # --- Matemática / provas (AIME 92.7%) ---
    "seth-matematica": [
        "ollama-local/qwen3-6-35b-a3b:latest",      # Qwen3.6-35B-A3B
        "ollama-local/gemma-4-31b:latest",          # Gemma 4 31B (AIME 89.2%)
        "ollama-local/gemma-4-26b-a4b:latest",      # Gemma 4 26B A4B (88.3%)
        "ollama-local/qwen3-8-27b:latest",
        "ollama-local/qwen3-6-27b:latest",
        "zai/glm-4.7-flash",
    ],

    # --- Ciência / raciocínio geral (GPQA 87.8%) ---
    "seth-ciencia": [
        "ollama-local/qwen3-6-27b:latest",          # Qwen3.6-27B (GPQA 87.8%)
        "ollama-local/inkling-2-mini:latest",       # Inkling (86.6%)
        "ollama-local/qwen3-6-35b-a3b:latest",
        "ollama-local/gemma-4-31b:latest",
        "zai/glm-4.7-flash",
    ],

    # --- Agent / tool use / MCP (τ²-Bench 79.5%) ---
    "seth-agent": [
        "ollama-local/glm-4.7-flash:latest",        # GLM-4.7-Flash
        "ollama-local/qwen3-5-9b:latest",           # Qwen3.5-9B
        "ollama-local/gemma-4-31b:latest",
        "ollama-local/inkling-2-mini:latest",
        "zai/glm-4.7-flash",
    ],

    # --- Terminal / CLI / shell (Terminal-Bench 73%) ---
    "seth-terminal": [
        "ollama-local/qwen3-8-27b:latest",          # Qwen3.8-27B
        "ollama-local/inkling-2-mini:latest",       # Inkling (71.6%)
        "ollama-local/flint:latest",
        "ollama-local/qwen3-6-27b:latest",
        "zai/glm-4.7-flash",
    ],

    # --- Web research / browsing (BrowseComp 79%) ---
    "seth-pesquisa": [
        "ollama-local/inkling-2-mini:latest",       # Inkling (BrowseComp 79%)
        "ollama-local/qwen3-8-27b:latest",
        "ollama-local/qwen3-6-35b-a3b:latest",
        "zai/glm-4.7-flash",
    ],

    # --- Multilíngue (SWE-bench Multi 73.7%) ---
    "seth-multilingue": [
        "ollama-local/inkling-2-mini:latest",       # Inkling
        "ollama-local/qwen3-6-35b-a3b:latest",      # Qwen3.6-35B (67.2%)
        "ollama-local/qwen3-8-27b:latest",
        "zai/glm-4.7-flash",
    ],

    # --- Escrita criativa / romance (EQ-Bench 1907) ---
    "seth-escrita": [
        "ollama-local/hemmingway-1:latest",         # Hemmingway-1 (EQ-Bench 1907)
        "ollama-local/muse-glimmer-30b:latest",     # Muse Glimmer (1804)
        "ollama-local/qwen3-8-27b:latest",          # Qwen3.8 (1671)
        "ollama-local/gemma-4-31b:latest",
        "ollama-local/mistral-small-3.2-24b:latest", # Mistral Small 3.2 (1256)
        "zai/glm-4.7-flash",
    ],

    # --- Roleplay / personagem (JanitorBench 89.1) ---
    "seth-roleplay": [
        "ollama-local/gemma-4-31b:latest",          # Gemma 4 31B (89.1)
        "ollama-local/qwen3-8-27b:latest",
        "ollama-local/muse-glimmer-30b:latest",
        "ollama-local/hemmingway-1:latest",
    ],

    # --- Velocidade máxima (LFM2.5 ~52 tok/s) ---
    "seth-velocidade": [
        "ollama-local/lfm2-5-24b-a2b:latest",       # LFM2.5-24B-A2B
        "ollama-local/gpt-oss-20b:latest",          # GPT-OSS-20B
        "ollama-local/qwen3-5-9b:latest",           # Qwen3.5-9B (~60+ tok/s)
        "ollama-local/gemma-4-e4b:latest",          # Gemma 4 E4B (3 GB)
    ],

    # --- Cabe 100% na GPU (8 GB VRAM) ---
    "seth-gpu-only": [
        "ollama-local/qwen3-5-9b:latest",           # 5.5 GB
        "ollama-local/gemma-4-e4b:latest",          # 3 GB
        "ollama-local/gemma-4-12b:latest",          # 7 GB
        "ollama-local/mellum-2-1:latest",           # ~8 GB
    ],
}

# ============================================================
# MODELOS LOCAIS (declaração completa para catálogo)
# ============================================================
modelos_locais = {
    # --- Modelos já no plano anterior ---
    "ollama-local/glm-4.7-flash:latest": {
        "catalogo": {"fonte": "ollama local", "lido_em": "2026-12-08", "provedor": "ollama-local", "janela": 200000, "saida_max": 65536, "entrada": ["text"], "saida": ["text"], "ferramentas": True, "raciocinio": True, "gratis": True, "combo": False},
        "declarado": {"janela": 200000, "saida_max": 65536, "ferramentas": True, "raciocinio": True},
        "medido": [], "observado": [], "janela": 200000, "saida_max": 65536, "fonte": "ollama local"
    },
    "ollama-local/flint:latest": {
        "catalogo": {"fonte": "ollama local", "lido_em": "2026-12-08", "provedor": "ollama-local", "janela": 131072, "saida_max": 65536, "entrada": ["text"], "saida": ["text"], "ferramentas": True, "raciocinio": True, "gratis": True, "combo": False},
        "declarado": {"janela": 131072, "saida_max": 65536, "ferramentas": True, "raciocinio": True},
        "medido": [], "observado": [], "janela": 131072, "saida_max": 65536, "fonte": "ollama local"
    },
    "ollama-local/inkling-2-mini:latest": {
        "catalogo": {"fonte": "ollama local", "lido_em": "2026-12-08", "provedor": "ollama-local", "janela": 1048576, "saida_max": 65536, "entrada": ["text"], "saida": ["text"], "ferramentas": True, "raciocinio": True, "gratis": True, "combo": False},
        "declarado": {"janela": 1048576, "saida_max": 65536, "ferramentas": True, "raciocinio": True},
        "medido": [], "observado": [], "janela": 1048576, "saida_max": 65536, "fonte": "ollama local"
    },

    # --- Novos modelos da pesquisa ---
    "ollama-local/qwen3-8-27b:latest": {
        "catalogo": {"fonte": "ollama local", "lido_em": "2026-12-08", "provedor": "ollama-local", "janela": 262144, "saida_max": 65536, "entrada": ["text"], "saida": ["text"], "ferramentas": True, "raciocinio": True, "gratis": True, "combo": False},
        "declarado": {"janela": 262144, "saida_max": 65536, "ferramentas": True, "raciocinio": True},
        "medido": [], "observado": [], "janela": 262144, "saida_max": 65536, "fonte": "ollama local"
    },
    "ollama-local/qwen3-6-27b:latest": {
        "catalogo": {"fonte": "ollama local", "lido_em": "2026-12-08", "provedor": "ollama-local", "janela": 131072, "saida_max": 65536, "entrada": ["text"], "saida": ["text"], "ferramentas": True, "raciocinio": True, "gratis": True, "combo": False},
        "declarado": {"janela": 131072, "saida_max": 65536, "ferramentas": True, "raciocinio": True},
        "medido": [], "observado": [], "janela": 131072, "saida_max": 65536, "fonte": "ollama local"
    },
    "ollama-local/qwen3-6-35b-a3b:latest": {
        "catalogo": {"fonte": "ollama local", "lido_em": "2026-12-08", "provedor": "ollama-local", "janela": 1048576, "saida_max": 65536, "entrada": ["text", "image"], "saida": ["text"], "ferramentas": True, "raciocinio": True, "gratis": True, "combo": False},
        "declarado": {"janela": 1048576, "saida_max": 65536, "ferramentas": True, "raciocinio": True},
        "medido": [], "observado": [], "janela": 1048576, "saida_max": 65536, "fonte": "ollama local"
    },
    "ollama-local/qwen3-5-9b:latest": {
        "catalogo": {"fonte": "ollama local", "lido_em": "2026-12-08", "provedor": "ollama-local", "janela": 262144, "saida_max": 65536, "entrada": ["text"], "saida": ["text"], "ferramentas": True, "raciocinio": True, "gratis": True, "combo": False},
        "declarado": {"janela": 262144, "saida_max": 65536, "ferramentas": True, "raciocinio": True},
        "medido": [], "observado": [], "janela": 262144, "saida_max": 65536, "fonte": "ollama local"
    },
    "ollama-local/gemma-4-31b:latest": {
        "catalogo": {"fonte": "ollama local", "lido_em": "2026-12-08", "provedor": "ollama-local", "janela": 262144, "saida_max": 65536, "entrada": ["text"], "saida": ["text"], "ferramentas": True, "raciocinio": True, "gratis": True, "combo": False},
        "declarado": {"janela": 262144, "saida_max": 65536, "ferramentas": True, "raciocinio": True},
        "medido": [], "observado": [], "janela": 262144, "saida_max": 65536, "fonte": "ollama local"
    },
    "ollama-local/gemma-4-26b-a4b:latest": {
        "catalogo": {"fonte": "ollama local", "lido_em": "2026-12-08", "provedor": "ollama-local", "janela": 262144, "saida_max": 65536, "entrada": ["text"], "saida": ["text"], "ferramentas": True, "raciocinio": True, "gratis": True, "combo": False},
        "declarado": {"janela": 262144, "saida_max": 65536, "ferramentas": True, "raciocinio": True},
        "medido": [], "observado": [], "janela": 262144, "saida_max": 65536, "fonte": "ollama local"
    },
    "ollama-local/gemma-4-12b:latest": {
        "catalogo": {"fonte": "ollama local", "lido_em": "2026-12-08", "provedor": "ollama-local", "janela": 262144, "saida_max": 65536, "entrada": ["text"], "saida": ["text"], "ferramentas": True, "raciocinio": True, "gratis": True, "combo": False},
        "declarado": {"janela": 262144, "saida_max": 65536, "ferramentas": True, "raciocinio": True},
        "medido": [], "observado": [], "janela": 262144, "saida_max": 65536, "fonte": "ollama local"
    },
    "ollama-local/gemma-4-e4b:latest": {
        "catalogo": {"fonte": "ollama local", "lido_em": "2026-12-08", "provedor": "ollama-local", "janela": 262144, "saida_max": 65536, "entrada": ["text"], "saida": ["text"], "ferramentas": True, "raciocinio": True, "gratis": True, "combo": False},
        "declarado": {"janela": 262144, "saida_max": 65536, "ferramentas": True, "raciocinio": True},
        "medido": [], "observado": [], "janela": 262144, "saida_max": 65536, "fonte": "ollama local"
    },
    "ollama-local/hemmingway-1:latest": {
        "catalogo": {"fonte": "ollama local", "lido_em": "2026-12-08", "provedor": "ollama-local", "janela": 32768, "saida_max": 65536, "entrada": ["text"], "saida": ["text"], "ferramentas": False, "raciocinio": True, "gratis": True, "combo": False},
        "declarado": {"janela": 32768, "saida_max": 65536, "ferramentas": False, "raciocinio": True},
        "medido": [], "observado": [], "janela": 32768, "saida_max": 65536, "fonte": "ollama local"
    },
    "ollama-local/muse-glimmer-30b:latest": {
        "catalogo": {"fonte": "ollama local", "lido_em": "2026-12-08", "provedor": "ollama-local", "janela": 131072, "saida_max": 65536, "entrada": ["text"], "saida": ["text"], "ferramentas": False, "raciocinio": True, "gratis": True, "combo": False},
        "declarado": {"janela": 131072, "saida_max": 65536, "ferramentas": False, "raciocinio": True},
        "medido": [], "observado": [], "janela": 131072, "saida_max": 65536, "fonte": "ollama local"
    },
    "ollama-local/mistral-small-3-2-24b:latest": {
        "catalogo": {"fonte": "ollama local", "lido_em": "2026-12-08", "provedor": "ollama-local", "janela": 131072, "saida_max": 65536, "entrada": ["text"], "saida": ["text"], "ferramentas": True, "raciocinio": True, "gratis": True, "combo": False},
        "declarado": {"janela": 131072, "saida_max": 65536, "ferramentas": True, "raciocinio": True},
        "medido": [], "observado": [], "janela": 131072, "saida_max": 65536, "fonte": "ollama local"
    },
    "ollama-local/lfm2-5-24b-a2b:latest": {
        "catalogo": {"fonte": "ollama local", "lido_em": "2026-12-08", "provedor": "ollama-local", "janela": 131072, "saida_max": 65536, "entrada": ["text"], "saida": ["text"], "ferramentas": True, "raciocinio": True, "gratis": True, "combo": False},
        "declarado": {"janela": 131072, "saida_max": 65536, "ferramentas": True, "raciocinio": True},
        "medido": [], "observado": [], "janela": 131072, "saida_max": 65536, "fonte": "ollama local"
    },
    "ollama-local/gpt-oss-20b:latest": {
        "catalogo": {"fonte": "ollama local", "lido_em": "2026-12-08", "provedor": "ollama-local", "janela": 131072, "saida_max": 65536, "entrada": ["text"], "saida": ["text"], "ferramentas": True, "raciocinio": True, "gratis": True, "combo": False},
        "declarado": {"janela": 131072, "saida_max": 65536, "ferramentas": True, "raciocinio": True},
        "medido": [], "observado": [], "janela": 131072, "saida_max": 65536, "fonte": "ollama local"
    },
    "ollama-local/mellum-2-1:latest": {
        "catalogo": {"fonte": "ollama local", "lido_em": "2026-12-08", "provedor": "ollama-local", "janela": 131072, "saida_max": 65536, "entrada": ["text"], "saida": ["text"], "ferramentas": True, "raciocinio": True, "gratis": True, "combo": False},
        "declarado": {"janela": 131072, "saida_max": 65536, "ferramentas": True, "raciocinio": True},
        "medido": [], "observado": [], "janela": 131072, "saida_max": 65536, "fonte": "ollama local"
    },
}

# ============================================================
# PROVEDORES GRATUITOS / PARALELO (OmniRoute)
# ============================================================
provedores_gratuitos = [
    "gemini/gemini-2.5-flash",
    "gemini/gemini-3.1-flash-lite",
    "gemini/gemini-3.5-flash-lite",
    "gemini/gemini-3-flash-preview",
    "openrouter/cohere/north-mini-code:free",
    "openrouter/mistralai/mistral-small-3.2:free",
    "openrouter/qwen/qwen3-8-27b:free",
]

# ============================================================
# PROVEDORES PAGOS / NUVEM (SOB DEMANDA)
# ============================================================
provedores_pagos = [
    "openrouter/anthropic/claude-opus-4",
    "openrouter/anthropic/claude-sonnet-4",
    "openrouter/openai/gpt-4o",
    "openrouter/openai/o1",
    "openrouter/google/gemini-2.5-pro",
    "openrouter/mistralai/mistral-large-2",
]

# ============================================================
# ATUALIZAR ARQUIVO
# ============================================================
data["filas"] = novas_filas

for modelo, info in modelos_locais.items():
    if modelo not in data.get("modelos", {}):
        data["modelos"][modelo] = info

# Adicionar provedores gratuitos/pagos ao catálogo se não existirem
for prov in provedores_gratuitos:
    if prov not in data.get("modelos", {}):
        data["modelos"][prov] = {
            "catalogo": {"fonte": "omniroute/gratuito", "lido_em": "2026-12-08", "provedor": "omniroute-gratuito", "gratis": True},
            "declarado": {}, "medido": [], "observado": [], "janela": None, "saida_max": None, "fonte": "omniroute-gratuito"
        }

for prov in provedores_pagos:
    if prov not in data.get("modelos", {}):
        data["modelos"][prov] = {
            "catalogo": {"fonte": "omniroute/pago", "lido_em": "2026-12-08", "provedor": "omniroute-pago", "gratis": False},
            "declarado": {}, "medido": [], "observado": [], "janela": None, "saida_max": None, "fonte": "omniroute-pago"
        }

from datetime import datetime
data["gerado_em"] = datetime.now().strftime("%Y-%m-%d %H:%M %z")

with open(CAPACIDADES, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

print("capacidades.json ATUALIZADO COM PLANO COMPLETO")
print(f"Filas: {len(novas_filas)}")
print(f"Modelos locais: {len(modelos_locais)}")
print(f"Provedores gratuitos: {len(provedores_gratuitos)}")
print(f"Provedores pagos: {len(provedores_pagos)}")
print("Filas:", list(novas_filas.keys()))