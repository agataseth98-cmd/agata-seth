#!/usr/bin/env python3
"""Gera .opencode/agent/<nome>.md a partir de .claude/agents/agata-*.md (fonte unica).

Uso: gerar_opencode_agentes.py [--conferir | --selftest]
O corpo do agente fica inalterado; o frontmatter vira o do OpenCode, com o modelo vindo do mapa de capacidade.
"""
import json
import re
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
FERRAMENTAS = {"read": "Read", "edit": "Edit", "write": "Write", "bash": "Bash", "grep": "Grep", "glob": "Glob"}


def capacidade(nome: str) -> str:
    if nome in ("agata-dev", "agata-spec"):
        return "codigo"
    if nome == "agata-revisor" or nome.startswith("agata-inov-"):
        return "revisao"
    return "exploracao"  # agata-ci, agata-pesq-* e qualquer outro agente de leitura


def separar(texto: str) -> tuple[dict, str]:
    m = re.match(r"---\n(.*?)\n---\n(.*)\Z", texto, re.S)
    if not m:
        raise ValueError("sem frontmatter")
    meta = {}
    for linha in m.group(1).splitlines():
        k, _, v = linha.partition(":")
        meta[k.strip()] = v.strip()
    return meta, m.group(2)


def gerar(texto: str, mapa: dict) -> str:
    meta, corpo = separar(texto)
    nome = meta["name"]
    tools = {t.strip() for t in meta.get("tools", "").split(",")}
    mapa_tools = "\n".join(f"  {k}: {'true' if v in tools else 'false'}" for k, v in FERRAMENTAS.items())
    modelo = mapa[capacidade(nome)]["modelo"]
    return (f"---\ndescription: {json.dumps(meta['description'], ensure_ascii=False)}\nmode: all\n"
            f"model: {modelo}\ntools:\n{mapa_tools}\n  webfetch: false\n---\n{corpo}")


def esperado(raiz: Path) -> dict:
    mapa = json.loads((raiz / "config/opencode/capacidade-modelos.json").read_text())
    saida = {}
    for f in sorted((raiz / ".claude/agents").glob("agata-*.md")):
        saida[f.name] = gerar(f.read_text(), mapa)
    return saida


def conferir(raiz: Path) -> int:
    ruins = [n for n, t in esperado(raiz).items()
             if not (raiz / ".opencode/agent" / n).is_file() or (raiz / ".opencode/agent" / n).read_text() != t]
    for n in ruins:
        print(f"desatualizado: .opencode/agent/{n}", file=sys.stderr)
    return 1 if ruins else 0


def escrever(raiz: Path) -> int:
    pasta = raiz / ".opencode/agent"
    pasta.mkdir(parents=True, exist_ok=True)
    esp = esperado(raiz)
    for n, t in esp.items():
        (pasta / n).write_text(t)
    print(f"{len(esp)} agentes gerados em {pasta}")
    return 0


def selftest() -> int:
    mapa = {c: {"modelo": f"p/{c}"} for c in ("codigo", "revisao", "exploracao", "ci")}
    fonte = "---\nname: agata-dev\ndescription: faz: coisas\ntools: Read, Edit, Bash\nmodel: haiku\n---\n\nCorpo.\n- item\n"
    out = gerar(fonte, mapa)
    assert out.endswith("---\n\nCorpo.\n- item\n") and "model: p/codigo" in out
    assert "  edit: true" in out and "  write: false" in out and "  webfetch: false" in out
    assert [capacidade(n) for n in ("agata-spec", "agata-inov-critico", "agata-revisor", "agata-ci", "agata-pesq-rea")] == \
        ["codigo", "revisao", "revisao", "exploracao", "exploracao"]
    with tempfile.TemporaryDirectory() as d:
        r = Path(d)
        (r / ".claude/agents").mkdir(parents=True); (r / "config/opencode").mkdir(parents=True)
        (r / ".claude/agents/agata-dev.md").write_text(fonte)
        (r / "config/opencode/capacidade-modelos.json").write_text(json.dumps(mapa))
        assert conferir(r) == 1
        escrever(r)
        assert conferir(r) == 0
    print("selftest ok")
    return 0


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    return conferir(RAIZ) if "--conferir" in argv else escrever(RAIZ)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
