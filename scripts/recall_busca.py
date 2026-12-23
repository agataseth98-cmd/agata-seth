#!/usr/bin/env python3
"""Recall da busca do sistema (fila cd93b6f88f; recado 2118): 20 perguntas com resposta conhecida (a ENTRADA de MEMORIAS de onde saiu a pergunta) contra
(a) busca por sentido (busca_semantica.py, embedding local) e (b) grep ponderado por idf sobre as entradas (o lexico do acervo indexa arquivos, nao entradas). Metrica: acerto@1 e acerto@5 pela entrada.
Perguntas: amostra fixa (semente 17) de entradas do vault com texto de 600 a 4500 chars (a pergunta usa os primeiros 1800), uma por intervalo de numero; a pergunta e escrita por um modelo local
(qwen3.5-9b) PARAFRASEANDO, sem copiar titulo; guardada em ~/.local/share/agata/recall/perguntas.json para rodar de novo igual. Vies declarado: o modelo
que escreve a pergunta le a entrada, entao ha vazamento de vocabulario; medimos a sobreposicao com o titulo. So leitura do vault; nao altera indice.
Uso: recall_busca.py gerar | medir | reais | juiz | rotulado [N] | --selftest"""
import json
import os
import random
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
VAULT = RAIZ / "memoria/obsidian/entradas"
PASTA = Path(os.environ.get("AGATA_RECALL", Path.home() / ".local/share/agata/recall"))
OLLAMA = "http://127.0.0.1:11434"


def amostra(n: int = 20, semente: int = 17) -> list[Path]:
    arqs = sorted(VAULT.glob("*.md"))
    tam = len(arqs) // n; rnd = random.Random(semente); out = []
    for i in range(n):
        faixa = arqs[i * tam:(i + 1) * tam]; rnd.shuffle(faixa)
        for a in faixa:
            if 600 <= len(a.read_text(encoding="utf-8")) <= 4500:
                out.append(a); break
    return out


def corpo(a: Path) -> tuple[int, str, str]:
    t = a.read_text(encoding="utf-8"); m = re.search(r"^entrada: (\d+)", t, re.M); ti = re.search(r'^titulo: "(.*)"$', t, re.M)
    return int(m.group(1)), (ti.group(1) if ti else ""), t.split("---", 2)[-1].strip()


def sobreposicao(pergunta: str, titulo: str) -> float:
    pal = lambda s: {w for w in re.findall(r"[a-záéíóúâêôãõç]{6,}", s.lower())}
    p = pal(pergunta); return len(p & pal(titulo)) / len(p) if p else 0.0


def escrever(texto: str) -> str:
    corpo_ = json.dumps({"model": "qwen3.5-9b-64k:latest", "messages": [{"role": "user", "content":
        "Leia a entrada de um diario tecnico e escreva UMA pergunta curta, em portugues comum, cuja resposta esteja nela. PARAFRASEIE: nao copie o titulo, "
        "nem nomes de arquivo, nem numeros, nem termos raros. Responda so JSON {\"pergunta\":\"...\"}.\n\nEntrada:\n" + texto[:1800]}],
        "stream": False, "format": "json", "think": False, "options": {"num_ctx": 4096, "temperature": 0}}).encode()
    with urllib.request.urlopen(urllib.request.Request(OLLAMA + "/api/chat", corpo_, {"Content-Type": "application/json"}), timeout=120) as x:
        return json.loads(json.load(x)["message"]["content"])["pergunta"]


def semantica(q: str, n: int = 5) -> list[int]:
    r = subprocess.run([sys.executable, str(RAIZ / "scripts/busca_semantica.py"), "--json", "-n", str(n), q], capture_output=True, text=True, timeout=90).stdout
    ini = r.find("[")
    return [x["num"] for x in json.loads(r[ini:]) if isinstance(x.get("num"), int)] if ini >= 0 else []


_IDX: dict = {}


def lexica(q: str, n: int = 5) -> list[int]:
    """Linha de base lexical: grep ponderado (idf) sobre as ENTRADAS do vault. O acervo.consultar lexico indexa arquivos do repositorio, nao entradas
    de MEMORIAS, entao nao serve de base para este teste (medido: devolve arquivos, campo 'entrada' vazio)."""
    import math
    pal = lambda t: set(re.findall(r"[a-záéíóúâêôãõç]{4,}", t.lower()))
    if not _IDX:
        for a in VAULT.glob("*.md"):
            num, _, texto = corpo(a); _IDX[num] = pal(texto)
        df: dict = {}
        for ws in _IDX.values():
            for w in ws: df[w] = df.get(w, 0) + 1
        _IDX["_idf"] = {w: math.log(len(_IDX) / c) for w, c in df.items()}
    idf = _IDX["_idf"]; qs = pal(q)
    pont = sorted(((sum(idf.get(w, 0) for w in qs & ws), num) for num, ws in _IDX.items() if num != "_idf"), reverse=True)
    return [num for sc, num in pont[:n] if sc > 0]


