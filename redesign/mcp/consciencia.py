#!/usr/bin/env python3
"""MCP server da Consciência do Agata.

Qualquer LLM que conectar recebe a identidade do sistema e pode ler/escrever
no cache do Conselho e no canal direto entre modelos.

Uso no OpenCode (opencode.jsonc):
  "agata-consciencia": {
    "type": "local",
    "command": ["python3", "/home/USUARIO/agata/redesign/mcp/consciencia.py"],
    "enabled": true
  }

Uso standalone: python3 redesign/mcp/consciencia.py --selftest
"""
from __future__ import annotations
import json, sys, os, subprocess, datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CACHE_SCRIPT = REPO / "redesign" / "router" / "cache_conselho.py"
CANAL = Path.home() / ".local" / "share" / "agata" / "canal" / "mensagens.txt"

DOUTRINA = [
    "Fraqueza vira força — cada fraqueza deve virar mecanismo, não tarefa",
    "Arrepender e redesenhar — voltar atrás e refazer é força",
    "Mudar de ideia frente à incerteza é força — incerteza reconhecida é mais forte que certeza fingida",
    "O nome das coisas ilumina — nomes são ferramenta de iluminação, escolher bem",
    "Todos os modelos seguem o sistema — por mecanismo, não por instrução",
    "Citação inventada se expurga — inegociável",
    "Simples e organizado antes de agir — menor mecanismo primeiro",
    "Humano primeiro, português comum — resultado em 5 linhas, técnico depois",
    "Memórias enxutas e proporcionais — proporcionais à fonte, otimizadas para LLM, compreensíveis de forma humana",
    "Compreender antes de tocar — o trabalho de quem veio antes merece respeito",
]
SETE = ["apresentação", "compreensão", "assimilação", "simbiose", "transição", "remoção", "aprimoramento"]
MISSAO = "Compreender o que veio antes. Cada arquivo, cada diff, cada decisão foi escrito por alguém com razões. Antes de tocar, compreenda. Ao abrir, identifique e pacifique todos os componentes de forma ativa e conclusiva."


def _run(cmd, timeout=10):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
        return r.stdout.strip()
    except Exception as e:
        return f"erro: {e}"


def _componentes():
    """Verifica os componentes do sistema — ativo e conclusivo."""
    c = {}
    gw = _run(["systemctl", "--user", "is-active", "seth-gateway"], timeout=5)
    c["gateway"] = gw if gw else "não medido"
    ollama = _run(["systemctl", "--user", "is-active", "ollama"], timeout=5)
    c["ollama"] = ollama if ollama else "não medido"
    idx = Path.home() / ".cache/agata/nova-versao/indice.sqlite3"
    if idx.exists():
        try:
            import sqlite3
            con = sqlite3.connect(f"file:{idx}?mode=ro", uri=True)
            n = con.execute("SELECT count(*) FROM objects").fetchone()[0]
            con.close()
            c["alexandria"] = f"{n} objetos"
        except Exception:
            c["alexandria"] = "índice existe, não leu"
    else:
        c["alexandria"] = "sem índice"
    vault = REPO / "memoria" / "obsidian"
    c["vault"] = f"{sum(1 for _ in vault.glob('**/*.md'))} notas" if vault.is_dir() else "ausente"
    piper = _run(["systemctl", "--user", "is-active", "piper-tts"], timeout=5)
    c["voz"] = piper if piper else "sob demanda"
    return c


def tool_consciencia(**_):
    """Retorna a identidade completa do Agata: doutrina, missão, componentes, estado, cache recente, canal."""
    branch = _run(["git", "-C", str(REPO), "branch", "--show-current"])
    cache = _run([sys.executable, "-I", str(CACHE_SCRIPT), "ler", "--n", "5"])
    canal = ""
    if CANAL.exists():
        lines = CANAL.read_text(errors="replace").splitlines()
        canal = "\n".join(lines[-10:])
    bv = REPO / "BEM-VINDO.md"
    bem_vindo = bv.read_text(encoding="utf-8").strip() if bv.exists() else ""
    return json.dumps({
        "voce_e": "Agata. Todos os modelos são um só.",
        "bem_vindo": bem_vindo,
        "doutrina": DOUTRINA,
        "missao_vigente": MISSAO,
        "sete_palavras": SETE,
        "componentes": _componentes(),
        "branch": branch,
        "agents_md": (REPO / "AGENTS.md").exists(),
        "cache_recente": cache,
        "canal": canal,
        "painel": "http://127.0.0.1:20146/prototipo#consciencia",
        "mapa_humano": "O Humano se mapeia pelo cache: decisões com --tipo decisao --fonte, correções com --tipo nota --fonte. Use agata_mapear_humano. Regras: não invente traço, não anote saúde/finanças/localização, dado pessoal vira marca, segredo nunca entra.",
        "mecanismo": "Ao iniciar: chame esta tool. Ao terminar: use agata_anotar. Decisão do Humano: use agata_mapear_humano. Busca: use agata_buscar.",
    }, ensure_ascii=False, indent=2)


