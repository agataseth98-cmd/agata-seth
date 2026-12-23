#!/usr/bin/env python3
"""Cria a memória VAZIA de uma instalação nova do Agata (a real é só local, fora do GitHub).
Nunca sobrescreve o que já existe. Uso: memoria_vazia.py [--raiz DIR] | --selftest"""
import sys, tempfile
from pathlib import Path

CABECALHO = ("# MEMÓRIAS.md — Sistema Agata\n\n**Arquivo de história, append-only: nada se apaga nem se edita, só se acrescenta.**\n"
             "Instalação nova: comece vazia. Entrada nova entra logo abaixo do marcador, a mais recente primeiro.\n\n---\n\n")
MARCADOR = "<!-- ENTRADAS-NOVAS:AQUI -- não editar esta linha à mão; ancora o controle P-5 em scripts/perimetro.sh -->\n"
ARQUIVOS = {
    "MEMÓRIAS.md": CABECALHO + MARCADOR,
    "MEMORIAS-MORNO.md": "# MEMORIAS-MORNO.md — vazio\n",
    "INDICE_MEMORIAS.md": "# Índice de memórias — vazio\n",
    "INDICE_MEMORIAS_PALAVRAS-CHAVE.md": "# Índice por palavra-chave — vazio\n",
    "SELOS.txt": "",
    "extras/memoria-semanal/.gitkeep": "",
    "memoria/frio/.gitkeep": "",
}


def criar(raiz: Path) -> list[str]:
    feitos = []
    for rel, txt in ARQUIVOS.items():
        p = raiz / rel
        if not p.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(txt, encoding="utf-8")
            feitos.append(rel)
    return feitos


def main(a: list[str]) -> int:
    if "--selftest" in a:
        with tempfile.TemporaryDirectory() as d:
            r = Path(d); assert len(criar(r)) == len(ARQUIVOS)
            (r / "MEMÓRIAS.md").write_text("real", encoding="utf-8")
            assert criar(r) == [] and (r / "MEMÓRIAS.md").read_text() == "real"
            assert "ENTRADAS-NOVAS:AQUI" in ARQUIVOS["MEMÓRIAS.md"]
        print("selftest ok"); return 0
    raiz = Path(a[a.index("--raiz") + 1]) if "--raiz" in a else Path(__file__).resolve().parent.parent
    f = criar(raiz); print(f"memória vazia: {len(f)} criado(s)" + (": " + ", ".join(f) if f else "")); return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
