#!/usr/bin/env python3
"""Limpeza OFICIAL de blobs orfaos do ollama (decisao do Humano, chat, 17/12/2026). Orfao = blob que NENHUM manifesto cita (config nem camadas).
Seguro por desenho: so apaga dentro de <raiz>/blobs; recusa se houver '*-partial' (download em curso) ou se algum manifesto for ilegivel (nao sabe o que e usado);
ignora blobs com menos de 1 h; *-partial com mais de 24 h conta como download abandonado; relê os manifestos imediatamente antes de apagar. Sem --executar so mostra (dry-run).
ATENCAO: o padrao (--raiz omitido) e o armazem do USUARIO (~/.local/share/ollama). O servico ollama em execucao roda como usuario "ollama" com outro armazem
(/usr/share/ollama/.ollama/models, ilegivel para o usuario comum); para limpa-lo, rode como esse usuario com --raiz explicito.
Uso: limpar_ollama_orfaos.py [--executar] [--raiz DIR] | --selftest"""
import json, sys, tempfile, time
from pathlib import Path
RAIZ = Path.home() / ".local/share/ollama/models"

def referenciados(raiz):
    ref = set()
    for p in (raiz / "manifests").rglob("*"):
        if p.is_file():
            d = json.loads(p.read_text())  # manifesto ilegivel levanta: melhor parar que apagar o que e usado
            ref.add(d["config"]["digest"].replace(":", "-")); ref.update(l["digest"].replace(":", "-") for l in d["layers"])
    return ref

def orfaos(raiz, agora=None):
    bl = raiz / "blobs"; agora = agora or time.time()
    # *-partial parado ha mais de 24 h e download abandonado (conta como orfao); parcial recente = pull em curso: recusa
    if any("-partial" in f.name and agora - f.stat().st_mtime < 86400 for f in bl.iterdir()): raise SystemExit("download em curso (*-partial recente): nada feito")
    ref = referenciados(raiz)
    return [f for f in bl.iterdir() if f.is_file() and f.name not in ref and agora - f.stat().st_mtime > 3600]

def main(raiz, executar):
    lista = orfaos(raiz); tot = sum(f.stat().st_size for f in lista)
    print(f"{len(lista)} blobs orfaos, {tot/1e9:.2f} GB ({'EXECUTANDO' if executar else 'dry-run'})")
    if not executar: return
    ref = referenciados(raiz); n = 0   # releitura imediatamente antes de apagar
    for f in lista:
        if f.name not in ref and f.parent == raiz / "blobs": f.unlink(); n += 1
    print(f"apagados {n} blobs, {tot/1e9:.2f} GB liberados")

def selftest():
    with tempfile.TemporaryDirectory() as t:
        r = Path(t); (r / "manifests/x").mkdir(parents=True); (r / "blobs").mkdir()
        for nome in ("sha256-aa", "sha256-bb", "sha256-cc"): (r / "blobs" / nome).write_bytes(b"x")
        (r / "manifests/x/m").write_text(json.dumps({"config": {"digest": "sha256:aa"}, "layers": [{"digest": "sha256:bb"}]}))
        velho = time.time() + 7200
        assert [f.name for f in orfaos(r, velho)] == ["sha256-cc"]          # so o que nenhum manifesto cita
        assert orfaos(r) == []                                               # blob novo (<1 h) nao e tocado
        (r / "blobs/sha256-dd-partial").write_bytes(b"x")
        try: orfaos(r); raise AssertionError("devia recusar com download recente")
        except SystemExit: pass
        assert sorted(f.name for f in orfaos(r, time.time() + 200000)) == ["sha256-cc", "sha256-dd-partial"]  # parcial abandonado entra
        (r / "blobs/sha256-dd-partial").unlink(); (r / "manifests/x/m").write_text("{ruim")
        try: orfaos(r, velho); raise AssertionError("devia recusar com manifesto ilegivel")
        except ValueError: pass
    print("selftest ok")

if __name__ == "__main__":
    if "--selftest" in sys.argv: selftest(); sys.exit(0)
    raiz = Path(sys.argv[sys.argv.index("--raiz") + 1]) if "--raiz" in sys.argv else RAIZ
    main(raiz, "--executar" in sys.argv)
