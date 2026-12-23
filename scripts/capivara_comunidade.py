#!/usr/bin/env python3
"""Capivara — camada `comunidade`: medidas INDEPENDENTES de leaderboards (Artificial Analysis, LMArena, SWE-bench, BFCL...)
viram uma nota 0-1 por tipo de tarefa, usada como PRIOR da escolha por capacidade (sombra_capacidade.com_comunidade).
A medida própria (benchmark da Máquina, uso real incorporado por capivara_capacidades.py --incorporar-uso) sempre vence.

Entrada: config/capivara/comunidade-bruto.jsonl, uma linha por medida:
  {"modelo","metrica","valor","escala","fonte_url","data","aberta","independente"}
Só entra linha com aberta=true E independente=true (número do fabricante ou de resumo de busca não vira nota).
Saída: config/capivara/comunidade.json (modelo do registro -> qualidade_<tipo> -> {valor, fontes}).

Normalização (provisória; piso e peso são decisão do Humano): por MÉTRICA, min-max sobre os modelos medidos, mapeado a
[0.4, 1.0]; métrica com menos de 3 modelos não entra. Nota do tipo = média das métricas do tipo. `json` = média de
ferramenta e conversa; `contexto` = conversa (ambos marcados "derivado").

Uso: capivara_comunidade.py [--baixar-aa] [--bruto ARQ] [--registro ARQ] [--saida ARQ] | --selftest
"""
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
CAPIVARA = RAIZ / "config" / "capivara"
MIN_POOL = 3
PISO_NORMA, TETO_NORMA = 0.4, 1.0
# palavra-chave da métrica (minúscula) -> tipo; a primeira que casar vale
_TIPOS = (
    ("codigo", ("coding index", "swe-bench", "aider", "livecodebench", "terminal", "humaneval", "codeforces")),
    ("ferramenta", ("agentic", "bfcl", "tau", "function", "tool", "mcp")),
    ("conversa", ("intelligence index", "lmarena", "arena", "elo", "mmlu", "gpqa", "livebench", "hle", "aime")),
)
# nome da pesquisa -> chave do registro, quando o casamento por sufixo não basta
ALIAS = {
    "qwen3-30b-a3b-instruct-2507": "ollama-local/qwen3-30b-a3b-64k:latest",
    "qwen3.5-9b": "ollama-local/qwen3.5-9b-64k:latest",
    "gpt-oss-20b": "ollama-local/gpt-oss-20b",
}


# Nome na tabela do Artificial Analysis (15/12/2026) -> chave do registro. Só entram os modelos que a Máquina serve
# (locais) ou a conta NVIDIA serve; o resto do leaderboard é ignorado.
AA_NOMES = {
    "Kimi K3.1 Pro": "nvidia/moonshotai/kimi-k3.1-pro",
    "Step 5": "nvidia/stepfun-ai/step-5-preview",
    "Inkling 2 Small": "nvidia/thinkingmachines/inkling-2-small",
    "Inkling 2 Mini": "nvidia/thinkingmachines/inkling-2-mini",
    "MiniMax-M3.1-Flash": "nvidia/minimaxai/minimax-m3.1-flash",
    "GLM-5.3-Flash Max": "nvidia/z-ai/glm-5.3-flash",
    "Qwen4 35B A3B Xhigh": "nvidia/qwen/qwen4-35b-a3b",
    "Nemotron 3.5 Super VL": "nvidia/nvidia/nemotron-3.5-super-vl-120b-a12b",
    "Nemotron 3 Ultra 550B A55B Reasoning": "nvidia/nvidia/nemotron-3-ultra-550b-a55b",
    "Nemotron 3.5 Lightning": "nvidia/nvidia/nemotron-3.5-lightning-30b-a3b",
    "Gemini 3.5 Flash-Lite": "gemini/gemini-3.5-flash-lite",
    "North Mini Code": "openrouter/cohere/north-mini-code:free",
    "gpt-oss-120b High": "nvidia/openai/gpt-oss-120b",
}
AA_URL = "https://artificialanalysis.ai/leaderboards/models"


