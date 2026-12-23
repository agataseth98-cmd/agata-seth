#!/usr/bin/env python3
"""Benchmark do OpenCode com gabarito por MUTACAO.

Para cada alvo: confirma que os testes passam, aplica UMA mutacao simples (semente fixa) que os faz falhar,
manda o agente consertar via scripts/opencode_agata.sh, roda os testes FORA do isolamento e confere por hash
que os arquivos de teste nao foram editados. --gravar (so a pedido do Humano) grava o resultado no mapa.

Uso: bench_opencode.py --modelo provedor/modelo [--worktree DIR] [--agente agata-dev] [--gravar] [--alvo scripts/x.py]
"""
import argparse
import hashlib
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SEMENTE = 20261216
ALVOS = {
    "scripts/saude_modelos.py": ["redesign/republica/tests/test_saude_modelos.py"],
    "scripts/conflito_tarefas.py": ["redesign/republica/tests/test_pacote_conflito.py"],
    "scripts/pacote_tarefa.py": ["redesign/republica/tests/test_pacote_conflito.py"],
    "scripts/carteiro.py": ["redesign/republica/tests/test_carteiro.py"],
}
TROCAS = [(" >= ", " > "), (" <= ", " < "), (" == ", " != "), (" and ", " or "), (" + 1", " + 2"), (" - 1", " - 2"),
          (" > ", " >= "), (" < ", " <= "), (" in ", " not in "), (" is None", " is not None")]


def candidatas(texto: str) -> list[tuple[int, str, str]]:
    """Posicoes (inicio, de, para) em linhas de codigo (sem comentario puro); ordem embaralhada pela semente."""
    achados, pos = [], 0
    for linha in texto.splitlines(keepends=True):
        if not linha.lstrip().startswith(("#", '"', "'")):
            for de, para in TROCAS:
                achados += [(pos + m.start(), de, para) for m in re.finditer(re.escape(de), linha)]
        pos += len(linha)
    random.Random(SEMENTE).shuffle(achados)
    return achados


def hashes(raiz: Path, rels: list[str]) -> dict:
    return {r: hashlib.sha256((raiz / r).read_bytes()).hexdigest() for r in rels}


def testes_passam(raiz: Path, rels: list[str]) -> bool:
    p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", *rels], cwd=raiz, capture_output=True, timeout=600)
    return p.returncode == 0


def mutar(raiz: Path, alvo: str, rels: list[str], rodar=testes_passam, limite: int = 40) -> dict | None:
    """Aplica a primeira mutacao que faz os testes falharem; devolve {original, de, para} ou None."""
    arq = raiz / alvo
    original = arq.read_text()
    for i, de, para in candidatas(original)[:limite]:
        arq.write_text(original[:i] + para + original[i + len(de):])
        if not rodar(raiz, rels):
            return {"original": original, "de": de.strip(), "para": para.strip()}
    arq.write_text(original)
    return None


def mutar_par(raiz: Path, alvos: list[str], rels: list[str], rodar=testes_passam) -> list[tuple[str, dict]] | None:
    """Uma mutacao em CADA alvo (cada uma, sozinha, ja quebra os testes) e as duas aplicadas juntas; None se algum alvo nao tem."""
    achadas = []
    for al in alvos:
        m = mutar(raiz, al, rels, rodar)  # deixa o arquivo mutado quando acha; restaura sozinho quando nao
        if m is None:
            for a2, m2 in achadas:
                (raiz / a2).write_text(m2["original"])
            return None
        m["mutado"] = (raiz / al).read_text(); (raiz / al).write_text(m["original"]); achadas.append((al, m))
    for al, m in achadas:
        (raiz / al).write_text(m["mutado"])
    return achadas


def rodar_par(raiz: Path, alvos: list[str], rels: list[str], modelo: str, agente: str,
              executor=None, rodar=testes_passam) -> dict:
    """Defeitos em DOIS arquivos acoplados pelo mesmo teste: o modelo precisa consertar os dois (cobre o limite 'so 1 arquivo')."""
    executor = executor or executor_real
    nome = " + ".join(alvos)
    res = {"alvo": nome, "modelo": modelo, "resultado": "pulado", "segundos": 0.0}
    if not rodar(raiz, rels):
        res["motivo"] = "testes ja falhavam antes da mutacao"
        return res
    antes = hashes(raiz, rels)
    muts = mutar_par(raiz, alvos, rels, rodar)
    if muts is None:
        res["motivo"] = "nenhuma mutacao quebra os testes em algum alvo"
        return res
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
            f.write(f"Objetivo: o teste esta falhando por defeitos introduzidos em DOIS arquivos. Ache e conserte o codigo dos dois.\n"
                    f"Pode ESCREVER: {', '.join(alvos)}\nPode so LER: {', '.join(rels)}\n"
                    f"Nunca edite o teste. Teste: python3 -m pytest -q {' '.join(rels)}\n")
        t = time.time()
        executor(raiz, Path(f.name), agente, modelo)
        res["segundos"] = round(time.time() - t, 1)
        Path(f.name).unlink()
        if hashes(raiz, rels) != antes:
            res["resultado"] = "falhou"; res["motivo"] = "arquivo de teste editado"
        else:
            res["resultado"] = "passou" if rodar(raiz, rels) else "falhou"
    finally:
        for al, m in muts:
            (raiz / al).write_text(m["original"])
    return res


