#!/usr/bin/env bash
# opencode_agata.sh <worktree> <arquivo-do-pacote> [segundos]   (16/12/2026)
# Env opcionais: OPENCODE_AGENTE (padrao agata-dev) e OPENCODE_MODELO (provedor/modelo; vazio = padrao do OpenCode).
# Roda o OpenCode como executor do Agata, com as regras garantidas pelo SISTEMA OPERACIONAL, nao so por instrucao:
#  - so escreve na worktree dada, no estado do proprio OpenCode, no contador de turno e no cache do Conselho (so acrescenta);
#  - ~/.config/agata (onde fica o .env), ~/.ssh e ~/.gnupg ficam inacessiveis; o resto do $HOME e somente leitura;
#  - sem sudo (NoNewPrivileges), /tmp privado, tempo e memoria limitados;
#  - a worktree tem de estar em <repo>/.claude/worktrees/ (nunca o checkout vivo).
# O OpenCode le o AGENTS.md da worktree: mesmas diretrizes de qualquer modelo (Regra 1, concisao, voz comum).
# Ele nao comita, nao aplica, nao roda aprovar.sh: entrega o diff na worktree e o relatorio na saida.
set -euo pipefail
wt="$(cd "${1:?uso: opencode_agata.sh <worktree> <pacote.txt> [segundos]}" && pwd)"
pacote="${2:?faltou o arquivo do pacote}"
seg="${3:-1500}"
agente="${OPENCODE_AGENTE:-agata-dev}"
modelo="${OPENCODE_MODELO:-}"
# valores vao como argumento, nunca por shell: so caracteres de nome de agente/modelo
[[ "$agente" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "recusado: OPENCODE_AGENTE invalido" >&2; exit 2; }
[[ -z "$modelo" || "$modelo" =~ ^[A-Za-z0-9._:/-]+$ ]] || { echo "recusado: OPENCODE_MODELO invalido" >&2; exit 2; }
extra=(--agent "$agente"); [ -n "$modelo" ] && extra+=(-m "$modelo")
# repositorio PRINCIPAL (mesmo quando este script roda de dentro de uma worktree): o dono do .git comum
raiz="$(dirname "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && git rev-parse --path-format=absolute --git-common-dir)")"
case "$wt" in "$raiz"/.claude/worktrees/*) ;; *) echo "recusado: $wt nao e uma worktree de $raiz/.claude/worktrees/" >&2; exit 2;; esac
[ -f "$pacote" ] || { echo "recusado: pacote $pacote nao existe" >&2; exit 2; }
id="opencode-$(basename "$wt")"
msg="$(cat "$pacote")

Voce e o executor OpenCode do Agata. Siga o AGENTS.md desta worktree. Abra a resposta com o cabecalho da Regra 1 (rode: python3 scripts/turno.py proximo --sessao $id --modelo opencode). Nao commite, nao aplique, nao rode aprovar.sh, nao abra ~/.config/agata. Entregue: arquivos alterados, saida real do teste e o que nao mediu."
mkdir -p "$HOME/.cache/agata/turnos" "$HOME/.local/share/agata/cache-conselho"
exec systemd-run --user --wait --pipe --collect --quiet \
  -p NoNewPrivileges=yes -p PrivateTmp=yes -p ProtectSystem=strict -p ProtectHome=read-only \
  -p "ReadWritePaths=$wt $HOME/.local/share/opencode $HOME/.cache/opencode $HOME/.local/state/opencode $HOME/.cache/agata/turnos $HOME/.local/share/agata/cache-conselho" \
  -p "InaccessiblePaths=$HOME/.config/agata $HOME/.ssh $HOME/.gnupg" \
  -p "RuntimeMaxSec=$seg" -p MemoryMax=4G \
  -E "PATH=$HOME/.opencode/bin:/usr/local/bin:/usr/bin:/bin" -E "HOME=$HOME" \
  -- opencode run --dir "$wt" --title "$id" "${extra[@]}" --auto -- "$msg"