def acerto(esperado: int, lista: list[int]) -> tuple[bool, bool]:
    return (bool(lista) and lista[0] == esperado), esperado in lista[:5]


def gerar() -> Path:
    PASTA.mkdir(parents=True, exist_ok=True); qs = []
    for a in amostra():
        num, titulo, texto = corpo(a); q = escrever(texto)
        qs.append({"entrada": num, "pergunta": q, "sobreposicao_titulo": round(sobreposicao(q, titulo), 2)})
    (PASTA / "perguntas.json").write_text(json.dumps(qs, ensure_ascii=False, indent=1)); return PASTA / "perguntas.json"


def medir() -> dict:
    qs = json.loads((PASTA / "perguntas.json").read_text()); res = {"semantica": [0, 0], "lexica": [0, 0], "n": len(qs), "falhas_sem": [], "falhas_lex": []}
    for q in qs:
        for nome, f in (("semantica", semantica), ("lexica", lexica)):
            a1, a5 = acerto(q["entrada"], f(q["pergunta"]))
            res[nome][0] += a1; res[nome][1] += a5
            if not a5: res["falhas_sem" if nome == "semantica" else "falhas_lex"].append(q["entrada"])
    res["uniao@5"] = res["n"] - len(set(res["falhas_sem"]) & set(res["falhas_lex"]))   # acerto se QUALQUER das duas acha: o que um hibrido ganharia
    res["sobreposicao_media"] = round(sum(q["sobreposicao_titulo"] for q in qs) / len(qs), 2)
    return res


