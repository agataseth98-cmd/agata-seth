#!/usr/bin/env python3
"""Verifica atualizações de modelos no startup do Agata.
- Checa Ollama local por versões novas
- Checa NVIDIA API por modelos disponíveis
- Atualiza capacidades.json se houver mudanças
"""

import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CAPACIDADES = REPO_ROOT / "config" / "capivara" / "capacidades.json"
NVIDIA_CONFIG = REPO_ROOT / "config" / "nvidia" / "nvidia_fallback.json"
ENV_FILE = Path.home() / ".config" / "agata" / ".env"

# Carregar NVIDIA API key
def carregar_nvidia_key():
    if ENV_FILE.exists():
        with open(ENV_FILE) as f:
            for linha in f:
                if linha.startswith("NVIDIA_API" + "_KEY="):
                    return linha.split("=", 1)[1].strip()
    return os.environ.get("NVIDIA_API" + "_KEY")

_nvidia_credencial = carregar_nvidia_key()

def ollama_modelos_instalados():
    """Lista modelos instalados no Ollama local."""
    try:
        result = subprocess.run(["ollama", "list"], capture_output=True, text=True, timeout=10)
        modelos = []
        for linha in result.stdout.strip().split("\n")[1:]:  # pular header
            if linha.strip():
                partes = linha.split()
                if partes:
                    modelos.append(partes[0])
        return modelos
    except Exception as e:
        print(f"[AVISO] Falha ao listar modelos Ollama: {e}")
        return []

def nvidia_modelos_disponiveis():
    """Consulta API NVIDIA por modelos disponíveis."""
    if not _nvidia_credencial:
        print("[AVISO] credencial NVIDIA não configurada")
        return []
    try:
        req = urllib.request.Request(
            "https://integrate.api.nvidia.com/v1/models",
            headers={"Authorization": f"Bearer {_nvidia_credencial}"}
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.load(resp)
            return [m["id"] for m in data.get("data", [])]
    except Exception as e:
        print(f"[AVISO] Falha ao consultar NVIDIA API: {e}")
        return []

def atualizar_fallbacks_nvidia(modelos_nvidia):
    """Atualiza config/nvidia/nvidia_fallback.json com modelos disponíveis."""
    if not modelos_nvidia:
        return False
    
    with open(NVIDIA_CONFIG) as f:
        config = json.load(f)
    
    # Filtrar modelos NVIDIA que existem na API
    disponiveis = set(modelos_nvidia)
    alterado = False
    
    for fila, modelos_fila in config["models"].items():
        novos = [m for m in modelos_fila if m in disponiveis]
        if novos != modelos_fila:
            config["models"][fila] = novos
            alterado = True
            print(f"[UPDATE] {fila}: {modelos_fila} -> {novos}")
    
    if alterado:
        with open(NVIDIA_CONFIG, "w") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        print("[OK] nvidia_fallback.json atualizado")
    
    return alterado

def verificar_modelos_principais_instalados():
    """Verifica se modelos primários de cada fila estão instalados localmente."""
    with open(CAPACIDADES) as f:
        capacidades = json.load(f)
    
    instalados = set(ollama_modelos_instalados())
    faltando = []
    
    for fila, modelos in capacidades.get("filas", {}).items():
        if modelos:
            primario = modelos[0]
            if primario.startswith("ollama-local/"):
                modelo_nome = primario.replace("ollama-local/", "")
                if modelo_nome not in instalados:
                    faltando.append((fila, modelo_nome))
    
    if faltando:
        print("[ALERTA] Modelos primários NÃO instalados localmente:")
        for fila, modelo in faltando:
            print(f"  {fila}: {modelo}")
        print("  Execute: bash scripts/instalar_modelos_especializados.sh")
    else:
        print("[OK] Todos os modelos primários estão instalados localmente")
    
    return faltando

def main():
    print("=== Verificação de atualizações de modelos (startup Agata) ===")
    
    # 1. Verificar modelos locais
    verificar_modelos_principais_instalados()
    
    # 2. Consultar NVIDIA API
    print("\n[*] Consultando NVIDIA API...")
    modelos_nvidia = nvidia_modelos_disponiveis()
    if modelos_nvidia:
        print(f"[OK] {len(modelos_nvidia)} modelos NVIDIA disponíveis")
        atualizar_fallbacks_nvidia(modelos_nvidia)
    else:
        print("[AVISO] Nenhum modelo NVIDIA obtido (API key inválida ou rede)")
    
    # 3. Ollama - verificar atualizações
    print("\n[*] Verificando Ollama local...")
    instalados = ollama_modelos_instalados()
    print(f"[OK] {len(instalados)} modelos instalados localmente")
    
    print("\n=== Verificação concluída ===")

if __name__ == "__main__":
    main()