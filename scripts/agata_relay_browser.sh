#!/usr/bin/env bash
# agata_relay_browser.sh — abre o Chromium do Conselho em Rede com a extensao oficial (16/12/2026).
# Perfil persistente (logins ficam nele), extensao versionada em redesign/painel_operacional/relay-extension-v2,
# SEM porta de depuracao remota (removida de proposito em 2026-11; ver MEMORIAS 0919). Login e manual, uma vez.
# Uso: scripts/agata_relay_browser.sh   (nao bloqueia: abre e devolve o controle)
set -euo pipefail
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
PERFIL="${AGATA_RELAY_PROFILE:-$HOME/.config/agata/relay-profile}"
EXT="${AGATA_RELAY_EXTENSION:-$RAIZ/redesign/painel_operacional/relay-extension-v2}"
MARCA="$PERFIL/.relay-session-initialized"
URLS=(https://chat.deepseek.com/ https://gemini.google.com/ https://chat.z.ai/ https://chatgpt.com/ https://claude.ai/
      https://grok.com/ https://qwen.ai/ https://chat.mistral.ai/ https://www.kimi.ai/en/)
case "$PERFIL" in /tmp/*|/var/tmp/*|/dev/shm/*|*/.cache/*) echo "erro: perfil temporario recusado: $PERFIL" >&2; exit 1;; esac
[ -f "$EXT/manifest.json" ] || { echo "erro: extensao nao encontrada em $EXT" >&2; exit 1; }
command -v chromium >/dev/null || { echo "erro: chromium nao instalado" >&2; exit 1; }
mkdir -p "$PERFIL"
ARGS=(--user-data-dir="$PERFIL" --profile-directory=Default --disable-extensions-except="$EXT" --load-extension="$EXT"
      --no-first-run --no-default-browser-check --disable-features=Translate)
if [ -e "$MARCA" ]; then ARGS+=(--restore-last-session "${URLS[@]}"); else printf 'primeira sessao\n' > "$MARCA"; ARGS+=("${URLS[@]}"); fi
echo "[agata_relay_browser] perfil $PERFIL | extensao $EXT"
setsid chromium "${ARGS[@]}" >/dev/null 2>&1 &
echo "[agata_relay_browser] chromium iniciado (pid $!)"
