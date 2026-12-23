#!/usr/bin/env bash
# scripts/cabecalho_agata.sh — Cabeçalho de prontidão unificado (Regra 1) para modelos sem gancho.
# Uso: bash scripts/cabecalho_agata.sh --sessao <id> --modelo <nome> [--pronto]
set -euo pipefail

SESSAO=""
MODELO="modelo não verificado"
PULO_QUEBRADO=0

while [ $# -gt 0 ]; do
  case "$1" in
    --sessao) SESSAO="$2"; shift 2 ;;
    --modelo) MODELO="$2"; shift 2 ;;
    --pronto) PULO_QUEBRADO=1; shift ;;
    *) echo "Uso: bash scripts/cabecalho_agata.sh --sessao <id> --modelo <nome> [--pronto]" >&2; exit 2 ;;
  esac
done

[ -z "$SESSAO" ] && { echo "Uso: bash scripts/cabecalho_agata.sh --sessao <id> --modelo <nome> [--pronto]" >&2; exit 2; }

RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
export LC_ALL="${LC_ALL_ECO:-C.UTF-8}"

# --- Turno ---
T_LINHA="$(python3 "$RAIZ/scripts/turno.py" proximo --sessao "$SESSAO" --modelo "$MODELO" 2>/dev/null || true)"
if [ -z "$T_LINHA" ]; then
  T_LINHA="agata · $MODELO · t=? (contado no contexto) · $(TZ=America/Sao_Paulo date '+%d/%m/%Y %H:%M %z') (informado pela interface)"
fi

# --- Última entrada de MEMÓRIAS (python, sem sed frágil) ---
ULTIMA_LINHA="$(python3 - "$RAIZ" <<'PY'
import sys, re
raiz = sys.argv[1]
try:
    with open(f"{raiz}/MEMÓRIAS.md", encoding="utf-8") as f:
        for line in f:
            m = re.match(r"^\((\d+)\)\s+(.*)", line)
            if m:
                num = m.group(1)
                resto = m.group(2).strip()
                titulo = resto.split("·")[0].split("—")[0].strip()
                print(f"Última entrada: ({num}) {titulo} — {resto}")
                break
        else:
            print("Última entrada: não encontrada")
except FileNotFoundError:
    print("Última entrada: MEMÓRIAS.md não encontrado")
PY
)"

# --- Quebrado / pronto ---
if [ "$PULO_QUEBRADO" = "1" ]; then
  QUEBRADO="quebrado: não verificado"
else
  PERIM="$(bash "$RAIZ/scripts/perimetro.sh" 2>/dev/null | grep -i "resultado geral:" | tail -1 || true)"
  if echo "$PERIM" | grep -q "FALHOU"; then
    QUEBRADO="quebrado: perímetro relatou FALHA — leia scripts/perimetro.sh"
  elif echo "$PERIM" | grep -q "OK"; then
    QUEBRADO="quebrado: pronto."
  else
    QUEBRADO="quebrado: não verificado"
  fi
fi

echo "$T_LINHA"
echo "$ULTIMA_LINHA"
echo "$QUEBRADO"
