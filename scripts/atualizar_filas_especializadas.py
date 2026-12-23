#!/usr/bin/env python3
"""Atualiza capacidades.json com as novas filas especializadas."""

import json
from pathlib import Path

CAPACIDADES = Path(__file__).resolve().parents[1] / "config" / "capivara" / "capacidades.json"

with open(CAPACIDADES, encoding="utf-8") as f:
    data = json.load(f)

# Novas filas especializadas (modelos locais prioritários)
novas_filas = {
    "seth-rapido": [
        "ollama-local/glm-4.7-flash:latest",        # GLM-4.7-Flash local (autocomplete)
        "ollama-local/qwen3-30b-a3b-64k:latest",
        "ollama-local/qwen3.5-9b-64k:latest",
        "zai/glm-4.7-flash",
        "gemini/gemini-3.5-flash-lite",
        "gemini/gemini-3.1-flash-lite",
    ],
    "seth-livre": [
        "ollama-local/inkling-2-mini:latest",        # Inkling 2 Mini local (agentic default)
        "ollama-local/qwen3-30b-a3b-64k:latest",
        "ollama-local/qwen3.5-9b-64k:latest",
        "gemini/gemini-3.1-flash-lite",
        "gemini/gemini-3.5-flash-lite",
        "gemini/gemini-2.5-flash",
        "zai/glm-4.7-flash",
    ],
    "seth-debug": [
        "ollama-local/inkling-2-mini:latest",        # Inkling 2 Mini local (debug)
        "ollama-local/qwen3-30b-a3b-64k:latest",
        "ollama-local/qwen3.5-9b-64k:latest",
        "gemini/gemini-3.1-flash-lite",
        "gemini/gemini-3.5-flash-lite",
        "gemini/gemini-2.5-flash",
        "zai/glm-4.7-flash",
    ],
    "seth-instrucao": [
        "ollama-local/flint:latest",                  # Flint local (seguir instruções)
        "ollama-local/qwen3-30b-a3b-64k:latest",
        "ollama-local/qwen3.5-9b-64k:latest",
        "gemini/gemini-3.1-flash-lite",
        "gemini/gemini-3.5-flash-lite",
        "gemini/gemini-2.5-flash",
        "zai/glm-4.7-flash",
    ],
    "seth-pesado": [
        "ollama-local/flint:latest",                  # Flint local (raciocínio profundo)
        "ollama-local/qwen3-30b-a3b-64k:latest",
        "ollama-local/qwen3.5-9b-64k:latest",
        "gemini/gemini-2.5-flash",
        "gemini/gemini-3.5-flash-lite",
        "zai/glm-4.7-flash",
    ],
    "seth-codigo": [
        "ollama-local/qwen3-30b-a3b-64k:latest",      # Qwen3.6-35B (multimodal, 1M ctx) - usando 30B disponível
        "ollama-local/qwen3.5-9b-64k:latest",
        "ollama-local/flint:latest",
        "zai/glm-4.7-flash",
        "gemini/gemini-3-flash-preview",
        "openrouter/cohere/north-mini-code:free",
    ],
}

# Atualizar filas
data["filas"] = novas_filas

# Adicionar modelos locais ao catálogo se não existirem
modelos_locais = {
    "ollama-local/glm-4.7-flash:latest": {
        "catalogo": {"fonte": "ollama local", "lido_em": "2026-12-08", "provedor": "ollama-local", "janela": 32768, "saida_max": 8192, "entrada": ["text"], "saida": ["text"], "ferramentas": True, "raciocinio": True, "gratis": True, "combo": False},
        "declarado": {"janela": 32768, "saida_max": 8192, "ferramentas": True, "raciocinio": True},
        "medido": [],
        "observado": [],
        "janela": 32768,
        "saida_max": 8192,
        "fonte": "ollama local"
    },
    "ollama-local/flint:latest": {
        "catalogo": {"fonte": "ollama local", "lido_em": "2026-12-08", "provedor": "ollama-local", "janela": 128000, "saida_max": 65536, "entrada": ["text"], "saida": ["text"], "ferramentas": True, "raciocinio": True, "gratis": True, "combo": False},
        "declarado": {"janela": 128000, "saida_max": 65536, "ferramentas": True, "raciocinio": True},
        "medido": [],
        "observado": [],
        "janela": 128000,
        "saida_max": 65536,
        "fonte": "ollama local"
    },
    "ollama-local/inkling-2-mini:latest": {
        "catalogo": {"fonte": "ollama local", "lido_em": "2026-12-08", "provedor": "ollama-local", "janela": 128000, "saida_max": 65536, "entrada": ["text"], "saida": ["text"], "ferramentas": True, "raciocinio": True, "gratis": True, "combo": False},
        "declarado": {"janela": 128000, "saida_max": 65536, "ferramentas": True, "raciocinio": True},
        "medido": [],
        "observado": [],
        "janela": 128000,
        "saida_max": 65536,
        "fonte": "ollama local"
    },
}

# Mesclar modelos
for modelo, info in modelos_locais.items():
    if modelo not in data.get("modelos", {}):
        data["modelos"][modelo] = info

# Atualizar timestamp
from datetime import datetime
data["gerado_em"] = datetime.now().strftime("%Y-%m-%d %H:%M %z")

with open(CAPACIDADES, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

print("capacidades.json atualizado com filas especializadas")
print("Filas:", list(novas_filas.keys()))