def _tokens(txt: str) -> int | None:
    m = __import__("re").fullmatch(r"([\d.]+)\s*([kKmM])", (txt or "").strip())
    return int(float(m.group(1)) * (1000 if m.group(2).lower() == "k" else 1_000_000)) if m else None


def parse_aa(html_texto: str, data: str) -> list[dict]:
    """Linhas do leaderboard do Artificial Analysis (índice de inteligência e janela) no formato do bruto. Só lê a tabela
    HTML da página pública; nenhum LLM entre a página e o número."""
    import html as _h, re
    saida = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html_texto, flags=re.S):
        c = [re.sub(r"\s+", " ", _h.unescape(re.sub(r"<[^>]+>", " ", x))).strip()
             for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, flags=re.S)]
        if len(c) < 6 or c[0] not in AA_NOMES or not re.fullmatch(r"\d+(\.\d+)?", c[1]):
            continue
        saida.append({"modelo": AA_NOMES[c[0]], "metrica": "Artificial Analysis Intelligence Index", "valor": float(c[1]),
                      "escala": "índice AA 0-100", "fonte_url": AA_URL, "data": data, "aberta": True,
                      "independente": True, "janela": _tokens(c[5])})
    return saida


def tipo_da_metrica(nome: str) -> str | None:
    n = (nome or "").lower()
    return next((t for t, ks in _TIPOS if any(k in n for k in ks)), None)


def chave_do_registro(nome: str, registro: dict) -> str | None:
    n = (nome or "").strip().lower()
    if n in ALIAS:
        return ALIAS[n]
    modelos = list((registro.get("modelos") or {}))
    exato = [m for m in modelos if m.lower() == n]
    if exato:
        return exato[0]
    suf = [m for m in modelos if m.lower().endswith("/" + n) or m.lower().endswith("/" + n.split("/")[-1])]
    return sorted(suf, key=len)[0] if suf else None


def linhas_validas(bruto: list[dict]) -> list[dict]:
    return [x for x in bruto if isinstance(x, dict) and x.get("aberta") is True and x.get("independente") is True
            and isinstance(x.get("valor"), (int, float)) and not isinstance(x.get("valor"), bool)
            and tipo_da_metrica(x.get("metrica")) and x.get("fonte_url")]


def construir(bruto: list[dict], registro: dict) -> tuple[dict, list[str]]:
    avisos, por_metrica = [], {}
    for x in linhas_validas(bruto):
        chave = chave_do_registro(x["modelo"], registro) or (x["modelo"] if x["modelo"] in AA_NOMES.values() else None)
        if not chave:
            avisos.append(f"sem chave no registro: {x['modelo']}")
            continue
        por_metrica.setdefault(x["metrica"], {})[chave] = x   # a última linha do modelo na métrica vale
    notas: dict = {}
    for met, pool in por_metrica.items():
        if len(pool) < MIN_POOL:
            avisos.append(f"métrica fora (só {len(pool)} modelos): {met}")
            continue
        vals = [p["valor"] for p in pool.values()]
        lo, hi = min(vals), max(vals)
        for chave, x in pool.items():
            norm = 1.0 if hi == lo else (x["valor"] - lo) / (hi - lo)
            score = round(PISO_NORMA + (TETO_NORMA - PISO_NORMA) * norm, 3)
            notas.setdefault(chave, {}).setdefault(tipo_da_metrica(met), []).append(
                {"metrica": met, "bruto": x["valor"], "escala": x.get("escala"), "score": score,
                 "fonte_url": x["fonte_url"], "data": x.get("data"), "janela": x.get("janela")})
    saida = {}
    for chave, tipos in notas.items():
        q = {}
        for tipo, itens in tipos.items():
            q[f"qualidade_{tipo}"] = {"valor": round(sum(i["score"] for i in itens) / len(itens), 3), "fontes": itens}
        if "qualidade_json" not in q and "qualidade_ferramenta" in q and "qualidade_conversa" in q:
            q["qualidade_json"] = {"valor": round((q["qualidade_ferramenta"]["valor"] + q["qualidade_conversa"]["valor"]) / 2, 3),
                                   "derivado": "media(ferramenta, conversa)"}
        if "qualidade_contexto" not in q and "qualidade_conversa" in q:
            q["qualidade_contexto"] = {"valor": q["qualidade_conversa"]["valor"], "derivado": "conversa"}
        j = next((x.get("janela") for itens in tipos.values() for x in itens if x.get("janela")), None)
        if j:
            q["janela"] = j
        saida[chave] = q
    return {"schema_version": 1, "metodo": __doc__.split("Normalização")[1].split("Uso:")[0].strip(), "modelos": saida}, avisos


