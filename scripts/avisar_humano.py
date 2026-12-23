#!/usr/bin/env python3
"""Pergunta ou aprovacao para o Humano por TODOS os canais do Agata, e repete ate ele responder
(decisao do Humano, 16/12/2026: perguntas por todos os canais ate alcanca-lo; e depois: a Seth e o carteiro das perguntas).
Canais deste script: Correio (a Seth le), cache do Conselho (pendencia), notificacao de desktop (notify-send) e a fila
de perguntas abertas, que o vigia relembra no desktop a cada 15 min. O chat do Claude Code e o PushNotification sao
do modelo: ele os usa junto. Nao fala em voz (so quando o Humano pede) e nao manda WhatsApp (so o Humano aciona).
Uso: avisar_humano.py perguntar --autor A "texto" | listar | resolver ID | relembrar | --selftest"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import correio  # noqa: E402

ARQ = Path(os.environ.get("AGATA_PERGUNTAS", Path.home() / ".local/share/agata/vigia/perguntas-humano.json"))
RAIZ = Path(__file__).resolve().parents[1]
REPETE_S = 15 * 60


def carregar() -> list[dict]:
    try:
        return json.loads(ARQ.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def _gravar(itens: list[dict]) -> None:
    ARQ.parent.mkdir(parents=True, exist_ok=True)
    tmp = ARQ.with_suffix(".tmp"); tmp.write_text(json.dumps(itens, ensure_ascii=False, indent=1), encoding="utf-8"); os.chmod(tmp, 0o600)
    tmp.replace(ARQ)


def _desktop(titulo: str, texto: str) -> bool:
    try:
        return subprocess.run(["notify-send", "-u", "critical", "-a", "Agata", titulo, texto[:300]], timeout=5, capture_output=True).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def perguntar(autor: str, texto: str, canais=None) -> dict:
    """Abre a pergunta e dispara os canais. `canais` injeta os efeitos nos testes."""
    c = canais or {"correio": lambda t, a: correio.enviar(correio.URL, a, "PERGUNTA PARA O HUMANO", "PARA O HUMANO, VIA SETH (ela e o carteiro dele; Seth: leve com contexto, opcoes, recomendacao e bloqueio; a resposta dele vale so no chat do Claude Code): " + t),
                   "cache": lambda t, a: subprocess.run([sys.executable, str(RAIZ / "redesign/router/cache_conselho.py"), "anotar", "--autor", a,
                                                         "--tipo", "pendencia", "Pergunta aberta para o Humano: " + t], capture_output=True, timeout=20),
                   "desktop": lambda t, a: _desktop("Agata pergunta ao Humano", t)}
    itens = carregar()
    it = {"id": f"p{int(time.time())}", "autor": autor, "texto": texto[:1500], "aberta": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
          "ultimo_aviso": time.time(), "avisos": 1, "estado": "aberta", "canais": {}}
    for nome, f in c.items():
        try:
            f("[pergunta " + it["id"] + "] " + it["texto"], autor); it["canais"][nome] = "ok"
        except Exception as e:  # um canal fora do ar nao pode impedir os outros
            it["canais"][nome] = "falhou: " + type(e).__name__
    _gravar(itens + [it]); return it


def resolver(id_: str) -> bool:
    itens, achou = carregar(), False
    for x in itens:
        if x["id"] == id_ and x["estado"] == "aberta":
            x.update(estado="respondida", resolvida=time.strftime("%Y-%m-%dT%H:%M:%S%z")); achou = True
    if achou:
        _gravar(itens)
    return achou


def relembrar(agora: float | None = None, desktop=_desktop) -> int:
    """Chamado pelo vigia: relembra no desktop as perguntas abertas ha mais de 15 min desde o ultimo aviso."""
    agora, itens, n = agora or time.time(), carregar(), 0
    for x in itens:
        if x["estado"] == "aberta" and agora - x["ultimo_aviso"] >= REPETE_S:
            desktop("Ainda sem resposta (" + x["id"] + ")", x["texto"]); x["ultimo_aviso"] = agora; x["avisos"] += 1; n += 1
    if n:
        _gravar(itens)
    return n


def selftest() -> int:
    import tempfile
    global ARQ
    ARQ = Path(tempfile.mkdtemp(dir=Path.home() / ".cache")) / "p.json"
    feitos = []
    def quebrado(t, a): raise OSError("fora do ar")
    it = perguntar("claude", "posso sair do Google?", {"correio": lambda t, a: feitos.append(("correio", t)), "cache": quebrado,
                                                       "desktop": lambda t, a: feitos.append(("desktop", t))})
    assert [f[0] for f in feitos] == ["correio", "desktop"] and it["canais"]["cache"].startswith("falhou")  # canal caido nao barra os outros
    avisos = []
    assert relembrar(time.time() + 60, lambda *a: avisos.append(a)) == 0          # antes de 15 min nao repete
    assert relembrar(time.time() + REPETE_S + 5, lambda *a: avisos.append(a)) == 1  # depois, repete
    assert resolver(it["id"]) and relembrar(time.time() + 99999, lambda *a: avisos.append(a)) == 0  # respondida nao repete
    print("selftest ok"); return 0


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    if argv[:1] == ["perguntar"] and len(argv) >= 4 and argv[1] == "--autor":
        it = perguntar(argv[2], argv[3]); print(it["id"], it["canais"]); return 0
    if argv[:1] == ["resolver"] and len(argv) == 2:
        print("resolvida" if resolver(argv[1]) else "nao encontrada"); return 0
    if argv[:1] == ["relembrar"]:
        print(relembrar(), "relembrada(s)"); return 0
    if argv[:1] == ["listar"]:
        for x in carregar():
            print(x["estado"], x["id"], x["autor"], "avisos:", x["avisos"], "|", x["texto"][:80])
        return 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
