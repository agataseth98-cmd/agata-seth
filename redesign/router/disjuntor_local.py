#!/usr/bin/env python3
"""Disjuntor da rota local por modelo (16/12/2026). Estado só em memória.

- Após N estouros de prazo (ou falha de conexão) SEGUIDOS da rota local de um modelo, o modelo é pulado por COOLDOWN
  segundos: o gateway vai direto à fila de sempre, sem esperar o prazo de novo a cada pedido.
- Passado o cooldown, UM pedido é a prova (meio-aberto): se responder, fecha e zera; se falhar, reabre por novo cooldown.
- Um sucesso com o disjuntor fechado zera a contagem.
- Não persiste, não toca decisoes.jsonl (só o Humano altera o painel). Reiniciar o gateway fecha tudo.
- SETH_DISJUNTOR_LOCAL=0 desliga; SETH_DISJUNTOR_N e SETH_DISJUNTOR_COOLDOWN_S ajustam (valor inválido = padrão).
- Cada abertura, reabertura e fechamento sai em UMA linha no stderr, só com modelo, N e cooldown.
"""
from __future__ import annotations

import os
import sys
import threading
import time

N_PADRAO = 3
COOLDOWN_PADRAO = 600.0


def ligado() -> bool:
    return os.environ.get("SETH_DISJUNTOR_LOCAL") != "0"


def _env_num(nome: str, padrao, tipo):
    try:
        valor = tipo(os.environ.get(nome, padrao))
    except (TypeError, ValueError):
        return padrao
    return valor if valor > 0 else padrao


class Disjuntor:
    def __init__(self, n: int | None = None, cooldown: float | None = None, relogio=time.monotonic):
        self.n = n if n is not None else _env_num("SETH_DISJUNTOR_N", N_PADRAO, int)
        self.cooldown = float(cooldown) if cooldown is not None else _env_num(
            "SETH_DISJUNTOR_COOLDOWN_S", COOLDOWN_PADRAO, float)
        self._relogio = relogio
        self._trava = threading.Lock()
        # modelo -> {"falhas": int, "aberto_ate": float|None, "sonda_ate": float|None}
        # aberto_ate None = fechado. sonda_ate = prova em curso (expira sozinha para não travar o modelo).
        self._estado: dict[str, dict] = {}

    def _log(self, acao: str, modelo: str) -> None:
        print(f"disjuntor local: {acao} modelo={modelo} n={self.n} cooldown={int(self.cooldown)}s",
              file=sys.stderr, flush=True)

    @staticmethod
    def _valida(modelo) -> str:
        if not isinstance(modelo, str) or not modelo:
            raise TypeError("modelo do disjuntor precisa ser texto não vazio")
        return modelo

    def permitir(self, modelo: str) -> bool:
        """True = pode tentar a rota local agora. Com o meio-aberto, a chamada que recebe True é a prova."""
        modelo = self._valida(modelo)
        if not ligado():
            return True
        with self._trava:
            e = self._estado.get(modelo)
            if e is None or e["aberto_ate"] is None:
                return True
            agora = self._relogio()
            if agora < e["aberto_ate"]:
                return False
            if e["sonda_ate"] is not None and agora < e["sonda_ate"]:
                return False  # já há uma prova em curso
            e["sonda_ate"] = agora + self.cooldown
            return True

    def registrar_falha(self, modelo: str) -> None:
        modelo = self._valida(modelo)
        with self._trava:
            e = self._estado.setdefault(modelo, {"falhas": 0, "aberto_ate": None, "sonda_ate": None})
            agora = self._relogio()
            if e["aberto_ate"] is not None:
                if e["sonda_ate"] is not None and agora >= e["aberto_ate"]:  # a prova falhou: reabre
                    e["aberto_ate"] = agora + self.cooldown
                    e["sonda_ate"] = None
                    self._log("reabre (prova falhou)", modelo)
                return  # falha tardia de pedido que começou antes de abrir: não estende o cooldown
            e["falhas"] += 1
            if e["falhas"] >= self.n:
                e["aberto_ate"] = agora + self.cooldown
                e["sonda_ate"] = None
                self._log("abre", modelo)

    def registrar_sucesso(self, modelo: str) -> None:
        modelo = self._valida(modelo)
        with self._trava:
            e = self._estado.get(modelo)
            if e is None:
                return
            if e["aberto_ate"] is None:
                e["falhas"] = 0
                return
            if e["sonda_ate"] is None:
                return  # sucesso tardio de pedido de antes de abrir: não fecha
            del self._estado[modelo]
            self._log("fecha (prova respondeu)", modelo)


DISJUNTOR = Disjuntor()


def permitir(modelo: str) -> bool:
    return DISJUNTOR.permitir(modelo)


def registrar_falha(modelo: str) -> None:
    DISJUNTOR.registrar_falha(modelo)


def registrar_sucesso(modelo: str) -> None:
    DISJUNTOR.registrar_sucesso(modelo)
