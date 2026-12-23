#!/usr/bin/env python3
"""Seleção manual de modelo unificada (Seth + agata-code = Agata).
Uso: python3 scripts/agata_model_select.py [list|set|get|reset|providers]
"""

import json
import os
import sys
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CONFIG_FILE = REPO_ROOT / "config" / "agata" / "model_selection.json"
NVIDIA_CONFIG = REPO_ROOT / "config" / "nvidia" / "nvidia_fallback.json"
CAPACIDADES = REPO_ROOT / "config" / "capivara" / "capacidades.json"

def carregar_config():
    try:
        with open(CONFIG_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"selected_model": None, "selected_provider": None, "selection_mode": "auto", "manual_override": False, "preferences": {}, "history": []}

def salvar_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)

def listar_modelos_locais():
    try:
        import subprocess
        result = subprocess.run(["ollama", "list"], capture_output=True, text=True, timeout=10)
        modelos = []
        for linha in result.stdout.strip().split("\n")[1:]:
            if linha.strip():
                partes = linha.split()
                if partes:
                    modelos.append(f"ollama-local/{partes[0]}")
        return modelos
    except Exception:
        return []

def listar_modelos_nvidia():
    try:
        with open(NVIDIA_CONFIG, encoding="utf-8") as f:
            config = json.load(f)
        modelos = set()
        for categoria in ["models", "guardrails", "embeddings", "vision"]:
            val = config.get(categoria, {})
            if isinstance(val, dict):
                for ms in val.values():
                    if isinstance(ms, list):
                        modelos.update(ms)
        for categoria in ["coding_specialists", "experimental", "translation", "pii_detection"]:
            val = config.get(categoria, [])
            if isinstance(val, list):
                modelos.update(val)
        return sorted(modelos)
    except Exception:
        return []

def listar_modelos_openrouter():
    """Modelos gratuitos conhecidos no OpenRouter"""
    return [
        "openrouter/cohere/north-mini-code:free",
        "openrouter/mistralai/mistral-small-3.2:free",
        "openrouter/qwen/qwen3-8-27b:free",
        "openrouter/meta-llama/llama-3.1-8b-instruct:free",
        "openrouter/google/gemma-2-9b-it:free",
    ]

def listar_todos():
    return {
        "local": listar_modelos_locais(),
        "nvidia": listar_modelos_nvidia(),
        "openrouter_free": listar_modelos_openrouter(),
    }

def cmd_list():
    todos = listar_todos()
    print("=== Modelos Disponíveis ===")
    for provider, modelos in todos.items():
        if modelos:
            print(f"\n[{provider.upper()}] ({len(modelos)} modelos)")
            for m in modelos:
                print(f"  - {m}")

def cmd_providers():
    print("=== Provedores Disponíveis ===")
    print("1. local (Ollama) - Gratuito, privado, offline")
    print("2. nvidia (NVIDIA API) - Gratuito com key, modelos premium")
    print("3. openrouter_free - Gratuito, modelos variados")
    print("4. openrouter_pago - Pago, modelos top (Claude, GPT-4, etc.)")

def cmd_get():
    cfg = carregar_config()
    print(f"Modelo selecionado: {cfg.get('selected_model') or '(auto)'}")
    print(f"Provedor: {cfg.get('selected_provider') or '(auto)'}")
    print(f"Modo: {cfg.get('selection_mode')}")
    print(f"Override manual: {cfg.get('manual_override')}")

def cmd_set(modelo, provider):
    cfg = carregar_config()
    cfg["selected_model"] = modelo
    cfg["selected_provider"] = provider
    cfg["selection_mode"] = "manual"
    cfg["manual_override"] = True
    cfg["history"].append({"modelo": modelo, "provider": provider, "timestamp": __import__("datetime").datetime.now().isoformat()})
    if len(cfg["history"]) > 50:
        cfg["history"] = cfg["history"][-50:]
    salvar_config(cfg)
    print(f"[OK] Modelo definido: {provider}/{modelo}")

def cmd_reset():
    cfg = carregar_config()
    cfg["selected_model"] = None
    cfg["selected_provider"] = None
    cfg["selection_mode"] = "auto"
    cfg["manual_override"] = False
    salvar_config(cfg)
    print("[OK] Seleção resetada para automático")

def main():
    if len(sys.argv) < 2:
        print("Uso: python3 agata_model_select.py [list|providers|get|set <modelo> <provider>|reset]")
        sys.exit(1)
    
    cmd = sys.argv[1]
    
    if cmd == "list":
        cmd_list()
    elif cmd == "providers":
        cmd_providers()
    elif cmd == "get":
        cmd_get()
    elif cmd == "set":
        if len(sys.argv) < 4:
            print("Uso: set <modelo> <provider>")
            sys.exit(1)
        cmd_set(sys.argv[2], sys.argv[3])
    elif cmd == "reset":
        cmd_reset()
    else:
        print(f"Comando desconhecido: {cmd}")
        sys.exit(1)

if __name__ == "__main__":
    main()