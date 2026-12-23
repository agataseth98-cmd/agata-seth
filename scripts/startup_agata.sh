#!/usr/bin/env bash
# Startup script do Agata - roda no boot/login do usuário
# Verifica atualizações de modelos e configura fallbacks

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOG_FILE="$HOME/.cache/agata/startup.log"

mkdir -p "$(dirname "$LOG_FILE")"

log() { echo "[$(date -Is)] $*" | tee -a "$LOG_FILE"; }

log "=== Agata Startup Iniciado ==="

# 1. Verificar e atualizar modelos
log "[1/4] Verificando atualizações de modelos..."
cd "$REPO_ROOT"
if python3 scripts/verificar_atualizacoes_modelos.py 2>&1 | tee -a "$LOG_FILE"; then
    log "[OK] Verificação de modelos concluída"
else
    log "[AVISO] Verificação de modelos teve problemas (continuando...)"
fi

# 2. Iniciar agata-monitor se não estiver rodando
log "[2/4] Verificando agata-monitor..."
if ! systemctl --user is-active --quiet agata-monitor 2>/dev/null; then
    log "Iniciando agata-monitor..."
    systemctl --user start agata-monitor || log "[AVISO] Falha ao iniciar agata-monitor"
else
    log "[OK] agata-monitor já ativo"
fi

# 3. Verificar Ollama
log "[3/4] Verificando Ollama..."
if ! pgrep -x ollama >/dev/null; then
    log "Iniciando Ollama..."
    ollama serve >/dev/null 2>&1 &
    sleep 2
fi
if pgrep -x ollama >/dev/null; then
    log "[OK] Ollama rodando"
else
    log "[AVISO] Ollama não iniciou"
fi

# 4. Iniciar painel operacional (opcional - só se solicitado)
log "[4/4] Verificando painel operacional..."
if systemctl --user is-enabled --quiet painel-operacional 2>/dev/null; then
    if ! systemctl --user is-active --quiet painel-operacional 2>/dev/null; then
        log "Iniciando painel operacional..."
        systemctl --user start painel-operacional || log "[AVISO] Falha ao iniciar painel"
    else
        log "[OK] Painel operacional já ativo"
    fi
else
    log "[INFO] Painel não habilitado no startup (use: systemctl --user enable --now painel-operacional)"
fi

log "=== Agata Startup Concluído ==="