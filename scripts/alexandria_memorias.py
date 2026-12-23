#!/usr/bin/env python3
"""Sincroniza e confere as memórias compartilhadas na Alexandria local."""
import argparse
import json
from contextlib import closing
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "redesign/alexandria"))
import acervo
import memorias_comuns


def conferir():
    meta = acervo.meta()
    raiz = Path(meta["raiz"])
    fontes = [raiz / "MEMÓRIAS.md", raiz / "MEMORIAS-MORNO.md", *sorted((raiz / "memoria/frio").glob("MEMORIAS-FRIO-*.md")),
              raiz / "SETH-DIARIO.md", *sorted((raiz / "historia").rglob("*.md"))]
    if len(fontes) < 4:
        raise ValueError("inventário de fontes incompleto")
    subprocess.run(["bash", "scripts/selar.sh", "--check"], cwd=raiz, check=True, stdout=subprocess.DEVNULL)
    entradas = 0
    with closing(acervo._con()) as con:
        for fonte in fontes:
            rel = fonte.relative_to(raiz).as_posix()
            texto = fonte.read_text()
            linhas = list(con.execute("SELECT t.texto FROM trechos t JOIN objects o USING(object_id) "
                                      "WHERE o.caminho=? ORDER BY t.linha,t.rowid", (rel,)))
            esperado = "".join(l for l in texto.splitlines() if l.strip())
            obtido = "".join(l for r in linhas for l in r[0].splitlines() if l.strip())
            if obtido != esperado:
                raise ValueError("Cobertura de texto diverge em " + rel)
            if rel in ("MEMÓRIAS.md", "MEMORIAS-MORNO.md") or rel.startswith("memoria/frio/"):
                entradas += con.execute("SELECT COUNT(*) FROM objects WHERE caminho=? AND tipo='entrada'", (rel,)).fetchone()[0]
        conselho = dict(con.execute("SELECT caminho,v_identidade FROM objects WHERE origem='conselho' AND classification='project'"))
        registros = memorias_comuns.cache_conselho.ler(0)
        for r in registros:
            if conselho.get(f"cache-conselho/{r['n']}") != "cache:" + r["h"]:
                raise ValueError("cache mudou ou falta registro; sincronize novamente")
        if len(conselho) != len(registros):
            raise ValueError("quantidade de registros diverge")
    return dict(commit=meta["commit"], fontes_de_arquivo=len(fontes), entradas_numeradas=entradas,
                registros_conselho=len(conselho), trechos_do_indice=int(meta["trechos"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sincronizar", action="store_true")
    args = parser.parse_args()
    if args.sincronizar:
        acervo.cache().mkdir(parents=True, exist_ok=True)
        (acervo.cache() / "incluir-memoria-conselho").touch()
        acervo.indexar(acervo.snapshot("HEAD", ROOT))
    print(json.dumps(conferir(), ensure_ascii=False))


if __name__ == "__main__":
    main()
