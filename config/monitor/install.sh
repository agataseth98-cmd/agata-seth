#!/usr/bin/env bash
# install.sh — instala agata-monitor como systemd user service
# Uso: ./install.sh [--user|--system] [--enable] [--start] [--viewer-port PORT]

set -euo pipefail

MONITOR_DIR="$HOME/.config/agata/monitor"
SERVICE_FILE="$MONITOR_DIR/agata-monitor.service"
REFRESH_SCRIPT="$MONITOR_DIR/refresh.sh"
CONFIG_FILE="$MONITOR_DIR/agata.json"
VIEWER_FILE="$MONITOR_DIR/viewer.html"

MODE="user"
ENABLE=false
START=false
VIEWER_PORT=20147

for arg in "$@"; do
  case "$arg" in
    --user) MODE="user" ;;
    --system) MODE="system" ;;
    --enable) ENABLE=true ;;
    --start) START=true ;;
    --viewer-port=*) VIEWER_PORT="${arg#*=}" ;;
    --viewer-port) shift; VIEWER_PORT="${1:-$VIEWER_PORT}" ;;
    -h|--help)
      cat <<EOF
Uso: $0 [opções]
Opções:
  --user            Instala como user service (padrão)
  --system          Instala como system service (requer sudo)
  --enable          Habilita o serviço para iniciar no boot/login
  --start           Inicia o serviço imediatamente
  --viewer-port N   Porta do viewer HTTP (padrão: 20147)
  -h, --help        Mostra esta ajuda
EOF
      exit 0
      ;;
  esac
done

log() { echo "[$(date -Is)] $*"; }
err() { echo "[$(date -Is)] ERRO: $*" >&2; }

# Verificações
[[ -f "$REFRESH_SCRIPT" ]] || { err "refresh.sh não encontrado em $REFRESH_SCRIPT"; exit 1; }
[[ -f "$CONFIG_FILE" ]] || { err "agata.json não encontrado em $CONFIG_FILE"; exit 1; }
[[ -x "$REFRESH_SCRIPT" ]] || chmod +x "$REFRESH_SCRIPT"

# Ajusta porta no config se viewer habilitado
if jq -e '.viewer.enabled' "$CONFIG_FILE" >/dev/null; then
  jq --argjson port "$VIEWER_PORT" '.viewer.port = $port' "$CONFIG_FILE" > "$CONFIG_FILE.tmp" && mv "$CONFIG_FILE.tmp" "$CONFIG_FILE"
  log "Viewer configurado na porta $VIEWER_PORT"
fi

# Cria diretórios de cache/log
mkdir -p "$HOME/.cache/agata/monitor"

# Instala service
if [[ "$MODE" == "system" ]]; then
  SERVICE_DEST="/etc/systemd/system/agata-monitor.service"
  log "Instalando como system service em $SERVICE_DEST (requer sudo)"
  sudo cp "$SERVICE_FILE" "$SERVICE_DEST"
  sudo systemctl daemon-reload
  SERVICE_CMD="sudo systemctl"
else
  SERVICE_DEST="$HOME/.config/systemd/user/agata-monitor.service"
  log "Instalando como user service em $SERVICE_DEST"
  mkdir -p "$(dirname "$SERVICE_DEST")"
  cp "$SERVICE_FILE" "$SERVICE_DEST"
  systemctl --user daemon-reload
  SERVICE_CMD="systemctl --user"
fi

$ENABLE && { log "Habilitando serviço..."; $SERVICE_CMD enable agata-monitor; }
$START && { log "Iniciando serviço..."; $SERVICE_CMD start agata-monitor; }

log "Instalação concluída."
log "Comandos úteis:"
echo "  $SERVICE_CMD status agata-monitor"
echo "  $SERVICE_CMD logs -f agata-monitor"
echo "  $SERVICE_CMD stop agata-monitor"
echo "  $SERVICE_CMD disable agata-monitor"

# Teste rápido
if [[ "$MODE" == "user" ]]; then
  log "Testando coleta única..."
  "$REFRESH_SCRIPT" --once --config "$CONFIG_FILE" && log "Coleta de teste OK" || err "Falha na coleta de teste"
fi

# Viewer
if [[ -f "$VIEWER_FILE" ]]; then
  log "Viewer disponível em: file://$VIEWER_FILE"
  log "Ou sirva com: python3 -m http.server $VIEWER_PORT -d $MONITOR_DIR"
fi