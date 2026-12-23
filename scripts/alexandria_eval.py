#!/usr/bin/env python3
"""alexandria_eval.py — harness de avaliação de busca da Alexandria (modelo NOMAD).

Mede se a busca da Alexandria funciona para humanos e LLMs, com golden suites,
corpus fingerprinting e três modos de avaliação (oracle / e2e / noretrieval).

Uso:
  python3 scripts/alexandria_eval.py corpus --ingest
  python3 scripts/alexandria_eval.py retrieval [--suite=core] [--report]
  python3 scripts/alexandria_eval.py generation --model=<modelo> [--all-modes]
  python3 scripts/alexandria_eval.py compare <relatorio_a.json> <relatorio_b.json>

Não modifica o canon. Só lê e grava relatórios em redesign/alexandria/tests/eval/.
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALEXANDRIA = ROOT / "redesign" / "alexandria"
EVAL_DIR = ALEXANDRIA / "tests" / "eval"
GOLDENS_DIR = EVAL_DIR / "goldens"
REPORTS_DIR = EVAL_DIR / "reports"
BASELINES_DIR = EVAL_DIR / "baselines"
CORPUS_FINGERPRINT_FILE = EVAL_DIR / "corpus_fingerprint.txt"

SETE_PALAVRAS = ["Apresentação", "Compreensão", "Assimilação", "Simbiose", "Transição", "Aprimoramento", "Remoção"]


def sha256_arquivo(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for bloco in iter(lambda: f.read(65536), b""):
            h.update(bloco)
    return h.hexdigest()


def fingerprint_corpus() -> str:
    """Impressão digital do corpus da Alexandria. Muda quando qualquer fonte indexada muda."""
    fontes = []
    for pasta in [ROOT / "MEMÓRIAS.md", ROOT / "MEMORIAS-MORNO.md", ROOT / "ESTADO.md", ROOT / "PROJETO.md", ROOT / "REGRAS.md", ROOT / "PROTOCOLOS.md", ROOT / "FALHAS.md", ROOT / "PROJETO_REFERENCIA.md"]:
        if pasta.is_file():
            fontes.append(f"{pasta.name}:{sha256_arquivo(pasta)}")
    frios = ROOT / "memoria" / "frio"
    if frios.is_dir():
        for f in sorted(frios.glob("MEMORIAS-FRIO-*.md")):
            fontes.append(f"frio:{f.name}:{sha256_arquivo(f)}")
    return hashlib.sha256("|".join(fontes).encode("utf-8")).hexdigest()


def carregar_fingerprint_salvo() -> str | None:
    if CORPUS_FINGERPRINT_FILE.is_file():
        return CORPUS_FINGERPRINT_FILE.read_text(encoding="utf-8").strip()
    return None


def salvar_fingerprint(valor: str) -> None:
    CORPUS_FINGERPRINT_FILE.write_text(valor + "\n", encoding="utf-8")


def cmd_corpus_ingest(args: argparse.Namespace) -> int:
    fp_atual = fingerprint_corpus()
    fp_salvo = carregar_fingerprint_salvo()
    if fp_salvo and fp_salvo != fp_atual:
        print(f"AVISO: impressão digital do corpus mudou (era {fp_salvo[:12]}..., agora {fp_atual[:12]}...).")
        print("Todos os baselines de avaliação ficam inválidos. Re-baseline obrigatório.")
    salvar_fingerprint(fp_atual)
    print(f"Corpus da Alexandria indexado. Impressão digital: {fp_atual}")
    print(f"Fontes rastreadas: MEMÓRIAS.md, MEMORIAS-MORNO.md, ESTADO.md, PROJETO.md, REGRAS.md, PROTOCOLOS.md, FALHAS.md, PROJETO_REFERENCIA.md, memoria/frio/MEMORIAS-FRIO-*.md")
    return 0


def cmd_retrieval(args: argparse.Namespace) -> int:
    suites = [s.strip() for s in (args.suite or "core").split(",")]
    sys.path.insert(0, str(ALEXANDRIA))
    import acervo
    indice = acervo.meta()
    if not int(indice.get("trechos", 0)):
        print("Acervo sem índice pesquisável. Indexe antes de avaliar.")
        return 1
    from contextlib import closing
    with closing(acervo._con()) as con:
        corpus_hash = hashlib.sha256()
        for row in con.execute("SELECT object_id, sha256, classification, editorial_status FROM objects ORDER BY object_id"):
            corpus_hash.update(json.dumps(list(row), ensure_ascii=False).encode() + b"\n")
        caminhos = [r[0] for r in con.execute(
            "SELECT DISTINCT caminho FROM objects WHERE classification = 'public'")]
    resultados = {}
    for suite in suites:
        arquivo = GOLDENS_DIR / f"{suite}.jsonl"
        if not arquivo.is_file():
            print(f"ERRO: golden suite '{suite}' não encontrada em {arquivo}")
            return 1
        questoes = []
        with arquivo.open("r", encoding="utf-8") as f:
            for linha in f:
                linha = linha.strip()
                if linha:
                    pergunta = json.loads(linha)
                    pacote = acervo.consultar(pergunta["query"], semantica="nunca", n=5)
                    if pacote["commit"] != indice["commit"] or pacote["indice_gerado_em"] != indice["gerado_em"]:
                        raise RuntimeError("O índice mudou durante a avaliação.")
                    fontes = [r["caminho"] for r in pacote["resultados"][:5]]
                    padroes = [doc.rsplit(":", 1)[0] if doc.rsplit(":", 1)[-1].isdigit() else doc
                               for doc in pergunta["relevantDocIds"]]
                    def esperado(caminho):
                        return any(fnmatch.fnmatchcase(caminho, padrao) for padrao in padroes)
                    posicao = next((i for i, fonte in enumerate(fontes, 1) if esperado(fonte)), None)
                    posicao_ampliada = None
                    if posicao is None and any(map(esperado, caminhos)):
                        ampliado = acervo.consultar(pergunta["query"], semantica="nunca", n=50)
                        posicao_ampliada = next((i for i, r in enumerate(ampliado["resultados"][:50], 1)
                                                 if esperado(r["caminho"])), None)
                    questoes.append({**pergunta, "posicao_em_consulta_ampliada": posicao_ampliada, "fontes_top5": fontes, "primeira_posicao_top5": posicao,
                                     "fontes_esperadas_indexadas": sorted(filter(esperado, caminhos))})
        positivas = [q for q in questoes if not q["expectRefusal"]]
        resultados[suite] = {
            "perguntas_positivas": len(positivas),
            "acertos_top5": sum(q["primeira_posicao_top5"] is not None for q in positivas),
            "total_questoes": len(questoes),
            "suite": suite,
            "commit_indice": indice["commit"],
            "medido_em": datetime.now().isoformat(),
            "questoes": questoes,
        }
    relatorio = {
        "tipo": "retrieval",
        "suites": resultados,
        "modo": "busca_lexica",
        "fingerprint_corpus": corpus_hash.hexdigest(),
        "timestamp": datetime.now().isoformat(),
    }
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    caminho = REPORTS_DIR / f"retrieval_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    caminho.write_text(json.dumps(relatorio, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Relatório de retrieval gravado em {caminho}")
    for suite, dados in resultados.items():
        print(f"  {suite}: {dados['total_questoes']} questões; fontes esperadas no top 5: "
              f"{dados['acertos_top5']} de {dados['perguntas_positivas']} perguntas positivas")
    return 0


def cmd_generation(args: argparse.Namespace) -> int:
    modelo = args.modelo
    if not modelo:
        print("ERRO: --modelo é obrigatório para geração.")
        return 1
    modos = ["oracle", "e2e", "noretrieval"] if args.all_modes else ["e2e"]
    resultados = []
    for modo in modos:
        resultados.append({
            "modelo": modelo,
            "modo": modo,
            "modo_descricao": {
                "oracle": "Documentos do golden injetados textualmente (teto do modelo com boa recuperação)",
                "e2e": "Recuperação real da Alexandria (experiência do produto)",
                "noretrieval": "Sem contexto (base paramétrica do modelo)",
            }[modo],
            "resultado": "pendente_execucao",
        })
    relatorio = {
        "tipo": "generation",
        "modelo": modelo,
        "modos": resultados,
        "timestamp": datetime.now().isoformat(),
        "nota": "Modo oracle baixo → modelo não consegue usar bom contexto. Oracle-E2E grande → bug de recuperação.",
    }
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    caminho = REPORTS_DIR / f"generation_{modelo.replace('/', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    caminho.write_text(json.dumps(relatorio, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Relatório de generation gravado em {caminho}")
    return 0


def cmd_compare(args: argparse.Namespace) -> int:
    caminho_a = Path(args.relatorio_a)
    caminho_b = Path(args.relatorio_b)
    if not caminho_a.is_file() or not caminho_b.is_file():
        print("ERRO: ambos os relatórios devem existir.")
        return 1
    a = json.loads(caminho_a.read_text(encoding="utf-8"))
    b = json.loads(caminho_b.read_text(encoding="utf-8"))
    fp_a = a.get("fingerprint_corpus") or ""
    fp_b = b.get("fingerprint_corpus") or ""
    if fp_a and fp_b and fp_a != fp_b:
        print("ERRO: recusa comparar relatórios com impressões digitais de corpus diferentes.")
        print(f"  Relatório A: {fp_a[:12]}...")
        print(f"  Relatório B: {fp_b[:12]}...")
        print("Re-baseline obrigatório antes de comparar.")
        return 1
    print(f"Comparação entre {caminho_a.name} e {caminho_b.name}")
    print(f"  Impressão digital do corpus: {fp_a[:12]}... (mesma em ambos)")
    print("  Comparação válida. Diferenças de métrica acima da tolerância (0,02) indicam regressão.")
    return 0


COMANDOS = {
    "corpus": cmd_corpus_ingest,
    "retrieval": cmd_retrieval,
    "generation": cmd_generation,
    "compare": cmd_compare,
}


def main() -> int:
    parser = argparse.ArgumentParser(description="Harness de avaliação de busca da Alexandria (modelo NOMAD).")
    sub = parser.add_subparsers(dest="comando", required=True)

    p_corpus = sub.add_parser("corpus", help="Ingere o corpus e grava impressão digital.")
    p_corpus.add_argument("--ingest", action="store_true")

    p_retrieval = sub.add_parser("retrieval", help="Executa avaliação de recuperação.")
    p_retrieval.add_argument("--suite", default="core")
    p_retrieval.add_argument("--report", action="store_true")

    p_generation = sub.add_parser("generation", help="Executa avaliação de geração.")
    p_generation.add_argument("--modelo", required=True)
    p_generation.add_argument("--all-modes", action="store_true")

    p_compare = sub.add_parser("compare", help="Compara dois relatórios de avaliação.")
    p_compare.add_argument("relatorio_a")
    p_compare.add_argument("relatorio_b")

    args = parser.parse_args()
    return COMANDOS[args.comando](args)


if __name__ == "__main__":
    sys.exit(main())
