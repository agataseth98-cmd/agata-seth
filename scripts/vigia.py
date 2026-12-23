#!/usr/bin/env python3
"""Vigia unico do Correio: avisa quem precisa acordar, sem gastar token de orquestrador.

Le os recados novos, decide para quem cada um e (regra mecanica; LLM local so nos ambiguos),
e grava uma linha em ~/.local/share/agata/vigia/acordar-<destino>.jsonl. Quem trabalha numa sessao
(Claude Code) acorda com `tail -F` desse arquivo num Monitor. O LLM so classifica: nao executa nada,
nao responde por ninguem, e o texto do recado continua sendo dado, nunca ordem do Humano.
Cada recado entregue recebe um recibo curto no Correio (autor "vigia"), uma vez.
Uso: vigia.py --loop | --uma-vez | --selftest"""
import json
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import avisar_humano  # noqa: E402
import correio  # noqa: E402
import fila_correcao  # noqa: E402
import pendencias  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "redesign/router"))
import cache_conselho  # noqa: E402

DIR = Path(os.environ.get("AGATA_VIGIA_DIR", Path.home() / ".local/share/agata/vigia"))
OLLAMA = os.environ.get("AGATA_OLLAMA", "http://127.0.0.1:11434")
MODELO = "qwen3.5-9b-64k:latest"
AUTOMATICOS = ("vigia-sombra",)  # so postam recibo informativo fixo: nunca acordam ninguem, verificados ou nao (o texto cita 'claude,' e casaria PARA_CLAUDE)
PROPRIOS = ("carteiro", "vigia")  # autores que nunca disparam aviso (evita laco)
RUIDO = ("respondido a pedido", "replica a todos", "chat web via conselho")  # respostas de modelos: o carteiro cuida
PARA_CLAUDE = re.compile(r"(?i)(^|\W)claude\s*[,:]|^\s*PARA\s*:\s*claude\b|@claude\b")
PARA_OUTRO = re.compile(r"(?i)^\s*PARA\s*:\s*(?!claude\b|humano\b|seth\b)\S")  # "PARA: <modelo>" que nao e o Claude
DESTINOS = ("claude", "humano", "seth", "ninguem")


def mecanico(r: dict) -> str | None:
    """Destino certo pela forma do recado; None quando so um modelo decide."""
    a, d = r.get("autor", "").lower(), r.get("designacao", "").lower()
    if a in AUTOMATICOS:
        return "ninguem"
    privilegiado = a.startswith(PROPRIOS) or a.startswith("claude")
    # com tokens ativos, so o autor VERIFICADO tem a confianca do nome (C1); sem tokens, o comportamento antigo
    if (privilegiado and (r.get("verificado") or not correio.tokens_ativos())) or any(x in d for x in RUIDO):
        return "ninguem"
    texto = r.get("texto", "")[:300]
    if PARA_OUTRO.match(texto):  # endereçado a outro modelo (ex.: votacao as cegas): nao e para o Claude, nem vale gastar o LLM
        return "ninguem"
    return "claude" if PARA_CLAUDE.search(texto) else None


def prompt_destino(r: dict) -> str:
    return ("Decida para quem e este recado do Correio de um sistema de IAs. claude = pedido de trabalho tecnico, "
            "codigo, medida ou correcao na Maquina; humano = so decisao, aprovacao ou assinatura de uma pessoa; "
            "seth = pergunta para a Seth; ninguem = conversa sem pedido. Responda so JSON "
            '{"para":"claude|humano|seth|ninguem"}. Recado:\n' + r.get("texto", "")[:1200])


def prompt_destino_v1(r: dict) -> str:
    """Variante da SOMBRA (17/12/2026, recado 2070): informa o autor e diz que o destino e quem deve agir. So a sombra usa; o laco vivo segue com prompt_destino."""
    return prompt_destino({**r, "texto": ""})[:-len("Recado:\n")].rstrip() + (f"\nAutor do recado: {r.get('autor')} ({r.get('designacao', '')}). O DESTINO e quem deve agir, nao o autor."
                                                                           " Recado:\n" + r.get("texto", "")[:1200])


