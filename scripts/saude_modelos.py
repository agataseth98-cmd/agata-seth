#!/usr/bin/env python3
"""saude_modelos.py — quais modelos estao ativos e, se nao, por que (16/12/2026). So biblioteca padrao.

Estado em ~/.local/share/agata/saude-modelos.json (AGATA_SAUDE_ARQ). Toda chamada do convocar grava o resultado aqui
(registrar); `sondar` faz uma chamada minima a cada modelo cadastrado; `ver` mostra o quadro. Sem texto de usuario:
so id, estado, motivo, codigo HTTP, tempos.

  saude_modelos.py sondar [--para id1,id2|todos] [--timeout 40]
  saude_modelos.py ver
"""
import argparse
import fcntl
import json
import os
import sys
import threading
import time
import urllib.error
from pathlib import Path

ARQ = Path(os.environ.get("AGATA_SAUDE_ARQ", Path.home() / ".local/share/agata/saude-modelos.json"))


def classificar(erro: BaseException) -> tuple[str, int | None]:
    """(motivo legivel, codigo HTTP). O motivo diz a causa provavel; o codigo diz o que foi medido."""
    if isinstance(erro, urllib.error.HTTPError):
        c = erro.code
        causa = {404: "removido ou renomeado no provedor", 410: "descontinuado pelo provedor",
                 429: "cota ou limite de taxa esgotado", 401: "credencial recusada", 403: "credencial recusada",
                 400: "pedido recusado pelo provedor", 529: "provedor sobrecarregado",
                 503: "provedor indisponivel", 502: "provedor indisponivel", 504: "provedor sem resposta",
                 500: "erro interno do provedor"}.get(c)
        return (causa or f"erro HTTP {c}"), c
    if isinstance(erro, TimeoutError) or "timed out" in str(erro):
        return "sem resposta no prazo (lento ou travado)", None
    if isinstance(erro, (urllib.error.URLError, ConnectionError)):
        return "servico fora do ar (gateway ou Ollama parado)", None
    return f"falha nao classificada ({erro.__class__.__name__})", None


_TRAVA = threading.Lock()  # entre threads do mesmo processo; o flock abaixo cobre processos diferentes


def carregar() -> dict:
    try:
        return json.loads(ARQ.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def registrar(id_: str, modelo: str, erro: BaseException | None, s: float) -> None:
    """Chamada ok => ativo; falha => inativo com motivo. Nunca derruba quem chama."""
    try:
        ARQ.parent.mkdir(parents=True, exist_ok=True)
        with _TRAVA, open(ARQ.with_suffix(".lock"), "w") as trava:
            fcntl.flock(trava, fcntl.LOCK_EX)
            _gravar(id_, modelo, erro, s)
    except Exception:  # saude e observacao: nunca pode quebrar a chamada que observa
        pass


def _gravar(id_: str, modelo: str, erro: BaseException | None, s: float) -> None:
    est = carregar()
    agora = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    e = est.get(id_, {"modelo": modelo, "falhas_seguidas": 0})
    e["modelo"] = modelo
    if erro is None:
        e.update(estado="ativo", motivo="respondeu", http=None, ultimo_ok=agora, falhas_seguidas=0,
                 desde=e["desde"] if e.get("estado") == "ativo" and e.get("desde") else agora, latencia_s=round(s, 1))
    else:
        motivo, http = classificar(erro)
        e.update(estado="inativo", motivo=motivo, http=http, ultima_falha=agora, latencia_s=round(s, 1),
                 falhas_seguidas=e.get("falhas_seguidas", 0) + 1,
                 desde=e["desde"] if e.get("estado") == "inativo" and e.get("desde") else agora)
    est[id_] = e
    tmp = ARQ.with_suffix(".tmp")
    tmp.write_text(json.dumps(est, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.chmod(0o600)
    os.replace(tmp, ARQ)


def quadro(est: dict) -> str:
    if not est:
        return "sem registro: rode `saude_modelos.py sondar`"
    linhas = [f"{'modelo':<40} {'estado':<8} {'seguidas':<8} motivo (desde)"]
    for id_, e in sorted(est.items(), key=lambda kv: (kv[1]["estado"] == "ativo", kv[0])):
        cod = f" [HTTP {e['http']}]" if e.get("http") else ""
        linhas.append(f"{id_[:40]:<40} {e['estado']:<8} {e.get('falhas_seguidas', 0):<8} {e['motivo']}{cod} ({e.get('desde', '?')[:16]})")
    return "\n".join(linhas)


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="saude_modelos.py")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sondar")
    s.add_argument("--para", default="todos")
    s.add_argument("--timeout", type=float, default=40)
    sub.add_parser("ver")
    a = p.parse_args(argv)
    if a.cmd == "sondar":
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import convocar  # so aqui: convocar importa este modulo para registrar
        alvos = convocar.escolher(convocar.carregar(), a.para)
        convocar.rodar(alvos, "Responda apenas: ok", a.timeout)  # cada chamada ja se registra
    print(quadro(carregar()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
