#!/usr/bin/env bash
# instalar_agata.sh — prepara o Agata numa Máquina nova.
# Padrão: DRY-RUN (só mostra o plano, não escreve nada). Aplicar: instalar_agata.sh --executar
# Idempotente. Não usa sudo: comandos que pedem sudo são só impressos, quem roda é você.
# Quem faz o trabalho de ligar unidades e memória vazia é scripts/replicar_sistema.py (não duplicado aqui).
set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DOCTOR="$RAIZ/scripts/agata_doctor.py"
EXEMPLO="$RAIZ/CHAVES.env.exemplo"
MANIFESTO="$RAIZ/config/replicacao-manifesto.json"
CONF="$HOME/.config/agata"
ENV_DEST="$CONF/.env"

EXECUTAR=0
if [ "$#" -gt 1 ]; then echo "uso: $0 [--executar]" >&2; exit 2; fi
case "${1:-}" in
  "") ;;
  --executar) EXECUTAR=1 ;;
  *) echo "uso: $0 [--executar]" >&2; exit 2 ;;
esac

passo() { echo; echo "== $1"; }
faca() {
  if [ "$EXECUTAR" = 1 ]; then "$@"; else echo "   (dry-run) $*"; fi
}

echo "instalar_agata: modo $([ "$EXECUTAR" = 1 ] && echo EXECUTAR || echo 'DRY-RUN (nada é escrito; para aplicar, --executar)')"

passo "1/7 pré-requisitos (Python 3.11+, git, systemd de usuário)"
rc=0
python3 "$DOCTOR" --prereq || rc=$?
if [ "$rc" -ne 0 ]; then
  if [ "$EXECUTAR" = 1 ]; then echo "   parando: resolva os pré-requisitos acima e rode de novo." >&2; exit 1; fi
  echo "   (dry-run: seguindo para mostrar o plano; em --executar isto para a instalação)"
fi

passo "2/7 pasta de configuração ~/.config/agata (modo 0700)"
faca mkdir -p "$CONF"
faca chmod 700 "$CONF"

passo "3/7 arquivo de chaves ~/.config/agata/.env"
[ -f "$EXEMPLO" ] || { echo "   falta o modelo $EXEMPLO" >&2; exit 1; }
if [ -e "$ENV_DEST" ]; then
  echo "   já existe; não mexo no conteúdo"
else
  faca install -m 600 "$EXEMPLO" "$ENV_DEST"
  echo "   PREENCHA À MÃO as chaves em ~/.config/agata/.env (nunca cole chave no chat)."
fi

passo "4/7 unidades systemd e ligações (replicar_sistema.py instalar --ligar)"
faca python3 "$RAIZ/scripts/replicar_sistema.py" instalar --ligar
echo "   o replicar também cria a memória vazia no clone (só o que faltar; não sobrescreve)."

passo "5/7 modelos do Ollama (só imprimo; rode você, pode demorar)"
if [ -f "$MANIFESTO" ]; then
  python3 -I -c 'import json, sys
for m in json.load(open(sys.argv[1], encoding="utf-8")).get("modelos_ollama", []):
    print("   ollama pull " + m)' "$MANIFESTO"
else
  echo "   manifesto ausente: $MANIFESTO"
fi

passo "6/7 comandos com sudo (NÃO rodo; rode você se o doctor pedir)"
echo "   instalar o Ollama (se faltar):  curl -fsSL https://ollama.com/install.sh | sh"
echo "   subir o Ollama no boot:         sudo systemctl enable --now ollama"
echo "   driver NVIDIA (se o doctor acusar): sudo dkms autoinstall, depois reinicie a Máquina"
echo "   sessão sem login gráfico:       sudo loginctl enable-linger $(id -un)"

passo "7/7 conferência final (doctor)"
rc=0
python3 "$DOCTOR" || rc=$?
echo
if [ "$EXECUTAR" = 0 ]; then echo "dry-run: nada foi escrito. Para aplicar: $0 --executar"; fi
exit "$rc"
