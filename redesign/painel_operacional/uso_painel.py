"""Quem responde agora (16/12/2026): leitura só do registro de uso (JSONL por dia), para GET /api/uso.

Só lê os campos da lista fechada CAMPOS; texto de conversa nunca entra. Linha corrompida ou fora do formato
é ignorada. Arquivo ausente ou ilegível vira state "vazio", nunca erro.
"""
from __future__ import annotations

import json
import os
import statistics
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCHEMA_VERSION = 1
ULTIMOS_MAX = 20
JANELA = timedelta(hours=24)
DIAS_LIDOS = 3  # hoje e dois dias antes: cobre a janela de 24 h com folga de fuso
ONDE = ("gpu", "cpu", "nuvem", "desconhecido")
STATUS = ("ok", "timeout", "erro")
TEXTO_MAX = 80  # nomes de modelo e campos curtos são cortados; não há campo livre
CAMPOS_TEXTO = ("modelo_pedido", "modelo_real")


def diretorio() -> Path:
    env = os.environ.get("SETH_USO_DIR")
    return Path(env) if env else Path.home() / ".local" / "share" / "agata" / "uso"


def _numero(v, inteiro: bool = False):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return int(v) if inteiro else round(float(v), 3)


def _registro(texto: str) -> dict | None:
    """Uma linha do JSONL, só com os campos conhecidos; None se a linha não serve."""
    try:
        bruto = json.loads(texto)
        ts = datetime.fromisoformat(bruto["ts"])
    except (ValueError, KeyError, TypeError):
        return None
    if not isinstance(bruto, dict) or ts.tzinfo is None or bruto.get("status") not in STATUS:
        return None
    real = bruto.get("modelo_real")
    if not isinstance(real, str) or not real:
        return None
    reg = {"ts": ts, "onde": bruto.get("onde") if bruto.get("onde") in ONDE else "desconhecido",
           "status": bruto["status"], "latencia_s": _numero(bruto.get("latencia_s")),
           "fila": _numero(bruto.get("fila"), inteiro=True), "http": _numero(bruto.get("http"), inteiro=True)}
    for campo in CAMPOS_TEXTO:
        valor = bruto.get(campo)
        reg[campo] = valor[:TEXTO_MAX] if isinstance(valor, str) else None
    reg["modelo_real"] = real[:TEXTO_MAX]
    return reg


def _ler_dia(caminho: Path) -> list[dict]:
    try:
        linhas = caminho.read_bytes().decode("utf-8", "replace").splitlines()
    except OSError:
        return []
    return [r for r in (_registro(l) for l in linhas if l.strip()) if r is not None]


def _vazio(agora: datetime) -> dict:
    return {"schema_version": SCHEMA_VERSION, "state": "vazio", "observed_at": agora.isoformat(timespec="seconds"),
            "ultimos": [], "por_modelo": []}


def estado(agora: datetime | None = None) -> dict:
    agora = agora or datetime.now(timezone.utc)
    base = diretorio()
    registros: list[dict] = []
    for d in range(DIAS_LIDOS):
        dia = (agora - timedelta(days=d)).date()
        registros += _ler_dia(base / f"{dia.isoformat()}.jsonl")
    if not registros:
        return _vazio(agora)
    registros.sort(key=lambda r: r["ts"], reverse=True)
    ultimos = [{"ts": r["ts"].isoformat(timespec="seconds"), "modelo_pedido": r["modelo_pedido"],
                "modelo_real": r["modelo_real"], "onde": r["onde"], "latencia_s": r["latencia_s"],
                "status": r["status"], "fila": r["fila"], "http": r["http"]} for r in registros[:ULTIMOS_MAX]]
    recentes = [r for r in registros if agora - r["ts"] <= JANELA]
    por_modelo = []
    for modelo in dict.fromkeys(r["modelo_real"] for r in recentes):  # ordem: o mais recente primeiro
        grupo = [r for r in recentes if r["modelo_real"] == modelo]
        ultimo = grupo[0]  # recentes já está do mais novo para o mais velho
        lats = [r["latencia_s"] for r in grupo if r["latencia_s"] is not None]
        por_modelo.append({"modelo_real": modelo, "onde": ultimo["onde"], "n": len(grupo),
                           "n_erro": sum(1 for r in grupo if r["status"] != "ok"),
                           "latencia_p50_s": round(statistics.median(lats), 3) if lats else None,
                           "latencia_ultima_s": ultimo["latencia_s"],
                           "ultimo_ts": ultimo["ts"].isoformat(timespec="seconds")})
    return {"schema_version": SCHEMA_VERSION, "state": "ok", "observed_at": agora.isoformat(timespec="seconds"),
            "ultimos": ultimos, "por_modelo": por_modelo}
