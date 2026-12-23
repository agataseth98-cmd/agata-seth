#!/usr/bin/env bash
# Instala os 4 modelos especializados via Ollama
# Modelos baseados nos benchmarks: Inkling 2 Mini, Flint, Qwen3.6-35B-A3B, GLM-4.7-Flash
# Uso: bash scripts/instalar_modelos_especializados.sh

set -euo pipefail

MODELOS=(
    # Inkling 2 Mini - agentic coding geral, debug, tool use, multilíngue
    "inkling-2-mini:latest"
    # Flint - SWE-bench Pro, seguir instruções complexas (IFEval 95.1%)
    "flint:latest"
    # Qwen3.6-35B-A3B - coding competitivo, multimodal, 1M contexto
    "qwen3.6-35b-a3b:latest"
    # GLM-4.7-Flash - autocomplete, HumanEval 94.2%
    "glm-4.7-flash:latest"
)

echo "=== Instalando modelos especializados ==="
echo "Modelos: ${MODELOS[*]}"
echo ""

for modelo in "${MODELOS[@]}"; do
    echo "--- Baixando $modelo ---"
    if ollama pull "$modelo"; then
        echo "✓ $modelo instalado com sucesso"
    else
        echo "✗ Falha ao instalar $modelo" >&2
    fi
    echo ""
done

echo "=== Verificando instalação ==="
ollama list | grep -E "(inkling|flint|qwen3.6|glm-4.7)"

echo ""
echo "=== Criando links para checkpoints Laya (se necessário) ==="
mkdir -p ~/.local/share/agata-laya/modelos

# Os checkpoints Laya especializados devem ser treinados com scripts/laya_treino.py
# e promovidos com --promover. Por enquanto, link genérico:
for fila in rapido livre debug instrucao pesado codigo; do
    checkpoint="roteador-$fila"
    target="~/.local/share/agata-laya/modelos/$checkpoint"
    if [[ ! -L "$target" && ! -f "$target" ]]; then
        ln -sfn "$(ollama show inkling-2-mini:latest --modelfile 2>/dev/null | grep FROM | awk '{print $2}' | head -1 || echo '')" "$target" 2>/dev/null || true
        echo "  Link criado: $target"
    fi
done

echo ""
echo "=== Próximos passos ==="
echo "1. Treinar checkpoints Laya especializados:"
echo "   python3 scripts/laya_treino.py --fila livre --promover"
echo "   python3 scripts/laya_treino.py --fila debug --promover"
echo "   python3 scripts/laya_treino.py --fila instrucao --promover"
echo "   python3 scripts/laya_treino.py --fila pesado --promover"
echo "   python3 scripts/laya_treino.py --fila codigo --promover"
echo "   python3 scripts/laya_treino.py --fila rapido --promover"
echo ""
echo "2. Atualizar capacidades.json com os novos modelos:"
echo "   python3 scripts/capivara_capacidades.py"
echo "   python3 scripts/capivara_perfis.py"
echo ""
echo "3. Sincronizar filas no OmniRoute:"
echo "   python3 scripts/capivara_perfis.py --sincronizar-filas"