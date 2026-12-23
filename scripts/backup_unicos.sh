#!/usr/bin/env bash
# Backup restic dos arquivos UNICOS (config/backup-unicos.txt) para o HD. HD ausente NAO e erro (decisao do Humano: nada depende dele): avisa e sai 0.
# A senha so vai ao restic por --password-file (nunca lida nem impressa). Uso: backup_unicos.sh [--dry-run]
set -uo pipefail
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
HD="$(head -n1 "$HOME/.config/agata/hd-backup" 2>/dev/null || true)"; HD="${HD:-/run/media/${USER:-$(id -un)}/AgataBkup01}"
REPO="${AGATA_RESTIC_REPO:-$HD/restic-agata-local}"; PASS="$HOME/.config/agata/restic.pass"
if [ ! -d "$REPO" ]; then echo "HD ausente (repositorio restic nao encontrado): nada feito; rode de novo com o HD conectado."; exit 0; fi
[ -r "$PASS" ] || { echo "ERRO: sem $PASS (so existe na Maquina)"; exit 1; }
CAMINHOS=(); while IFS= read -r l; do l="${l%%#*}"; l="${l//\~/$HOME}"; l="$(echo "$l" | xargs)"; [ -n "$l" ] && [ -e "$l" ] && CAMINHOS+=("$l"); done < "$RAIZ/config/backup-unicos.txt"
[ "${#CAMINHOS[@]}" -gt 0 ] || { echo "ERRO: nenhum caminho existente em config/backup-unicos.txt"; exit 1; }
EXTRA=(); [ "${1:-}" = "--dry-run" ] && EXTRA=(--dry-run)
restic -r "$REPO" --password-file "$PASS" backup --tag unicos "${EXTRA[@]}" "${CAMINHOS[@]}"