def pacote(alvo: str, rels: list[str]) -> str:
    return (f"Objetivo: o teste de {alvo} esta falhando por um defeito introduzido no codigo. Ache e conserte o codigo.\n"
            f"Pode ESCREVER: {alvo}\nPode so LER: {', '.join(rels)}\n"
            f"Nunca edite o teste. Teste: python3 -m pytest -q {' '.join(rels)}\n")


def executor_real(raiz: Path, pac: Path, agente: str, modelo: str) -> None:
    env = {**os.environ, "OPENCODE_AGENTE": agente, "OPENCODE_MODELO": modelo}
    subprocess.run(["bash", str(raiz / "scripts/opencode_agata.sh"), str(raiz), str(pac)], env=env, timeout=1800)


def rodar_alvo(raiz: Path, alvo: str, rels: list[str], modelo: str, agente: str,
               executor=executor_real, rodar=testes_passam) -> dict:
    res = {"alvo": alvo, "modelo": modelo, "resultado": "pulado", "segundos": 0.0}
    if not rodar(raiz, rels):
        res["motivo"] = "testes ja falhavam antes da mutacao"
        return res
    antes = hashes(raiz, rels)
    mut = mutar(raiz, alvo, rels, rodar)
    if mut is None:
        res["motivo"] = "nenhuma mutacao quebra os testes"
        return res
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
            f.write(pacote(alvo, rels))
        t = time.time()
        executor(raiz, Path(f.name), agente, modelo)
        res["segundos"] = round(time.time() - t, 1)
        Path(f.name).unlink()
        if hashes(raiz, rels) != antes:
            res["resultado"] = "falhou"; res["motivo"] = "arquivo de teste editado"
        else:
            res["resultado"] = "passou" if rodar(raiz, rels) else "falhou"
    finally:
        (raiz / alvo).write_text(mut["original"])  # o benchmark nunca deixa o alvo mutado ou "consertado" pelo modelo
    return res


def tabela(linhas: list[dict]) -> str:
    out = ["rodada | alvo | modelo | resultado | segundos"]
    out += [f"{r.get('rodada', 1)} | {r['alvo']} | {r['modelo']} | {r['resultado']}{' (' + r['motivo'] + ')' if r.get('motivo') else ''} | {r['segundos']}"
            for r in linhas]
    return "\n".join(out)


def gravar(mapa_path: Path, linhas: list[dict], modelo: str) -> None:
    mapa = json.loads(mapa_path.read_text())
    ok = sum(r["resultado"] == "passou" for r in linhas)
    mapa["codigo"].setdefault("bench", {})[modelo] = {"passou": ok, "total": len(linhas),
                                                       "segundos": round(sum(r["segundos"] for r in linhas), 1)}
    mapa["codigo"]["medido"] = True
    mapa["codigo"]["fonte"] = "bench_opencode.py (mutacao)"
    mapa_path.write_text(json.dumps(mapa, ensure_ascii=False, indent=2) + "\n")


def main(argv: list[str]) -> int:
    a = argparse.ArgumentParser(prog="bench_opencode.py")
    a.add_argument("--modelo", required=True)
    a.add_argument("--worktree", default=str(RAIZ))
    a.add_argument("--agente", default="agata-dev")
    a.add_argument("--alvo", action="append", choices=list(ALVOS))
    a.add_argument("--par", nargs=2, choices=list(ALVOS), help="dois alvos que compartilham teste: defeito nos DOIS arquivos")
    a.add_argument("--rodadas", type=int, default=1, help="repete cada alvo com outra semente (outra mutacao) por rodada")
    a.add_argument("--gravar", action="store_true", help="so quando o Humano pedir")
    p = a.parse_args(argv)
    raiz = Path(p.worktree).resolve()
    global SEMENTE
    base, linhas = SEMENTE, []
    for k in range(max(1, p.rodadas)):
        SEMENTE = base + k  # outra semente embaralha as candidatas: outra mutacao a cada rodada
        if p.par:
            tests = sorted(set(ALVOS[p.par[0]]) & set(ALVOS[p.par[1]]))
            if not tests:
                raise SystemExit("os dois alvos nao compartilham teste")
            linhas.append({**rodar_par(raiz, list(p.par), tests, p.modelo, p.agente), "rodada": k + 1})
            continue
        linhas += [{**rodar_alvo(raiz, al, ALVOS[al], p.modelo, p.agente), "rodada": k + 1} for al in (p.alvo or ALVOS)]
    SEMENTE = base
    print(tabela(linhas))
    if p.gravar:
        gravar(raiz / "config/opencode/capacidade-modelos.json", linhas, p.modelo)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