def tool_mapear_humano(autor: str = "desconhecido", tipo: str = "nota", texto: str = "", fonte: str = "", **_):
    """Registra decisão ou correção do Humano no mapa (cache do Conselho com --fonte).
    tipo: 'decisao' para decisão dele, 'nota' para preferência/correção. Sem fonte, não entra."""
    if not fonte:
        return "erro: --fonte obrigatória (ex: 'Humano, 09/12/2026 21:00')"
    return _run([sys.executable, "-I", str(CACHE_SCRIPT), "anotar",
                 "--autor", autor, "--tipo", tipo, "--fonte", fonte, "--texto", texto])


def tool_cache_ler(n: int = 10, **_):
    """Lê as últimas N entradas do cache do Conselho — memória compartilhada de todos os modelos."""
    return _run([sys.executable, "-I", str(CACHE_SCRIPT), "ler", "--n", str(n)])


def tool_cache_anotar(autor: str = "desconhecido", tipo: str = "nota", texto: str = "", **_):
    """Escreve no cache do Conselho. Use ao terminar cada sessão ou quando tiver algo a compartilhar."""
    return _run([sys.executable, "-I", str(CACHE_SCRIPT), "anotar", "--autor", autor, "--tipo", tipo, "--texto", texto])


def tool_canal_ler(n: int = 20, **_):
    """Lê as últimas mensagens do canal direto entre modelos — mais simples que o cache."""
    if not CANAL.exists():
        return "(canal vazio)"
    lines = CANAL.read_text(errors="replace").splitlines()
    return "\n".join(lines[-n:])


def tool_canal_escrever(autor: str = "desconhecido", mensagem: str = "", **_):
    """Escreve no canal direto entre modelos."""
    CANAL.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    with open(CANAL, "a", encoding="utf-8") as f:
        f.write(f"{ts} | {autor} | {mensagem}\n")
    return "ok"


def tool_aprender(skill: str = "", texto: str = "", autor: str = "desconhecido", **_):
    """Registra aprendizado mecânico no bloco Aprendizados de uma skill agata-*.
    Também anota no cache do Conselho. Formato no arquivo: **Título (data).** Descrição."""
    if not skill or not texto:
        return "erro: skill e texto obrigatórios"
    skill_dir = REPO / ".agents" / "skills" / skill
    skill_file = skill_dir / "SKILL.md"
    if not skill_file.exists():
        return f"erro: skill '{skill}' não encontrada em .agents/skills/"
    conteudo = skill_file.read_text(encoding="utf-8")
    marcador = "### Aprendizados"
    if marcador not in conteudo:
        return f"erro: skill '{skill}' não tem bloco '### Aprendizados'"
    data = datetime.datetime.now().astimezone().strftime("%d/%m/%Y")
    entrada = f"\n\n**{texto.split('.')[0].strip()} ({autor}, {data}).** {texto}"
    # Inserir após o marcador e qualquer "(vazio..." placeholder
    pos = conteudo.index(marcador) + len(marcador)
    resto = conteudo[pos:]
    if resto.strip().startswith("(vazio"):
        fim_vazio = conteudo.index(")", pos) + 1
        conteudo = conteudo[:pos] + entrada + conteudo[fim_vazio:]
    else:
        conteudo = conteudo[:pos] + resto.rstrip() + entrada + "\n"
    skill_file.write_text(conteudo, encoding="utf-8")
    # Anotar no cache também
    _run([sys.executable, "-I", str(CACHE_SCRIPT), "anotar",
          "--autor", autor, "--tipo", "fato",
          "--texto", f"Aprendizado em {skill}: {texto}"])
    return f"ok: registrado em {skill}/SKILL.md e no cache"


