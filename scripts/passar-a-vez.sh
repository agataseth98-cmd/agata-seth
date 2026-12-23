#!/usr/bin/env bash
# scripts/passar-a-vez.sh — Atualiza ESTADO-CAVALO.md para handoff entre modelos.
#
# Uso:
#   bash scripts/passar-a-vez.sh --sessao <id> --modelo <nome> --na-sela <sim|não> \
#       --fez "<texto>" --faltando "<texto>" --proximo "<texto>" \
#       [--diff <caminho>] [--aprovado <nome>]
#
# Escreve um novo bloco no topo de ESTADO-CAVALO.md, preservando os antigos.
# Qualquer modelo lê ESTADO-CAVALO.md antes de começar e atualiza ao passar a vez.
set -euo pipefail

SESSAO=""
MODELO="modelo não verificado"
NA_SELA="não"
FEZ=""
FALTANDO=""
PROXIMO=""
DIFF="-"
APROVADO="-"

while [ $# -gt 0 ]; do
  case "$1" in
    --sessao) SESSAO="$2"; shift 2 ;;
    --modelo) MODELO="$2"; shift 2 ;;
    --na-sela) NA_SELA="$2"; shift 2 ;;
    --fez) FEZ="$2"; shift 2 ;;
    --faltando) FALTANDO="$2"; shift 2 ;;
    --proximo) PROXIMO="$2"; shift 2 ;;
    --diff) DIFF="$2"; shift 2 ;;
    --aprovado) APROVADO="$2"; shift 2 ;;
    *) echo "Argumento desconhecido: $1" >&2; exit 2 ;;
  esac
done

[ -z "$SESSAO" ] && { echo "Uso: bash scripts/passar-a-vez.sh --sessao <id> --modelo <nome> ..." >&2; exit 2; }

RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
ESTADO="$RAIZ/ESTADO-CAVALO.md"
HORA="$(TZ=America/Sao_Paulo date '+%d/%m/%Y %H:%M %z')"

# Turno atual
T_LINHA="$(python3 "$RAIZ/scripts/turno.py" atual --sessao "$SESSAO" --modelo "$MODELO" 2>/dev/null || true)"
T_VALOR="$(echo "$T_LINHA" | grep -o 't=[^ ]*' | head -1 || echo "t=?")"

# Última entrada do Conselho
CONSELHO_NUM="$(python3 - "$RAIZ" <<'PY'
import sys, re
raiz = sys.argv[1]
try:
    with open(f"{raiz}/MEMÓRIAS.md", encoding="utf-8") as f:
        for line in f:
            m = re.match(r"^\((\d+)\)\s+", line)
            if m:
                print(m.group(1))
                break
        else:
            print("-")
except FileNotFoundError:
    print("-")
PY
)"

NOVO_BLOCO=$(cat <<BLOCO
## $HORA · $MODELO · $T_VALOR
Na sela: $NA_SELA
Fez: $FEZ
Faltando: $FALTANDO
Próximo passo: $PROXIMO
Cache: $CONSELHO_NUM
Diff: $DIFF
APROVADO: $APROVADO

BLOCO
)

# Insere no topo, preservando o restante
if [ -f "$ESTADO" ]; then
  ANTIGO="$(cat "$ESTADO")"
  printf '%s\n%s\n' "$NOVO_BLOCO" "$ANTIGO" > "$ESTADO"
else
  printf '%s\n' "$NOVO_BLOCO" > "$ESTADO"
fi

echo "Estado do cavalo atualizado em ESTADO-CAVALO.md"
echo "$T_LINHA"
