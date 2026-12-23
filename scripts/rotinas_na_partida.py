#!/usr/bin/env python3
"""Faz toda rotina agendada do Agata rodar também ao iniciar o sistema, com prioridade média (15/12/2026).

Para cada timer de usuário do Agata: drop-in `OnStartupSec` escalonado (não roda tudo de uma vez) e, no serviço dele,
Nice=5 + IO best-effort 4 (abaixo do uso interativo, acima de ocioso). Idempotente. Reverter: --reverter.
  rotinas_na_partida.py [--aplicar] [--reverter] [--base-min 3] [--passo-min 3]   (sem flag: só mostra o plano)"""
import subprocess, sys
from pathlib import Path

USUARIO = Path.home() / ".config/systemd/user"
NOME = "na-partida.conf"
TIMER = "[Timer]\nOnStartupSec=\nOnStartupSec={min}min\nPersistent=true\n"
SERVICO = "[Service]\nNice=5\nIOSchedulingClass=best-effort\nIOSchedulingPriority=4\n"


def timers() -> list[str]:
    r = subprocess.run(["systemctl", "--user", "list-timers", "--all", "--no-legend"], capture_output=True, text=True)
    return sorted({p for l in r.stdout.splitlines() for p in l.split() if p.startswith("agata-") and p.endswith(".timer")})


def ja_na_partida(t: str) -> bool:
    c = subprocess.run(["systemctl", "--user", "cat", t], capture_output=True, text=True).stdout
    return any(l.startswith(("OnBootSec=", "OnStartupSec=")) and l.split("=", 1)[1].strip() for l in c.splitlines())


def plano(base: int, passo: int) -> list[tuple[str, int | None]]:
    """(timer, minutos após a partida). None = o timer já roda na partida por conta própria: só ganha a prioridade."""
    novos = [t for t in timers() if not ja_na_partida(t)]
    return [(t, base + passo * novos.index(t) if t in novos else None) for t in timers()]


def main(a: list[str]) -> int:
    g = lambda k, d: int(a[a.index(k) + 1]) if k in a else d
    base, passo = g("--base-min", 3), g("--passo-min", 3)
    p = plano(base, passo)
    for t, m in p:
        print(f"{t}: " + (f"OnStartupSec={m}min" if m else "já roda na partida") + f" + Nice=5 no {t[:-6]}.service")
    if "--reverter" in a:
        for t, _ in p:
            for unidade in (t, t[:-6] + ".service"):
                f = USUARIO / f"{unidade}.d" / NOME
                if f.exists():
                    f.rename(f.with_suffix(".conf.revertido"))
        subprocess.run(["systemctl", "--user", "daemon-reload"]); print("revertido"); return 0
    if "--aplicar" not in a:
        print("(plano; use --aplicar para gravar)"); return 0
    for t, m in p:
        for unidade, txt in (((t, TIMER.format(min=m)),) if m else ()) + ((t[:-6] + ".service", SERVICO),):
            d = USUARIO / f"{unidade}.d"; d.mkdir(parents=True, exist_ok=True); (d / NOME).write_text(txt, encoding="utf-8")
    subprocess.run(["systemctl", "--user", "daemon-reload"]); print("aplicado"); return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
