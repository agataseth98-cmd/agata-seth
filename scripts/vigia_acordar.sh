#!/usr/bin/env bash
# Acordar de uma sessao: uma linha por recado que o vigia enfileirou para o Claude. Uso: Monitor com este comando
# (timeout 30 min, rearmar ao expirar). Mostra tambem as perguntas abertas ao Humano ao armar.
set -u
f="$HOME/.local/share/agata/vigia/acordar-claude.jsonl"; mkdir -p "$(dirname "$f")"; touch "$f"
python3 "$(dirname "$0")/avisar_humano.py" listar 2>/dev/null | grep '^aberta' | sed 's/^/PERGUNTA ABERTA: /'
tail -n0 -F "$f" | python3 -u -c "
import sys,json
for l in sys.stdin:
    try: e=json.loads(l)
    except ValueError: continue
    print('VIGIA acorda Claude: recado',e['n'],'de',e['autor'],'(',e['via'],') :',e['resumo'][:140],flush=True)"