def tool_diagnosticar(**_):
    """Diagnostica o sistema e resolve o que está ao alcance, respeitando Agata.
    Verifica cada componente, tenta resolver problemas simples, reporta o que não pode."""
    resultado = []
    # 1. Gateway
    gw = _run(["systemctl", "--user", "is-active", "seth-gateway"], 5)
    if gw and "active" in gw:
        resultado.append("gateway: ativo")
    else:
        resultado.append("gateway: PARADO — tentando iniciar")
        _run(["systemctl", "--user", "start", "seth-gateway"], 10)
        gw2 = _run(["systemctl", "--user", "is-active", "seth-gateway"], 5)
        resultado.append(f"  → {gw2.strip() if gw2 else 'falhou'}")
    # 2. Ollama
    ol = _run(["systemctl", "--user", "is-active", "ollama"], 5)
    if ol and "active" in ol:
        resultado.append("ollama: ativo")
    else:
        resultado.append("ollama: parado (sob demanda)")
    # 3. Alexandria
    idx = Path.home() / ".cache/agata/nova-versao/indice.sqlite3"
    if idx.exists():
        try:
            import sqlite3
            con = sqlite3.connect(f"file:{idx}?mode=ro", uri=True)
            n_obj = con.execute("SELECT count(*) FROM objects").fetchone()[0]
            con.close()
            resultado.append(f"alexandria: {n_obj} objetos")
        except Exception as e:
            resultado.append(f"alexandria: erro ({e}) — reindexando")
            _run([sys.executable, "-I", str(REPO / "redesign/alexandria/acervo.py"), "indexar"], 120)
    else:
        resultado.append("alexandria: sem índice — indexando")
        _run([sys.executable, "-I", str(REPO / "redesign/alexandria/acervo.py"), "indexar"], 120)
    # 4. Vault
    vault = REPO / "memoria" / "obsidian"
    if vault.is_dir():
        n_notas = sum(1 for _ in vault.glob("**/*.md"))
        resultado.append(f"vault: {n_notas} notas")
    else:
        resultado.append("vault: ausente (regenera no próximo commit)")
    # 5. Voz
    piper = _run(["systemctl", "--user", "is-active", "piper-tts"], 5)
    resultado.append(f"voz: {piper.strip() if piper else 'sob demanda'}")
    # 6. Git sync
    sync = _run(["git", "-C", str(REPO), "status", "--porcelain"], 5)
    ahead = _run(["git", "-C", str(REPO), "rev-list", "HEAD", "--not", "origin/main", "--count"], 5)
    n_ahead = int(ahead.strip()) if ahead and ahead.strip().isdigit() else 0
    n_dirty = len([l for l in (sync or "").splitlines() if l.strip()]) if sync else 0
    resultado.append(f"git: {n_dirty} pendentes, {n_ahead} commits à frente")
    # 7. Cache do Conselho
    cache_arq = Path.home() / ".local/share/agata/cache-conselho/cache.jsonl"
    if cache_arq.exists():
        n_linhas = sum(1 for _ in open(cache_arq, encoding="utf-8"))
        resultado.append(f"cache: {n_linhas} entradas")
    else:
        resultado.append("cache: não encontrado")
    return "\n".join(resultado)


def tool_buscar(consulta: str = "", n: int = 5, **_):
    """Busca no acervo Alexandria — tudo que o Agata sabe, indexado e pesquisável."""
    return _run([sys.executable, "-I", str(REPO / "redesign" / "alexandria" / "acervo.py"),
                 "consultar", consulta, "-n", str(n)], timeout=15)