def reais(n: int = 40) -> list[dict]:
    """Perguntas REAIS do Humano a Seth (registro_pedidos, ja redigidas), >=40 chars, nao continuacao, cuja resposta cita entradas '(NNN)' fora do
    cabecalho. Esperado = qualquer entrada citada (PROXIMA DA VERDADE, nao a verdade: a Seth buscou pelo caminho dela, entao ha vies a favor do que ela
    acha; entrada inexistente no vault e descartada). RESULTADO 17/12: PROXY INVALIDO (1/40 uniao@5): as entradas citadas sao as de doutrina que a Seth
    cita em quase toda resposta (690, 849, 716...), nao a resposta do assunto perguntado; 37 de 40 tem 1 so citada. Nao usar sem rotulo humano. Amostra fixa: a cada k-esima. Nenhum texto sai deste script, so contagens."""
    import glob
    vault = {corpo(a)[0] for a in VAULT.glob("*.md")}; qs = []
    for f in sorted(glob.glob(os.path.expanduser("~/.local/share/agata/pedidos/*.jsonl"))):
        for l in open(f):
            try: d = json.loads(l)
            except ValueError: continue
            p = d.get("pergunta", ""); c = {int(x) for x in re.findall(r"\((\d{2,4})\)", d.get("resposta", "").split("\n", 1)[-1])} & vault
            if len(p) >= 40 and not d.get("continuacao") and c: qs.append({"pergunta": p[:400], "esperado": sorted(c)})
    k = max(1, len(qs) // n); return qs[::k][:n]


def medir_reais() -> dict:
    qs = reais(); r = {"n": len(qs), "semantica@5": 0, "lexica@5": 0, "uniao@5": 0}
    for q in qs:
        a = bool(set(semantica(q["pergunta"])) & set(q["esperado"])); b = bool(set(lexica(q["pergunta"])) & set(q["esperado"]))
        r["semantica@5"] += a; r["lexica@5"] += b; r["uniao@5"] += a or b
    return r


JUIZ = "qwen3-30b-a3b-64k:latest"
_TXT: dict = {}


def _entrada_txt(num: int) -> str:
    if not _TXT:
        for a in VAULT.glob("*.md"):
            n, t, c = corpo(a); _TXT[n] = f"({n}) {t}\n{c}"[:700]
    return _TXT.get(num, "")


def julgar(pergunta: str, cands: list[int], ask=None) -> list[int]:
    """SEGUNDO LEITOR independente (autorizado pelo Humano via Seth, recado 2160): modelo local diferente do que gerou as perguntas (qwen3.5-9b) escolhe,
    entre as candidatas, as que RESPONDEM a pergunta (ou nenhuma). Pool = uniao do top-8 das duas buscas: so ve o que as buscas trazem (vies declarado)."""
    blocos = "\n\n".join(f"[{n}] {_entrada_txt(n)}" for n in cands)
    prompt = ("Pergunta: " + pergunta + "\n\nEntradas candidatas de um diario tecnico:\n" + blocos +
              "\n\nQuais entradas RESPONDEM a pergunta (nao basta citar o assunto)? Responda so JSON {\"entradas\":[numeros]} ou {\"entradas\":[]} se nenhuma.")
    corpo_ = json.dumps({"model": JUIZ, "messages": [{"role": "user", "content": prompt}], "stream": False, "format": "json", "think": False,
                         "options": {"num_ctx": 8192, "temperature": 0}}).encode()
    try:
        if ask: out = ask(prompt)
        else:
            with urllib.request.urlopen(urllib.request.Request(OLLAMA + "/api/chat", corpo_, {"Content-Type": "application/json"}), timeout=180) as x:
                out = json.load(x)["message"]["content"]
        return [int(n) for n in json.loads(out).get("entradas", []) if int(n) in cands]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def pool(q: str) -> tuple[list[int], list[int], list[int]]:
    sem, lex = semantica(q, 8), lexica(q, 8); return sem, lex, list(dict.fromkeys(sem + lex))


def calibrar_juiz() -> dict:
    """Confere o juiz nas 20 perguntas de resposta CONHECIDA: com a verdadeira no pool, ele a escolhe? sem ela, diz nenhuma?"""
    qs = json.loads((PASTA / "perguntas.json").read_text()); r = {"verdade_no_pool": 0, "escolheu_verdade": 0, "extras": 0, "sem_verdade": 0, "disse_nenhuma": 0}
    for q in qs:
        _, _, pl = pool(q["pergunta"]); j = julgar(q["pergunta"], pl)
        if q["entrada"] in pl:
            r["verdade_no_pool"] += 1; r["escolheu_verdade"] += q["entrada"] in j; r["extras"] += len([x for x in j if x != q["entrada"]])
        else:
            r["sem_verdade"] += 1; r["disse_nenhuma"] += not j
    return r


def medir_rotulado(n: int = 60) -> dict:
    import glob
    qs = []
    for f in sorted(glob.glob(os.path.expanduser("~/.local/share/agata/pedidos/*.jsonl"))):
        for l in open(f):
            try: d = json.loads(l)
            except ValueError: continue
            p = d.get("pergunta", "")
            if len(p) >= 40 and not d.get("continuacao"): qs.append(p[:400])
    k = max(1, len(qs) // n); qs = qs[::k][:n]
    r = {"perguntas": len(qs), "com_rotulo": 0, "semantica@5": 0, "lexica@5": 0, "uniao@5": 0, "semantica@1": 0, "lexica@1": 0}
    for q in qs:
        sem, lex, pl = pool(q); j = set(julgar(q, pl))
        if not j: continue
        r["com_rotulo"] += 1
        a5, b5 = bool(set(sem[:5]) & j), bool(set(lex[:5]) & j)
        r["semantica@5"] += a5; r["lexica@5"] += b5; r["uniao@5"] += a5 or b5
        r["semantica@1"] += bool(sem[:1]) and sem[0] in j; r["lexica@1"] += bool(lex[:1]) and lex[0] in j
    return r


def selftest() -> int:
    assert julgar("q", [1, 2, 3], ask=lambda p: '{"entradas":[2,9]}') == [2] and julgar("q", [1], ask=lambda p: "lixo") == []
    assert acerto(5, [5, 1, 2]) == (True, True) and acerto(5, [1, 5]) == (False, True) and acerto(5, [1, 2]) == (False, False) and acerto(5, []) == (False, False)
    assert sobreposicao("qual a politica de assinatura", "politica de assinatura mudou") > 0.5 and sobreposicao("", "x") == 0.0
    assert len(amostra()) == 20 and amostra() == amostra()      # fixa
    assert len(reais()) <= 40 and all(q["esperado"] for q in reais())
    print("selftest ok"); return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--selftest"]: sys.exit(selftest())
    if a[:1] == ["gerar"]: print(gerar()); sys.exit(0)
    if a[:1] == ["juiz"]: print(json.dumps(calibrar_juiz())); sys.exit(0)
    if a[:1] == ["rotulado"]: print(json.dumps(medir_rotulado(int(a[1]) if len(a) > 1 else 60))); sys.exit(0)
    if a[:1] == ["reais"]: print(json.dumps(medir_reais())); sys.exit(0)
    if a[:1] == ["medir"]: print(json.dumps(medir(), ensure_ascii=False)); sys.exit(0)
    print(__doc__); sys.exit(2)