def _selftest() -> int:
    reg = {"modelos": {"nvidia/nvidia/a": {}, "nvidia/b/b": {}, "ollama-local/qwen3-30b-a3b-64k:latest": {}, "x/c": {}}}
    def L(m, met, v, ab=True, ind=True): return {"modelo": m, "metrica": met, "valor": v, "escala": "0-100",
                                                   "fonte_url": "https://ex/", "data": "2026-12-01", "aberta": ab, "independente": ind}
    bruto = [L("nvidia/a", "Artificial Analysis Intelligence Index", 60), L("b", "Artificial Analysis Intelligence Index", 40),
             L("Qwen3-30B-A3B-Instruct-2507", "Artificial Analysis Intelligence Index", 50),
             L("nvidia/a", "Artificial Analysis Coding Index", 70), L("b", "Artificial Analysis Coding Index", 30),
             L("c", "Artificial Analysis Coding Index", 50, ab=False),     # não aberta: fora
             L("c", "Artificial Analysis Agentic Index", 99, ind=False),   # do fabricante: fora
             L("zz", "Artificial Analysis Intelligence Index", 10)]        # sem chave: aviso
    out, av = construir(bruto, reg)
    m = out["modelos"]
    ok = [m["nvidia/nvidia/a"]["qualidade_conversa"]["valor"] == 1.0,
          m["nvidia/b/b"]["qualidade_conversa"]["valor"] == 0.4,
          m["ollama-local/qwen3-30b-a3b-64k:latest"]["qualidade_conversa"]["valor"] == 0.7,
          "qualidade_codigo" not in m["nvidia/nvidia/a"],            # pool de 2: métrica fora
          "x/c" not in m, any("zz" in a for a in av), any("só 2" in a for a in av),
          m["nvidia/nvidia/a"]["qualidade_contexto"]["derivado"] == "conversa",
          tipo_da_metrica("SWE-bench Verified") == "codigo", tipo_da_metrica("BFCL v4") == "ferramenta"]
    for i, o in enumerate(ok, 1): print(("PASS" if o else "FALHA"), i)
    return 0 if all(ok) else 1


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return _selftest()
    def arg(nome, padrao):
        return Path(argv[argv.index(nome) + 1]) if nome in argv else padrao
    bruto_p, reg_p = arg("--bruto", CAPIVARA / "comunidade-bruto.jsonl"), arg("--registro", CAPIVARA / "capacidades.json")
    saida_p = arg("--saida", CAPIVARA / "comunidade.json")
    if "--baixar-aa" in argv:   # atualização semanal: baixa a tabela pública e REGRAVA o bruto (histórico fica no git)
        import time, urllib.request
        req = urllib.request.Request(AA_URL, headers={"User-Agent": "Mozilla/5.0"})
        pagina = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")
        linhas = parse_aa(pagina, time.strftime("%Y-%m-%d"))
        if len(linhas) < 5:
            print("ERRO: tabela do AA mudou de formato (menos de 5 modelos lidos); nada gravado")
            return 1
        bruto_p.write_text("".join(json.dumps(l, ensure_ascii=False) + "\n" for l in linhas), encoding="utf-8")
    bruto = [json.loads(l) for l in bruto_p.read_text(encoding="utf-8").splitlines() if l.strip().startswith("{")]
    out, avisos = construir(bruto, json.loads(reg_p.read_text(encoding="utf-8")))
    saida_p.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(linhas_validas(bruto))}/{len(bruto)} linhas válidas; {len(out['modelos'])} modelos; gravou {saida_p}")
    for a in avisos: print("aviso:", a)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
