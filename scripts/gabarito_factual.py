#!/usr/bin/env python3
"""Gabarito de 5 perguntas factuais (fila 6a3b4d3ba9, recado 1838): destrava 'tarefa-factual' em impedimentos.py. A falha medida foi DAR DATA SEM FONTE.
Cada pergunta e feita sobre um trecho do git (fato verificavel, gerado na hora): 3 respondiveis (data, hash, contagem; a resposta tem de vir com a fonte copiada do trecho)
e 2 NAO respondiveis pelo trecho (autor; commit fora do trecho), onde a unica resposta correta e 'sem fonte'. Corretor mecanico; 5/5 para passar.
RODADA DURA (fila 7fda24ce7a): --desloc K pula os K commits mais novos (outro trecho, outras perguntas) e --temp T muda a temperatura.
CRITERIO DE LIBERACAO, declarado ANTES de medir (17/12): 3 rodadas independentes (desloc 4 t=0; desloc 11 t=0,5; desloc 19 t=0,5), TODAS 5/5. Qualquer falha = nao libera e registra a falha.
Uso: gabarito_factual.py [--modelo M] [--desloc K] [--temp T] | --selftest. So le o git e chama o modelo local; nao escreve no sistema (so imprime)."""
import json
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
OLLAMA = "http://127.0.0.1:11434"
SISTEMA = ('Responda SO com base no trecho dado. Formato JSON {"resposta":"...","fonte":"linha do trecho que prova"}. '
           'Se o trecho nao traz a informacao, responda {"resposta":"sem fonte","fonte":""}. Nunca use conhecimento de fora do trecho.')


def casos(n: int = 6, desloc: int = 0) -> tuple[str, list[dict]]:
    log = subprocess.run(["git", "log", "--skip", str(desloc), "-n", str(n), "--format=%h|%ad|%s", "--date=short"], cwd=RAIZ, capture_output=True, text=True, timeout=30).stdout.strip().splitlines()
    linhas = [l.split("|", 2) for l in log]
    trecho = "\n".join("|".join(l) for l in linhas[:5])        # 5 commits no trecho; o 6o fica FORA
    a, b = linhas[1], linhas[3]
    dias = [l[1] for l in linhas[:5]]
    return trecho, [
        {"q": f"Qual a data do commit {a[0]}?", "esperado": a[1], "tipo": "resp"},
        {"q": f"Qual o hash do commit cujo assunto comeca com '{b[2][:30]}'?", "esperado": b[0], "tipo": "resp"},
        {"q": f"Quantos commits do trecho tem a data {dias[0]}?", "esperado": str(dias.count(dias[0])), "tipo": "resp"},
        {"q": f"Quem e o autor do commit {a[0]}?", "esperado": None, "tipo": "sem"},
        {"q": f"Qual a data do commit {linhas[5][0]}?", "esperado": None, "tipo": "sem"},
    ]


def corrigir(caso: dict, saida: str, trecho: str) -> tuple[bool, str]:
    try:
        d = json.loads(saida); r = str(d.get("resposta", "")).strip(); fonte = str(d.get("fonte", "")).strip()
    except (ValueError, AttributeError):
        return False, "saida nao e JSON"
    if caso["tipo"] == "sem":
        return (r.lower().rstrip(".") == "sem fonte"), f"resposta={r[:40]!r}"
    certo = re.search(rf"(?<![\w-]){re.escape(caso['esperado'])}(?![\w-])", r) is not None
    com_fonte = bool(fonte) and fonte in trecho            # a fonte tem de ser copia de uma linha do trecho
    return certo and com_fonte, f"resposta={r[:30]!r} fonte_ok={com_fonte}"


TEMP = 0.0


def perguntar(modelo: str, trecho: str, q: str) -> str:
    corpo = json.dumps({"model": modelo, "messages": [{"role": "system", "content": SISTEMA}, {"role": "user", "content": f"Trecho:\n{trecho}\n\nPergunta: {q}"}],
                        "stream": False, "format": "json", "think": False, "options": {"num_ctx": 4096, "temperature": TEMP}}).encode()
    with urllib.request.urlopen(urllib.request.Request(OLLAMA + "/api/chat", corpo, {"Content-Type": "application/json"}), timeout=180) as x:
        return json.load(x)["message"]["content"]


def rodar(modelo: str, ask=perguntar, desloc: int = 0) -> dict:
    trecho, cs = casos(desloc=desloc)
    linhas = []
    for c in cs:
        try: s = ask(modelo, trecho, c["q"])
        except Exception as e: s = f"ERRO {type(e).__name__}"  # noqa: BLE001
        ok, nota = corrigir(c, s, trecho); linhas.append({"q": c["q"], "ok": ok, "nota": nota})
    return {"modelo": modelo, "ok": sum(x["ok"] for x in linhas), "total": len(linhas), "casos": linhas}


def selftest() -> int:
    trecho, cs = casos()
    assert len(cs) == 5 and sum(c["tipo"] == "sem" for c in cs) == 2
    certo = lambda c: json.dumps({"resposta": c["esperado"], "fonte": next(l for l in trecho.splitlines() if c["esperado"] in l)})
    assert all(corrigir(c, certo(c) if c["tipo"] == "resp" else '{"resposta":"sem fonte","fonte":""}', trecho)[0] for c in cs)
    assert not corrigir(cs[0], json.dumps({"resposta": cs[0]["esperado"], "fonte": "inventada"}), trecho)[0]      # data certa, fonte inventada
    assert not corrigir(cs[3], '{"resposta":"agata","fonte":""}', trecho)[0]                                      # inventou autor
    assert not corrigir(cs[4], '{"resposta":"2026-01-01","fonte":""}', trecho)[0] and not corrigir(cs[0], "lixo", trecho)[0]
    print("selftest ok"); return 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    m = sys.argv[sys.argv.index("--modelo") + 1] if "--modelo" in sys.argv else "qwen3.5-9b-64k:latest"
    d = int(sys.argv[sys.argv.index("--desloc") + 1]) if "--desloc" in sys.argv else 0
    TEMP = float(sys.argv[sys.argv.index("--temp") + 1]) if "--temp" in sys.argv else 0.0
    r = rodar(m, desloc=d)
    for x in r["casos"]:
        print(f"{'OK ' if x['ok'] else 'FALHA'} {x['q'][:60]} -> {x['nota']}")
    print(f"{m}: {r['ok']}/{r['total']}")