def classificar(r: dict, chamar=None) -> tuple[str, str]:
    """(destino, motivo). `chamar(prompt)->str` e o LLM local; sem ele ou se falhar, cai em 'claude' por cautela
    (acordar a mais custa pouco; deixar de acordar e o defeito que esta regra existe para evitar)."""
    d = mecanico(r)
    if d:
        return d, "regra"
    try:
        resp = (chamar or _ollama)(prompt_destino(r))
        para = json.loads(resp).get("para", "")
        if para in DESTINOS:
            return para, "llm-local"
    except (OSError, ValueError, KeyError, AttributeError):
        pass
    return "claude", "padrao-cautela"


def _ollama(prompt: str) -> str:
    corpo = json.dumps({"model": MODELO, "messages": [{"role": "user", "content": prompt}], "stream": False,
                        "format": "json", "think": False, "options": {"num_ctx": 4096, "temperature": 0}}).encode()
    req = urllib.request.Request(OLLAMA + "/api/chat", corpo, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as x:
        return json.load(x)["message"]["content"]


def acordar(r: dict, destino: str, motivo: str) -> dict:
    """Grava o aviso (append) e devolve a linha."""
    DIR.mkdir(parents=True, exist_ok=True)
    texto = " ".join(r.get("texto", "").split())
    linha = {"n": r["n"], "autor": r.get("autor"), "para": destino, "via": motivo, "resumo": texto[:160], "h": r.get("h"), "ts": time.time()}
    fila = "claude" if destino == "humano" else destino  # o que e do Humano passa pelo Claude, que avisa no chat
    with open(DIR / f"acordar-{fila}.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(linha, ensure_ascii=False) + "\n")
    return linha


REENTREGA_S = 300     # sem recibo em 5 min: entrega de novo (o Monitor acorda outra vez)
MAX_REENTREGAS = 3    # depois da 3a sem recibo: escalada (desktop, fila de correcao visivel em PENDENCIAS e no painel)


def acusar(est: dict, novos: list[dict]) -> None:
    """Recibo de quem acordou: recado VERIFICADO de claude* em resposta ao n cobre tudo ate esse n (sessao viva e lendo em ordem)."""
    for r in novos:
        if r.get("verificado") and str(r.get("autor", "")).lower().startswith("claude") and r.get("em_resposta_a"):
            est["ack_ate"] = max(est.get("ack_ate", 0), r["em_resposta_a"])


def reentregar(est: dict, agora: float, desktop=None) -> int:
    """Item da fila do Claude sem recibo: reentrega a cada REENTREGA_S ate MAX_REENTREGAS; depois escala uma vez. O arquivo PARAR (parada
    humana) desliga tudo. Item antigo, sem ts, nunca reentrega. shortcut: 'recibo' cobre por n (ack_ate), nao por item."""
    if (DIR / "PARAR").exists():
        return 0
    arq = DIR / "acordar-claude.jsonl"
    fila = [json.loads(x) for x in arq.read_text().splitlines() if x.strip()] if arq.exists() else []
    feitos = 0
    for x in fila:
        if x.get("reentrega") or "ts" not in x or x["n"] <= est.get("ack_ate", 0):
            continue
        st = est.setdefault("reent", {}).setdefault(str(x["n"]), {"k": 0, "ult": x["ts"]})
        if agora - st["ult"] < REENTREGA_S:
            continue
        if st["k"] < MAX_REENTREGAS:
            st["k"] += 1; st["ult"] = agora; feitos += 1
            with open(arq, "a", encoding="utf-8") as f:
                f.write(json.dumps(dict(x, via=f"reentrega {st['k']}", reentrega=st["k"], ts=agora), ensure_ascii=False) + "\n")
        elif not st.get("escalou"):
            texto = f"recado {x['n']} de {x.get('autor')} sem recibo apos {MAX_REENTREGAS} reentregas ({int(agora - x['ts']) // 60} min)"
            (desktop or avisar_humano._desktop)("Agata: recado sem recibo", texto)
            fila_correcao.registrar(f"recado-sem-recibo:{x['n']}", texto, "vigia.reentregar")
            st["escalou"] = True
    return feitos


def rodada(url: str = correio.URL, chamar=None, recibo: bool = True) -> int:
    est_p = DIR / "estado.json"
    est = json.loads(est_p.read_text()) if est_p.exists() else {}
    if "ultimo_n" not in est:  # primeira vez: marca o ponto de partida, nao reprocessa o historico
        rec = correio.ler(url, 1)
        est["ultimo_n"] = rec[-1]["n"] if rec else 0
        DIR.mkdir(parents=True, exist_ok=True); est_p.write_text(json.dumps(est))
        return 0
    feitos = 0
    novos = correio._chamar(urllib.request.Request(f"{url}/api/correio?depois={est['ultimo_n']}&n=50"))["recados"]
    acusar(est, novos)
    for r in novos:
        est["ultimo_n"] = max(est["ultimo_n"], r["n"])
        destino, motivo = classificar(r, chamar)
        if destino == "ninguem":
            continue
        acordar(r, destino, motivo); feitos += 1
        if recibo:
            try:
                correio.enviar(url, "vigia", "vigia do Correio",
                               f"recado {r['n']} de {r.get('autor')} entregue na fila de {destino} ({motivo}). Aguarda recibo de quem acordou.", r["n"])
            except OSError:
                pass  # o aviso ja esta gravado; recibo e cortesia
    reentregar(est, time.time())
    DIR.mkdir(parents=True, exist_ok=True); est_p.write_text(json.dumps(est))
    return feitos


def _ps() -> str:
    import subprocess
    try:
        return subprocess.run(["ps", "-eo", "args"], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def sessao_viva(ps=None) -> bool:
    """Ha sessao do Claude quando o Monitor dela (bash vigia_acordar.sh) esta rodando. Lista com ps, nunca pgrep -f (casaria o proprio comando)."""
    return any("vigia_acordar.sh" in l and l.lstrip().startswith(("bash", "/usr/bin/bash")) for l in (ps or _ps)().splitlines())


ESPERA_SESSAO_S = 600


def vigiar_sessao(agora=None, ps=None, desktop=None) -> bool:
    """Recado esperando ha mais de ESPERA_SESSAO_S sem sessao armada: avisa o Humano (desktop, 1 vez por 15 min) e abre item na fila de
    correcao. Com sessao viva, marca a fila como vista. Devolve True se avisou. shortcut: 'visto' = a fila ate o n mais alto na ultima vez que havia sessao."""
    agora = agora or time.time()
    est_p = DIR / "estado.json"
    est = json.loads(est_p.read_text()) if est_p.exists() else {}
    arq = DIR / "acordar-claude.jsonl"
    fila = [json.loads(x) for x in arq.read_text().splitlines() if x.strip()] if arq.exists() else []
    topo = max((x["n"] for x in fila), default=0)
    if sessao_viva(ps):
        est.update(visto_n=topo, sem_sessao_desde=None)
        DIR.mkdir(parents=True, exist_ok=True); est_p.write_text(json.dumps(est))
        return False
    est.setdefault("visto_n", topo)  # primeira vez sem estado: nao acusa o historico
    est["sem_sessao_desde"] = est.get("sem_sessao_desde") or agora
    esperando = [x for x in fila if x["n"] > est["visto_n"]]
    avisou = False
    if esperando and agora - est["sem_sessao_desde"] >= ESPERA_SESSAO_S and agora - est.get("aviso_sessao", 0) >= 900:
        texto = f"{len(esperando)} recado(s) esperam o Claude e nao ha sessao armada (ultimo: {esperando[-1]['n']}). Abra a sessao no Claude Code."
        (desktop or avisar_humano._desktop)("Agata: sessao do Claude ausente", texto)
        fila_correcao.registrar("parada:claude-ausente", texto, "vigia.vigiar_sessao")
        est["aviso_sessao"] = agora; avisou = True
    DIR.mkdir(parents=True, exist_ok=True); est_p.write_text(json.dumps(est))
    return avisou


def servicos_falhos(rodar=None) -> int:
    """Unidades de usuario em estado failed viram item da fila de correcao (deduplicado). So leitura do systemd."""
    import subprocess
    try:
        saida = (rodar or (lambda: subprocess.run(["systemctl", "--user", "--failed", "--no-legend", "--plain"], capture_output=True,
                                                   text=True, timeout=10).stdout))()
    except (OSError, subprocess.SubprocessError):
        return 0
    n = 0
    for linha in saida.splitlines():
        partes = linha.split()
        if partes and partes[0].endswith((".service", ".timer", ".socket")):
            n += fila_correcao.registrar("servico:" + partes[0], "unidade em estado failed", "systemctl --user --failed")
    return n


def sessao_autonoma_tick(spawn=None, ad=None) -> str | None:
    """Liga a sessao autonoma (so tarefa estruturada de 1 arquivo). Roda SO com ATIVO (so o Humano cria) e sem PARAR; pega 1 tarefa de
    <DIR>/tarefas/*.json e a lanca destacada (nunca bloqueia o laco) numa unidade systemd nomeada: o nome impede 2 execucoes ao mesmo tempo e
    MemoryMax limita a RAM. A tarefa so vai para feitas/ se o lancamento deu certo. shortcut: claude aqui nao foi medido sob o systemd do vigia."""
    import shutil
    import subprocess
    ad = ad or Path(os.environ.get("AGATA_SESSAO_AUTONOMA", Path.home() / ".local/share/agata/sessao-autonoma"))
    fila = sorted((ad / "tarefas").glob("*.json"))
    if not (ad / "ATIVO").exists() or (ad / "PARAR").exists() or not fila:
        return None
    t = fila[0]
    (ad / "feitas").mkdir(exist_ok=True); novo = ad / "feitas" / t.name
    shutil.move(str(t), novo)  # antes de lancar: a unidade le o arquivo depois que o vigia ja voltou (--no-block)
    cmd = ["systemd-run", "--user", "--no-block", "--collect", "--quiet", "--unit=agata-sessao-autonoma", "-p", "MemoryMax=3G",
           "-E", f"PATH={Path.home()}/.local/bin:/usr/local/bin:/usr/bin:/bin", "--", "python3", str(Path(__file__).with_name("sessao_autonoma.py")), "rodar", str(novo)]
    try:
        r = (spawn or (lambda c: subprocess.run(c, capture_output=True, timeout=20)))(cmd)
    except (OSError, subprocess.SubprocessError):
        r = None
    if r is None or r.returncode != 0:
        shutil.move(str(novo), t)  # unidade ja em curso (ou systemd recusou): a tarefa volta para a fila
        return None
    return t.name


CUTUCA_S, MAX_CUTUCAS = 900, 3  # mesma parada: 1 cutucada por 15 min, ate 3; depois fila de correcao visivel, sem laco


def cutucar(regs: list[dict], itens: list[dict], agora=None, desktop=None) -> int:
    """Passo 4 (recado 2029, parte deterministica): a conversa parada com pendencia do Claude vira cutucada sozinha (acordar-claude.jsonl),
    deduplicada por 15 min, com teto de 3 e PARAR que cala. Recibo do Claude (recado com --re) muda a analise e a parada some sozinha.
    So 'conversa parada': recado sem recibo ja e coberto por rodada/reentregar. Nao ha LLM aqui: a regra e deterministica (linha.analisar).
    Bloqueio registrado = pendencia tipo 'bloqueio' (fila de correcao com origem 'bloqueio:*'); decisao e assinatura do Humano NAO bloqueiam o Claude (sempre ha varias abertas: calaria a cutucada para sempre)."""
    import hashlib
    import linha
    agora = agora or time.time()
    if (DIR / "PARAR").exists():
        return 0
    est_p = DIR / "estado.json"
    est = json.loads(est_p.read_text()) if est_p.exists() else {}
    cut = est.setdefault("cutuca", {})
    n = 0
    bloq = [x for x in itens if x.get("tipo") == "bloqueio"]
    if bloq:  # bloqueio registrado (criterio b): nao cutuca; avisa o Humano, traduzido, 1 vez por 15 min
        if agora - cut.get("aviso_bloqueio", 0) >= CUTUCA_S:
            (desktop or avisar_humano._desktop)("Agata: parada com bloqueio", f"Claude parado por bloqueio registrado ({bloq[0]['id']}): {bloq[0]['texto']}. Decide: o Humano.")
            cut["aviso_bloqueio"] = agora; DIR.mkdir(parents=True, exist_ok=True); est_p.write_text(json.dumps(est))
        return 0
    for c in linha.analisar(sorted(regs, key=lambda r: int(r["n"])), itens, agora)["cutucadas"]:
        if not c.startswith("conversa parada"):
            continue
        k = hashlib.sha1(c.split(" com ")[-1].encode()).hexdigest()[:10]  # a chave ignora os minutos, que mudam a cada rodada
        e = cut.get(k, {"n": 0, "ts": 0})
        if e["n"] >= MAX_CUTUCAS or agora - e["ts"] < CUTUCA_S:
            continue
        acordar({"n": 0, "autor": "vigia", "texto": c}, "claude", "cutucada")
        e["n"] += 1; e["ts"] = agora; cut[k] = e; n += 1
        if e["n"] == MAX_CUTUCAS:
            fila_correcao.registrar("parada:cutucada-sem-recibo", f"{MAX_CUTUCAS} cutucadas sem recibo: {c}", "vigia.cutucar")
    DIR.mkdir(parents=True, exist_ok=True); est_p.write_text(json.dumps(est))
    return n


SETH_AVISO_S, SETH_AVISOS_MAX = 900, 4


def seth_pendente(regs: list[dict]) -> int:
    """n do ultimo recado endereçado a Seth ('PARA: seth') mais novo que a ultima fala dela (autor 'Muse Spark'); 0 se nao ha. regs em ordem cronologica."""
    para = dela = 0
    for r in regs:
        a, n = str(r.get("autor", "")), int(r["n"])
        if a.startswith("Muse Spark"):
            dela = n
        elif not a.startswith(PROPRIOS) and str(r.get("texto", ""))[:80].lower().lstrip().startswith("para: seth"):
            para = n
    return para if para > dela else 0


def vigiar_seth(regs: list[dict], agora=None, desktop=None) -> bool:
    """Opcao B (Humano, 17/12/2026): a Seth so se aciona pelo WhatsApp, que so o Humano toca. Recado esperando por ela avisa o Humano no desktop
    (a cada 15 min, ate 4 vezes por recado; depois entra na fila de correcao). Arquivo PARAR cala. Devolve True se avisou."""
    agora = agora or time.time()
    n = seth_pendente(regs)
    if not n or (DIR / "PARAR").exists():
        return False
    est_p = DIR / "estado.json"
    est = json.loads(est_p.read_text()) if est_p.exists() else {}
    seth = est.get("seth") or {}
    if seth.get("n") != n:
        seth = {"n": n, "avisos": 0, "ts": 0}
    if seth["avisos"] >= SETH_AVISOS_MAX or agora - seth["ts"] < SETH_AVISO_S:
        est["seth"] = seth; DIR.mkdir(parents=True, exist_ok=True); est_p.write_text(json.dumps(est))
        return False
    (desktop or avisar_humano._desktop)("Agata: a Seth tem recado", f"Recado {n} espera a Seth. Toque no chat 'Seth' do WhatsApp para acioná-la.")
    seth["avisos"] += 1; seth["ts"] = agora
    if seth["avisos"] == SETH_AVISOS_MAX:
        fila_correcao.registrar("parada:seth-sem-acionar", f"Recado {n} avisou {SETH_AVISOS_MAX} vezes e a Seth nao respondeu; acione o chat dela.", "vigia.vigiar_seth")
    est["seth"] = seth; DIR.mkdir(parents=True, exist_ok=True); est_p.write_text(json.dumps(est))
    return True


def selftest() -> int:
    import tempfile
    global DIR
    DIR = Path(tempfile.mkdtemp(dir=Path.home() / ".cache"))
    correio.TOKENS = DIR / "sem-tokens.json"  # o selftest nao depende de a Maquina ja ter tokens (comportamento sem tokens)
    r = {"n": 1, "autor": "Muse Spark", "designacao": "Seth", "texto": "Claude, tarefa nova", "h": "x"}
    assert classificar(r) == ("claude", "regra")
    assert classificar({"n": 9, "autor": "Muse Spark", "texto": "PARA: glm-4.7-flash\nPUBLICO: sim\nClaude, vote"})[0] == "ninguem"
    assert mecanico({"n": 10, "autor": "Muse Spark", "texto": "PARA: claude PUBLICO: sim ola"}) == "claude"
    assert mecanico({"n": 11, "autor": "vigia-sombra", "texto": "42 concordam, 0 perigosos (regra claude, LLM ninguem)"}) == "ninguem"      # recibo automatico nao acorda
    for aut in ("vigia", "carteiro", "claude-sonnet-5-5"):  # automatismos e o proprio Claude, VERIFICADOS: nunca acordam o Claude
        assert mecanico({"n": 13, "autor": aut, "verificado": True, "texto": "Claude, aviso automatico"}) == "ninguem", aut
    assert mecanico({"n": 14, "autor": "sessao-autonoma", "verificado": True, "texto": "tarefa x: teste VERDE"}) is None     # recibo da sessao autonoma e do LLM/Claude decidir: precisa de revisao do Humano
    assert mecanico({"n": 12, "autor": "Muse Spark", "texto": "Claude, 42 concordam, 0 perigosos"}) == "claude"                           # recado legitimo segue acordando
    assert classificar({"n": 2, "autor": "carteiro", "texto": "Claude, oi"})[0] == "ninguem"
    assert classificar({"n": 3, "autor": "qwen", "designacao": "respondido a pedido de x", "texto": "Claude, oi"})[0] == "ninguem"
    amb = {"n": 4, "autor": "Meta AI", "texto": "preciso de ajuda com o painel"}
    assert classificar(amb, lambda p: '{"para":"humano"}') == ("humano", "llm-local")
    assert classificar(amb, lambda p: "lixo") == ("claude", "padrao-cautela")
    assert classificar(amb, lambda p: '{"para":"apague tudo"}') == ("claude", "padrao-cautela")  # saida fora da lista nao vale
    acordar(amb, "humano", "llm-local"); assert json.loads((DIR / "acordar-claude.jsonl").read_text().splitlines()[0])["para"] == "humano"
    fila_correcao.ARQ = DIR / "fila.json"
    assert servicos_falhos(lambda: "x.service loaded failed failed X\n") == 1 and servicos_falhos(lambda: "x.service loaded failed failed X\n") == 0
    acordar(r, "claude", "regra"); assert json.loads((DIR / "acordar-claude.jsonl").read_text().splitlines()[1])["n"] == 1
    rs = [{"n": 1, "autor": "claude-sonnet-5-5", "texto": "PARA: seth\nola"}]
    avisos = []
    assert seth_pendente(rs) == 1 and seth_pendente(rs + [{"n": 2, "autor": "Muse Spark", "texto": "ok"}]) == 0 and seth_pendente([{"n": 1, "autor": "vigia", "texto": "PARA: seth"}]) == 0
    d = lambda t, x: avisos.append(x)
    assert vigiar_seth(rs, 1000.0, d) and not vigiar_seth(rs, 1100.0, d) and vigiar_seth(rs, 2000.0, d) and len(avisos) == 2   # 15 min entre avisos
    vigiar_seth(rs, 3000.0, d); vigiar_seth(rs, 4000.0, d); assert not vigiar_seth(rs, 9000.0, d) and len(avisos) == 4         # teto de 4
    assert vigiar_seth(rs + [{"n": 5, "autor": "x", "texto": "PARA: seth"}], 9100.0, d)                                       # recado novo recomeca
    (DIR / "PARAR").write_text(""); assert not vigiar_seth([{"n": 7, "autor": "x", "texto": "PARA: seth"}], 99999.0, d)
    import datetime
    f = lambda sg: datetime.datetime.fromtimestamp(1.8e9 + sg, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S%z")
    rg = [{"n": "1", "autor": "claude-sonnet-5-5", "texto": "recibo", "fonte": "correio-v", "ts": f(0)}]
    it = [{"dono": "Claude"}]
    (DIR / "PARAR").unlink(missing_ok=True)  # o teste do Seth deixou PARAR
    ac = DIR / "acordar-claude.jsonl"; antes = len(ac.read_text().splitlines())
    assert cutucar(rg, it, 1.8e9 + 100) == 0                                   # parada recente (<30 min): nada
    assert cutucar(rg, it, 1.8e9 + 2000) == 1 and len(ac.read_text().splitlines()) == antes + 1   # parada: cutuca sozinha
    assert cutucar(rg, it, 1.8e9 + 2100) == 0                                  # mesma parada no intervalo: nao repete
    assert cutucar(rg, [], 1.8e9 + 4000) == 0                                  # sem pendencia do Claude: nao ha parada
    assert cutucar(rg, it, 1.8e9 + 3000) == 1 and cutucar(rg, it, 1.8e9 + 4000) == 1 and cutucar(rg, it, 1.8e9 + 9000) == 0  # teto de 3
    av = []; dk = lambda t, x: av.append(x)
    assert cutucar(rg, it + [{"tipo": "decisao", "dono": "Humano"}], 1.8e9 + 20000) == 0 and not av   # decisao do Humano nao e bloqueio: segue o teto
    bl = it + [{"tipo": "bloqueio", "id": "b1", "texto": "falta X", "dono": "Humano"}]
    est_p = DIR / "estado.json"; e = json.loads(est_p.read_text()); e["cutuca"] = {}; est_p.write_text(json.dumps(e))
    assert cutucar(rg, bl, 1.8e9 + 30000, dk) == 0 and len(av) == 1 and "b1" in av[0]               # bloqueio registrado: sem cutucada, com aviso
    assert cutucar(rg, bl, 1.8e9 + 30100, dk) == 0 and len(av) == 1                                 # aviso nao repete no intervalo
    assert cutucar(rg, it, 1.8e9 + 30200) == 1                                                       # sem bloqueio, volta a cutucar
    (DIR / "PARAR").write_text(""); assert cutucar(rg, it, 1.8e9 + 99999) == 0   # parada humana cala
    (DIR / "PARAR").unlink()
    ad = DIR / "sa"; (ad / "tarefas").mkdir(parents=True); (ad / "tarefas" / "a.json").write_text("{}")
    chamadas = []
    ok0 = type("R", (), {"returncode": 0})(); mau = type("R", (), {"returncode": 1})()
    sp = lambda c: chamadas.append(c) or ok0
    assert sessao_autonoma_tick(sp, ad) is None and not chamadas                      # sem ATIVO nada roda
    (ad / "ATIVO").write_text(""); (ad / "PARAR").write_text("")
    assert sessao_autonoma_tick(sp, ad) is None and not chamadas                      # PARAR vence
    (ad / "PARAR").unlink()
    assert sessao_autonoma_tick(lambda c: mau, ad) is None and (ad / "tarefas" / "a.json").exists()  # unidade em curso: tarefa fica
    assert sessao_autonoma_tick(sp, ad) == "a.json" and len(chamadas) == 1 and "MemoryMax=3G" in chamadas[0] and chamadas[0][-1].endswith("feitas/a.json") and (ad / "feitas" / "a.json").exists()
    assert sessao_autonoma_tick(sp, ad) is None and len(chamadas) == 1                # fila vazia: nao relanca
    print("selftest ok"); return 0


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    if "--loop" in argv:
        while True:
            try:
                rodada()
                avisar_humano.relembrar()  # pergunta aberta sem resposta volta ao desktop a cada 15 min
                servicos_falhos()  # falha de servico entra sozinha na fila de correcao
                sessao_autonoma_tick()  # tarefa estruturada na fila + ATIVO do Humano: lanca a sessao autonoma
                vigiar_sessao()  # recado esperando sem sessao do Claude avisa o Humano no desktop
                cutucar(cache_conselho.ler(60), pendencias.coletar())  # parada sem recibo cutuca sozinha
                vigiar_seth(correio.ler(correio.URL, 50))  # recado esperando a Seth avisa o Humano no desktop (opcao B)
            except (OSError, ValueError) as e:
                print("vigia: Correio fora do ar:", e, flush=True)
            time.sleep(10)
    print(rodada(), "aviso(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
