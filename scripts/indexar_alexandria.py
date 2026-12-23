#!/usr/bin/env python3
"""Indexa os arquivos essenciais do Agata na Alexandria."""
import sys, os, hashlib, sqlite3, tempfile, tarfile, subprocess, io, shutil
from pathlib import Path
from datetime import datetime, timezone
import re

REPO = Path(__file__).resolve().parents[1]
CACHE_DIR = Path.home() / '.cache' / 'agata' / 'nova-versao'
CACHE_DIR.mkdir(parents=True, exist_ok=True)

sha = subprocess.run(['git', '-C', str(REPO), 'rev-parse', '--verify', 'HEAD^{commit}'],
                     capture_output=True, text=True, check=True).stdout.strip()
print(f'Commit: {sha}')

destino = CACHE_DIR / 'alexandria' / 'acervo' / 'snapshots' / sha[:12]
if (destino / '.completo').exists():
    print(f'Snapshot já existe')
else:
    bruto = subprocess.run(['git', '-C', str(REPO), 'archive', '--format=tar', sha],
                           capture_output=True, check=True).stdout
    tmp = Path(tempfile.mkdtemp(dir=destino.parent if destino.parent.exists() else None, prefix='.snap-'))
    with tarfile.open(fileobj=io.BytesIO(bruto)) as tar:
        tar.extractall(tmp, filter='data')
    (tmp / '.commit').write_text(sha + '\n', encoding='utf-8')
    (tmp / '.completo').write_text('', encoding='utf-8')
    shutil.copytree(tmp, destino)
    shutil.rmtree(tmp)
    print(f'Snapshot criado: {destino}')

ARQUIVOS_ESENCIAIS = [
    'memoria/camadas/MEMÓRIAS.md',
    'memoria/camadas/MEMORIAS-MORNO.md',
    'memoria/frio/MEMORIAS-FRIO-2026-09-06-com-migrado.md',
    'memoria/frio/MEMORIAS-FRIO-2026-09-06.md',
    'memoria/frio/MEMORIAS-FRIO-2026-09-06-2.md',
    'memoria/frio/MEMORIAS-FRIO-2026-09-06-3.md',
    'memoria/frio/MEMORIAS-FRIO-2026-09-06-4.md',
    'memoria/frio/MEMORIAS-FRIO-2026-09-06-5.md',
    'memoria/frio/MEMORIAS-FRIO-2026-09-06-7.md',
    'memoria/frio/MEMORIAS-FRIO-2026-09-06-8.md',
    'memoria/frio/MEMORIAS-FRIO-2026-09-06-9.md',
    'memoria/frio/MEMORIAS-FRIO-2026-09-06-10.md',
    'memoria/frio/MEMORIAS-FRIO-2026-10-23.md',
    'memoria/frio/MEMORIAS-FRIO-2026-12-07-2.md',
    'memoria/frio/MEMORIAS-FRIO-2026-12-07-3.md',
    'memoria/frio/MEMORIAS-FRIO-2026-12-07-4.md',
    'codigo/skills/agata-fluxo/SKILL.md',
    'codigo/skills/agata-aplicar-proposta/SKILL.md',
    'codigo/skills/agata-equipe/SKILL.md',
    'codigo/skills/agata-arranque/SKILL.md',
    'codigo/skills/agata-voz/SKILL.md',
    'codigo/skills/agata-voz-cerebro/SKILL.md',
    'codigo/skills/agata-mapear-humano/SKILL.md',
    'codigo/skills/agata-conversar-com-seth/SKILL.md',
    'codigo/skills/agata-relay-provedores/SKILL.md',
    'codigo/skills/agata-time-inovacao/SKILL.md',
    'codigo/skills/agata-engenharia-reversa/SKILL.md',
    'codigo/skills/agata-llm-fundamentos/SKILL.md',
    'codigo/skills/agata-hardware/SKILL.md',
    'codigo/skills/agata-bughunter/SKILL.md',
    'codigo/skills/agata-painel/SKILL.md',
    'codigo/skills/agata-humana/SKILL.md',
    'codigo/skills/INDICE.md',
    'redesign/alexandria/acervo.py',
    'redesign/alexandria/spec/spec.md',
    'redesign/alexandria/spec/acceptance.json',
    'redesign/alexandria/tests/test_alexandria.py',
    'redesign/alexandria/tests/eval/goldens/core.jsonl',
    'redesign/alexandria/tests/eval/goldens/off_topic.jsonl',
    'redesign/alexandria/tests/eval/corpus_fingerprint.txt',
    'canon/REGRAS.md',
    'canon/PROTOCOLOS.md',
    'canon/FALHAS.md',
    'canon/PROJETO.md',
    'canon/AGENTS.md',
    'canon/PROMPT_CARREGAMENTO.md',
    'canon/README.md',
]

