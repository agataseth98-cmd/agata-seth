#!/usr/bin/env python3
"""Limpa capacidades.json: 1 modelo local primário por fila + 1 fallback nuvem."""

import json
from pathlib import Path

CAPACIDADES = Path(__file__).resolve().parents[1] / "config" / "capivara" / "capacidades.json"

with open(CAPACIDADES, encoding="utf-8") as f:
    data = json.load(f)

# 1 modelo local primário por fila + 1 fallback nuvem
filas_limpas = {
    "seth-rapido": [
        "ollama-local/glm-4.7-flash:latest",        # Primary
        "gemini/gemini-2.5-flash",                  # Fallback nuvem
    ],
    "seth-livre": [
        "ollama-local/inkling-2-mini:latest",       # Primary
        "gemini/gemini-2.5-flash",                  # Fallback nuvem
    ],
    "seth-debug": [
        "ollama-local/inkling-2-mini:latest",       # Primary
        "gemini/gemini-2.5-flash",                  # Fallback nuvem
    ],
    "seth-instrucao": [
        "ollama-local/flint:latest",                # Primary
        "gemini/gemini-2.5-flash",                  # Fallback nuvem
    ],
    "seth-pesado": [
        "ollama-local/flint:latest",                # Primary
        "gemini/gemini-2.5-flash",                  # Fallback nuvem
    ],
    "seth-codigo": [
        "ollama-local/qwen3-8-27b:latest",          # Primary
        "gemini/gemini-2.5-flash",                  # Fallback nuvem
    ],
    "seth-matematica": [
        "ollama-local/qwen3-6-35b-a3b:latest",      # Primary
        "gemini/gemini-2.5-flash",                  # Fallback nuvem
    ],
    "seth-ciencia": [
        "ollama-local/qwen3-6-27b:latest",          # Primary
        "gemini/gemini-2.5-flash",                  # Fallback nuvem
    ],
    "seth-agent": [
        "ollama-local/glm-4.7-flash:latest",        # Primary
        "gemini/gemini-2.5-flash",                  # Fallback nuvem
    ],
    "seth-terminal": [
        "ollama-local/qwen3-8-27b:latest",          # Primary
        "gemini/gemini-2.5-flash",                  # Fallback nuvem
    ],
    "seth-pesquisa": [
        "ollama-local/inkling-2-mini:latest",       # Primary
        "gemini/gemini-2.5-flash",                  # Fallback nuvem
    ],
    "seth-multilingue": [
        "ollama-local/inkling-2-mini:latest",       # Primary
        "gemini/gemini-2.5-flash",                  # Fallback nuvem
    ],
    "seth-escrita": [
        "ollama-local/hemmingway-1:latest",         # Primary
        "gemini/gemini-2.5-flash",                  # Fallback nuvem
    ],
    "seth-roleplay": [
        "ollama-local/gemma-4-31b:latest",          # Primary
        "gemini/gemini-2.5-flash",                  # Fallback nuvem
    ],
    "seth-velocidade": [
        "ollama-local/lfm2-5-24b-a2b:latest",       # Primary
        "gemini/gemini-2.5-flash",                  # Fallback nuvem
    ],
    "seth-gpu-only": [
        "ollama-local/qwen3.5-9b:latest",           # Primary (já instalado)
        "gemini/gemini-2.5-flash",                  # Fallback nuvem
    ],
}

data["filas"] = filas_limpas

from datetime import datetime
data["gerado_em"] = datetime.now().strftime("%Y-%m-%d %H:%M %z")

with open(CAPACIDADES, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

print("capacidades.json LIMPO")
print(f"Filas: {len(filas_limpas)}")
for fila, modelos in filas_limpas.items():
    print(f"  {fila}: {modelos[0]} + {modelos[1]}")