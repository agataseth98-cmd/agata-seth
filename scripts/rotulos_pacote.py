#!/usr/bin/env python3
"""Pacote de rotulagem para o Humano (recado 2086): escolhe MECANICAMENTE os 30 recados em aberto (regra do vigia nao decide) mais informativos e
monta o formato de resposta mais curto. So prepara e valida; nao cobra, nao envia, nao liga ao laco vivo.
Criterio de selecao (sem mostrar a resposta da regra nem a do LLM): recados em que dois modelos locais DISCORDAM no destino (a duvida e real),
1 por autor+assunto repetido (dedupe pelo inicio do texto), os mais recentes primeiro. O Humano ve so o texto.
Resposta: 1 linha por caso, 'N D U' (D = c claude|h humano|s seth|n ninguem; U = s|n urgente). Aceite: >=25 linhas validas de 30; linha invalida e ignorada e listada.
Definicao de urgente (1 frase, o Humano completa ao devolver): 'urgente = precisa de acao antes da proxima hora, sob pena de perda ou parada'.
Uso: rotulos_pacote.py montar | validar ARQUIVO | --selftest"""
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import correio
import vigia

PASTA = Path(os.environ.get("AGATA_ROTULOS", Path.home() / ".local/share/agata/rotulos"))
N_CASOS, MINIMO = 30, 25
LINHA = re.compile(r"^\s*(\d+)\s+([chsn])\s+([sn])\s*$", re.I)


def escolher(abertos: list[dict], a: dict, b: dict, n: int = N_CASOS) -> list[dict]:
    """a, b: {n: destino} de dois classificadores. Discordantes, mais recentes primeiro, 1 por inicio de texto."""
    vistos, out = set(), []
    for r in sorted(abertos, key=lambda r: -int(r["n"])):
        chave = (r["autor"], " ".join(r["texto"].split())[:60])
        if a.get(r["n"]) != b.get(r["n"]) and chave not in vistos:
            vistos.add(chave); out.append(r)
        if len(out) == n:
            break
    return out


def validar(texto: str, casos: set[int]) -> dict:
    ok, ruins = {}, []
    for l in texto.splitlines():
        if not l.strip():
            continue
        m = LINHA.match(l)
        if m and int(m.group(1)) in casos and int(m.group(1)) not in ok:
            ok[int(m.group(1))] = (m.group(2).lower(), m.group(3).lower() == "s")
        else:
            ruins.append(l.strip()[:40])
    return {"validas": len(ok), "aceito": len(ok) >= min(MINIMO, len(casos)), "ruins": ruins, "rotulos": ok}


def montar() -> Path:
    regs = correio.ler_desde(correio.URL, 0)
    auto = lambda r: str(r.get("autor", "")).lower().startswith(vigia.PROPRIOS + ("claude",))
    abertos = [r for r in regs if not auto(r) and vigia.mecanico({**r, "designacao": "", "verificado": False}) is None]
    def classe(modelo):
        vigia.MODELO = modelo; out = {}
        for r in abertos:
            try: out[r["n"]] = json.loads(vigia._ollama(vigia.prompt_destino_v1(r))).get("para", "")
            except (OSError, ValueError): out[r["n"]] = "ERRO"
        return out
    casos = escolher(abertos, classe("qwen3.5-9b-64k:latest"), classe("qwen3-30b-a3b-64k:latest"))
    PASTA.mkdir(parents=True, exist_ok=True)
    corpo = ["Rotulos: 1 linha por caso, 'N D U'. D = c (claude: trabalho tecnico) | h (so voce decide/assina) | s (para a Seth) | n (ninguem). U = s ou n (urgente?).",
             "Urgente = precisa de acao antes da proxima hora, sob pena de perda ou parada (corrija a frase se preferir).", ""]
    corpo += [f"{r['n']} | {r['autor']} | {' '.join(r['texto'].split())[:200]}" for r in casos]
    (PASTA / "pacote.txt").write_text("\n".join(corpo) + "\n")
    (PASTA / "casos.json").write_text(json.dumps([r["n"] for r in casos]))
    return PASTA / "pacote.txt"


def selftest() -> int:
    abertos = [{"n": i, "autor": "A", "texto": f"texto {i // 2}"} for i in range(1, 41)]
    a = {i: "claude" for i in range(1, 41)}; b = {i: ("seth" if i % 2 else "claude") for i in range(1, 41)}
    c = escolher(abertos, a, b, 5)
    assert len(c) == 5 and all(int(r["n"]) % 2 == 1 for r in c) and [r["n"] for r in c] == sorted((r["n"] for r in c), reverse=True)   # so discordantes, recentes primeiro
    assert len({r["texto"] for r in escolher(abertos, a, b, 99)}) == len(escolher(abertos, a, b, 99))                                    # dedupe por inicio de texto
    casos = set(range(1, 31))
    v = validar("\n".join(f"{i} {'c' if i % 2 else 'h'} {'s' if i % 5 == 0 else 'n'}" for i in range(1, 26)), casos)
    assert v["aceito"] and v["validas"] == 25 and v["rotulos"][5] == ("c", True) and not v["ruins"]
    v = validar("1 c n\n2 x n\n99 c n\n3 h\n1 h s\nlixo", casos)
    assert not v["aceito"] and v["validas"] == 1 and len(v["ruins"]) == 5          # letra invalida, caso fora do pacote, linha curta, repetido, lixo
    print("selftest ok"); return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--selftest"]:
        sys.exit(selftest())
    if a[:1] == ["montar"]:
        print(montar()); sys.exit(0)
    if a[:1] == ["validar"] and len(a) == 2:
        casos = set(json.loads((PASTA / "casos.json").read_text()))
        r = validar(Path(a[1]).read_text(), casos); r["rotulos"] = len(r["rotulos"]); print(json.dumps(r, ensure_ascii=False)); sys.exit(0)
    print(__doc__); sys.exit(2)