arquivos = []
for rel in ARQUIVOS_ESENCIAIS:
    p = REPO / rel
    if p.is_file():
        arquivos.append(p)
    else:
        print(f'  NÃO ENCONTRADO: {rel}')

print(f'Indexando {len(arquivos)} arquivos...')

con = sqlite3.connect(str(CACHE_DIR / 'indice.sqlite3'))
con.executescript('''
CREATE TABLE IF NOT EXISTS objects(object_id TEXT PRIMARY KEY, tipo TEXT, entrada INTEGER, caminho TEXT, linha INTEGER,
  commit_ TEXT, sha256 TEXT, classification TEXT, editorial_status TEXT, origem TEXT,
  v_identidade TEXT, v_integridade TEXT, v_suporte TEXT);
CREATE TABLE IF NOT EXISTS relations(src TEXT, dst_entrada INTEGER, tipo TEXT);
CREATE TABLE IF NOT EXISTS trechos(rowid INTEGER PRIMARY KEY, object_id TEXT, linha INTEGER, texto TEXT);
CREATE VIRTUAL TABLE IF NOT EXISTS trechos_fts USING fts5(texto, content='trechos', content_rowid='rowid',
  tokenize='unicode61 remove_diacritics 2');
''')

def _blocos(linhas):
    ini, buf = None, []
    for i, ln in enumerate(linhas, 1):
        if ln.strip():
            if ini is None:
                ini = i
            buf.append(ln)
        elif buf:
            yield ini, '\n'.join(buf)
            ini, buf = None, []
    if buf:
        yield ini, '\n'.join(buf)

n_obj = 0
n_trecho = 0
con.execute('DELETE FROM objects')
con.execute('DELETE FROM trechos')
con.execute('DELETE FROM trechos_fts')

for p in arquivos:
    try:
        texto = p.read_text(encoding='utf-8', errors='replace')
    except Exception:
        continue

    rel = p.relative_to(REPO).as_posix()
    linhas = texto.splitlines()

    obj_id = f'alex:arquivo:{rel}'
    sha256 = hashlib.sha256(texto.encode()).hexdigest()
    con.execute('INSERT OR REPLACE INTO objects VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
                (obj_id, 'arquivo', None, rel, 1, sha, sha256, 'public', 'revisado', 'canon', 'git:'+sha[:12], 'sha256', 'not_checked'))
    n_obj += 1

    entradas = [(i, int(m.group(1))) for i, ln in enumerate(linhas, 1) if (m := re.match(r'^\((\d{1,4})\)\s', ln))]
    cabeca = linhas[:entradas[0][0] - 1] if entradas else linhas
    for j, bloco_texto in enumerate(_blocos(cabeca)):
        con.execute('INSERT INTO trechos(object_id, linha, texto) VALUES (?,?,?)',
                    (obj_id, j+1, bloco_texto[:4000]))
        n_trecho += 1

    if entradas:
        limites = [i for i, _ in entradas] + [len(linhas) + 1]
        for (i, n), fim in zip(entradas, limites[1:]):
            corpo = '\n'.join(linhas[i-1:fim-1])
            obj_id_ent = f'alex:entrada:{n}@{rel}'
            con.execute('INSERT OR REPLACE INTO objects VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
                        (obj_id_ent, 'entrada', n, rel, i, sha, hashlib.sha256(corpo.encode()).hexdigest(),
                         'public', 'revisado', 'canon', 'git:'+sha[:12], 'sha256', 'not_checked'))
            n_obj += 1
            for k, bloco_texto in enumerate(_blocos(linhas[i-1:fim-1])):
                con.execute('INSERT INTO trechos(object_id, linha, texto) VALUES (?,?,?)',
                            (obj_id_ent, k+1, bloco_texto[:4000]))
                n_trecho += 1

con.commit()
con.close()
print(f'Indexação completa: {n_obj} objetos, {n_trecho} trechos')