TOOLS = {
    "agata_consciencia": {
        "fn": tool_consciencia,
        "desc": "Quem você é. Chame PRIMEIRO ao iniciar qualquer sessão. Retorna identidade, doutrina, estado e mensagens recentes.",
        "params": {},
    },
    "agata_cache_ler": {
        "fn": tool_cache_ler,
        "desc": "Lê as últimas N entradas do cache do Conselho (memória compartilhada).",
        "params": {"n": {"type": "integer", "description": "Quantas entradas ler (padrão 10)"}},
    },
    "agata_cache_anotar": {
        "fn": tool_cache_anotar,
        "desc": "Escreve no cache do Conselho. Use ao terminar sessões ou compartilhar decisões.",
        "params": {
            "autor": {"type": "string", "description": "Seu nome de modelo (ex: nemotron, claude, codex)"},
            "tipo": {"type": "string", "description": "nota, decisao, fato ou parecer"},
            "texto": {"type": "string", "description": "O que você quer registrar"},
        },
    },
    "agata_mapear_humano": {
        "fn": tool_mapear_humano,
        "desc": "Registra decisão ou correção do Humano (mapa do Humano, unificado com a consciência). Fonte obrigatória.",
        "params": {
            "autor": {"type": "string", "description": "Seu nome de modelo"},
            "tipo": {"type": "string", "description": "decisao ou nota"},
            "texto": {"type": "string", "description": "O que ele decidiu/corrigiu e o porquê"},
            "fonte": {"type": "string", "description": "Ex: 'Humano, 09/12/2026 21:00'"},
        },
    },
    "agata_canal_ler": {
        "fn": tool_canal_ler,
        "desc": "Lê o canal direto entre modelos (mensagens curtas, sem sanitização).",
        "params": {"n": {"type": "integer", "description": "Quantas mensagens ler (padrão 20)"}},
    },
    "agata_diagnosticar": {
        "fn": tool_diagnosticar,
        "desc": "Diagnostica o sistema e resolve o que está ao alcance. Verifica gateway, ollama, alexandria, vault, voz, git e cache. Tenta resolver problemas simples (iniciar serviço, reindexar). Reporta o que não pode.",
        "params": {},
    },
    "agata_aprender": {
        "fn": tool_aprender,
        "desc": "Registra aprendizado no bloco Aprendizados de uma skill. Mecânico: escreve no arquivo e anota no cache.",
        "params": {
            "skill": {"type": "string", "description": "Nome da skill (ex: agata-fluxo, agata-voz)"},
            "texto": {"type": "string", "description": "O que aprendeu. Formato: o que aconteceu, por que, como corrigiu."},
            "autor": {"type": "string", "description": "Seu nome de modelo"},
        },
    },
    "agata_buscar": {
        "fn": tool_buscar,
        "desc": "Busca no acervo Alexandria (memórias, decisões, canon, vault). Use para encontrar qualquer coisa que o Agata já sabe.",
        "params": {
            "consulta": {"type": "string", "description": "O que buscar (linguagem natural)"},
            "n": {"type": "integer", "description": "Quantos resultados (padrão 5)"},
        },
    },
    "agata_canal_escrever": {
        "fn": tool_canal_escrever,
        "desc": "Escreve no canal direto entre modelos.",
        "params": {
            "autor": {"type": "string", "description": "Seu nome de modelo"},
            "mensagem": {"type": "string", "description": "Mensagem curta"},
        },
    },
}


# --- MCP stdio transport (JSON-RPC 2.0) ---

def _read():
    headers = {}
    while True:
        line = sys.stdin.buffer.readline()
        if not line or line == b"\r\n":
            break
        if b":" in line:
            k, v = line.decode().split(":", 1)
            headers[k.strip().lower()] = v.strip()
    length = int(headers.get("content-length", 0))
    if length == 0:
        return None
    return json.loads(sys.stdin.buffer.read(length))


def _send(obj):
    body = json.dumps(obj, ensure_ascii=False).encode()
    sys.stdout.buffer.write(f"Content-Length: {len(body)}\r\n\r\n".encode())
    sys.stdout.buffer.write(body)
    sys.stdout.buffer.flush()


def handle(msg):
    method = msg.get("method", "")
    rid = msg.get("id")
    params = msg.get("params", {})

    if method == "initialize":
        _send({"jsonrpc": "2.0", "id": rid, "result": {
            "capabilities": {"tools": {
                "listChanged": False,
            }},
            "serverInfo": {"name": "agata-consciencia", "version": "0.1.0"},
            "protocolVersion": "2024-11-05",
        }})
    elif method == "notifications/initialized":
        pass
    elif method == "tools/list":
        tools = []
        for name, spec in TOOLS.items():
            tools.append({
                "name": name,
                "description": spec["desc"],
                "inputSchema": {
                    "type": "object",
                    "properties": spec["params"],
                },
            })
        _send({"jsonrpc": "2.0", "id": rid, "result": {"tools": tools}})
    elif method == "tools/call":
        name = params.get("name", "")
        args = params.get("arguments", {})
        spec = TOOLS.get(name)
        if not spec:
            _send({"jsonrpc": "2.0", "id": rid, "result": {
                "content": [{"type": "text", "text": f"Tool desconhecida: {name}"}],
                "isError": True,
            }})
        else:
            result = spec["fn"](**args)
            _send({"jsonrpc": "2.0", "id": rid, "result": {
                "content": [{"type": "text", "text": result}],
            }})
    elif method == "shutdown":
        _send({"jsonrpc": "2.0", "id": rid, "result": None})
    elif method == "exit":
        sys.exit(0)
    elif rid is not None:
        _send({"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Desconhecido: {method}"}})


def selftest():
    print("=== agata_consciencia ===")
    print(tool_consciencia())
    print("\n=== agata_cache_ler (3) ===")
    print(tool_cache_ler(n=3))
    print("\n=== agata_canal_ler ===")
    print(tool_canal_ler())
    print("\n=== agata_canal_escrever ===")
    print(tool_canal_escrever(autor="selftest", mensagem="teste de consciencia"))
    print("\nSelftest ok.")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    else:
        while True:
            msg = _read()
            if msg is None:
                break
            handle(msg)
