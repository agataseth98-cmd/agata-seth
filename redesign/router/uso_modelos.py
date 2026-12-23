#!/usr/bin/env python3
"""uso_modelos.py — uma linha de METADADO de uso por resposta final de /v1/chat/completions.

Uso por modelo e onde ele roda (16/12/2026, pedido do Humano). Serve para saber, sem ler conversa, qual modelo
respondeu, em que hardware (GPU, CPU ou nuvem), quanto demorou e se deu certo.

Regras:
- **Só metadado.** Os campos são: ts, modelo_pedido, modelo_real, onde, latencia_s, status, fila, http. Nunca texto de
  mensagem, resposta, cabeçalho, IP ou outro conteúdo do usuário. Nome de modelo fora do padrão seguro vira "".
- **Ligado por padrão.** `SETH_USO=0` desliga.
- **Fora do repositório:** `~/.local/share/agata/uso/AAAA-MM-DD.jsonl` (`SETH_USO_DIR` troca a pasta), diretório 0700,
  arquivo 0600, uma linha por resposta, escrita sob `flock`. Horário com fuso -03:00.
- **Retenção de 30 dias:** arquivo de dia mais antigo que isso é apagado a cada gravação.
- **onde:** se o modelo é local (prefixo de `_ROTAS_LOCAIS` ou nome `nome:tag` sem barra), consulta o `/api/ps` do
  Ollama (timeout 0,5 s, cache de 5 s): gpu se size_vram > 0, cpu se 0, desconhecido se não achar o modelo ou a consulta
  falhar. Modelo externo = nuvem. Modelo local sem nome (vazio) = desconhecido.
- **Nunca derruba a resposta:** qualquer erro vira uma linha no journal e a função devolve False.
"""
from __future__ import annotations

import fcntl
import json
import os
import re
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

DIR = Path(os.environ.get("SETH_USO_DIR", os.path.expanduser("~/.local/share/agata/uso")))
RETENCAO_DIAS = 30
PS_URL = "http://127.0.0.1:11434/api/ps"
PS_TIMEOUT_S = 0.5
PS_CACHE_S = 5.0
PS_LIMITE_BYTES = 1_000_000  # a resposta do Ollama é local e pequena; o teto só evita leitura sem fim
FUSO = timezone(timedelta(hours=-3))
_RE_NOME = re.compile(r"[A-Za-z0-9._:/\-]{1,100}")
_RE_FILA = re.compile(r"seth-[a-z0-9-]{1,30}")
_RE_DIA = re.compile(r"^(\d{4}-\d{2}-\d{2})\.jsonl$")
_cache_ps: dict = {}  # {"t": instante da consulta (time.time), "dados": lista ou None}


def ligado() -> bool:
    return os.environ.get("SETH_USO", "1") != "0"


def _nome(valor) -> str:
    """Nome de modelo só se for um texto curto com caracteres de nome; qualquer outra coisa vira ''."""
    return valor if isinstance(valor, str) and _RE_NOME.fullmatch(valor) else ""


def _fila(valor) -> str:
    return valor if isinstance(valor, str) and _RE_FILA.fullmatch(valor) else ""


def _status(http: int) -> str:
    if http == 504:
        return "timeout"
    return "ok" if http < 400 else "erro"


def _consultar_ps() -> list:
    with urllib.request.urlopen(PS_URL, timeout=PS_TIMEOUT_S) as r:
        dados = json.loads(r.read(PS_LIMITE_BYTES))
    return [m for m in dados.get("models", []) if isinstance(m, dict)]


def _ps_cacheado(agora: float, buscar) -> list | None:
    """Lista do /api/ps, com cache de 5 s. None = a consulta falhou (também fica em cache, para não pesar)."""
    if _cache_ps and agora - _cache_ps["t"] < PS_CACHE_S:
        return _cache_ps["dados"]
    try:
        dados = buscar()
    except Exception:  # noqa: BLE001 — Ollama fora ou lento: 'desconhecido', sem erro para o cliente
        dados = None
    _cache_ps.clear()
    _cache_ps.update(t=agora, dados=dados)
    return dados


def _onde(modelo_real: str, locais: tuple, agora: float, buscar) -> str:
    if not modelo_real:
        return "desconhecido"
    local = modelo_real.startswith(tuple(locais)) or (":" in modelo_real and "/" not in modelo_real)
    if not local:
        return "nuvem"
    dados = _ps_cacheado(agora, buscar)
    if dados is None:
        return "desconhecido"
    nome = next((modelo_real[len(p):] for p in locais if modelo_real.startswith(p)), modelo_real)
    for m in dados:
        if nome in (m.get("name"), m.get("model")):
            return "gpu" if (m.get("size_vram") or 0) > 0 else "cpu"
    return "desconhecido"  # modelo local que não está carregado no Ollama: sem medida


def _podar(agora: float) -> None:
    limite = (datetime.fromtimestamp(agora, FUSO) - timedelta(days=RETENCAO_DIAS)).strftime("%Y-%m-%d")
    for f in DIR.iterdir():
        m = _RE_DIA.match(f.name)
        if m and m.group(1) < limite:
            f.unlink()


def gravar(modelo_pedido, modelo_real, fila, http: int, latencia_s: float, locais: tuple = (),
           agora: float | None = None, buscar=None) -> bool:
    """Acrescenta a linha de uma resposta final. Devolve True se gravou. Nunca levanta."""
    try:
        if not ligado():
            return False
        agora = time.time() if agora is None else agora
        http = int(http)
        real = _nome(modelo_real)
        linha = {
            "ts": datetime.fromtimestamp(agora, FUSO).isoformat(timespec="seconds"),
            "modelo_pedido": _nome(modelo_pedido),
            "modelo_real": real,
            "onde": _onde(real, tuple(locais), agora, buscar or _consultar_ps),
            "latencia_s": round(float(latencia_s), 3),
            "status": _status(http),
            "fila": _fila(fila),
            "http": http,
        }
        DIR.mkdir(parents=True, exist_ok=True)
        os.chmod(DIR, 0o700)
        alvo = DIR / (datetime.fromtimestamp(agora, FUSO).strftime("%Y-%m-%d") + ".jsonl")
        fd = os.open(alvo, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.write(json.dumps(linha, ensure_ascii=False) + "\n")
            f.flush()
        try:
            _podar(agora)
        except OSError as e:  # a linha já está gravada; só a poda falhou
            print(f"uso_modelos: poda não feita ({e.__class__.__name__})", file=sys.stderr, flush=True)
        return True
    except Exception as e:  # noqa: BLE001
        print(f"uso_modelos: não gravou ({e.__class__.__name__})", file=sys.stderr, flush=True)
        return False
