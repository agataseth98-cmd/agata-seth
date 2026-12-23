#!/usr/bin/env python3
"""Entrega a um modelo, de qualquer fornecedor, o que ele precisa para ser Agata (fonte: AGATA.md).

  ser_agata.py [--nivel minimo|padrao|pleno|auto (pelo porte do --modelo)] [--saida texto|json] [--sessao ID --modelo M]
  ser_agata.py --adaptadores   # cria os arquivos finos de cada ferramenta que ainda não existem
  ser_agata.py --selftest

Níveis são cumulativos: minimo (modelo fraco/pequeno) < padrao < pleno. Sem dependência de fornecedor:
a saída é texto puro (cole como system prompt) ou JSON {"system": ...} para qualquer API."""
import json, re, subprocess, sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
NIVEIS = ("minimo", "padrao", "pleno")
# ferramenta -> arquivo de instruções que ela lê. Para escalar: uma linha por ferramenta nova.
ADAPTADORES = {".cursorrules": "Cursor", ".windsurfrules": "Windsurf",
               ".github/copilot-instructions.md": "GitHub Copilot"}


def nivel_por_porte(modelo: str) -> str:
    """auto: pelo tamanho no nome (`-4b`, `9b`, `a3b`...). Medido em 15/12/2026: abaixo de ~9B o texto não segura as regras,
    mas é o que há; sem tamanho no nome (nuvem) assume-se forte. shortcut: heurística de nome, trocar por perfil medido."""
    m = re.findall(r"(?<![a-z0-9])(\d+(?:\.\d+)?)b(?![a-z])", modelo.lower())
    if not m:
        return "pleno"
    b = max(float(x) for x in m)
    return "minimo" if b < 9 else "padrao" if b < 30 else "pleno"


def blocos(texto: str) -> dict[str, str]:
    return {m.group(1): m.group(2).strip() for m in re.finditer(r"<!-- nivel:(\w+) -->(.*?)<!-- /nivel -->", texto, re.S)}


def montar(nivel: str, texto: str, cabecalho: str = "") -> str:
    b = blocos(texto)
    partes = [b[n] for n in NIVEIS[: NIVEIS.index(nivel) + 1] if n in b]
    return "\n\n".join(([cabecalho] if cabecalho else []) + partes)


def cabecalho(sessao: str, modelo: str) -> str:
    r = subprocess.run([sys.executable, str(RAIZ / "scripts/turno.py"), "proximo", "--sessao", sessao, "--modelo", modelo],
                       capture_output=True, text=True, cwd=RAIZ)
    return ("Cabeçalho deste turno (copie como abertura): " + r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else ""


def adaptadores(raiz: Path) -> list[str]:
    feitos = []
    for rel, nome in ADAPTADORES.items():
        p = raiz / rel
        if p.exists():
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f"# Agata ({nome})\nVocê é um modelo do sistema Agata. Leia `AGATA.md` e siga o nível que couber ao seu porte; "
                     "`python3 scripts/ser_agata.py --nivel minimo` imprime o texto pronto.\n", encoding="utf-8")
        feitos.append(rel)
    return feitos


def main(a: list[str]) -> int:
    if "--selftest" in a:
        t = (RAIZ / "AGATA.md").read_text(encoding="utf-8")
        mi, pa, pl = (montar(n, t) for n in NIVEIS)
        assert len(mi) < len(pa) < len(pl) and pa.startswith(mi) and pl.startswith(pa)
        assert len(mi) <= 3500, "nível mínimo deve caber em modelo pequeno"
        assert all(f"{i}. " in mi for i in range(1, 11)), "as 10 regras do mínimo"
        assert [nivel_por_porte(x) for x in ("qwen3:4b", "qwen3.5-9b-64k", "qwen3-30b-a3b-64k", "gemini-3-flash")] == ["minimo", "padrao", "pleno", "pleno"]
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            assert len(adaptadores(Path(d))) == len(ADAPTADORES) and adaptadores(Path(d)) == []
        print(f"selftest ok (mínimo {len(mi)} · padrão {len(pa)} · pleno {len(pl)} caracteres)"); return 0
    if "--adaptadores" in a:
        print("criados:", adaptadores(RAIZ) or "nenhum (já existem)"); return 0
    nivel = a[a.index("--nivel") + 1] if "--nivel" in a else "padrao"
    if nivel == "auto":
        nivel = nivel_por_porte(a[a.index("--modelo") + 1]) if "--modelo" in a else "padrao"
    if nivel not in NIVEIS:
        print(f"nível inválido: {nivel} (use {', '.join(NIVEIS)})", file=sys.stderr); return 2
    cab = cabecalho(a[a.index("--sessao") + 1], a[a.index("--modelo") + 1]) if "--sessao" in a and "--modelo" in a else ""
    saida = montar(nivel, (RAIZ / "AGATA.md").read_text(encoding="utf-8"), cab)
    print(json.dumps({"system": saida}, ensure_ascii=False) if "--saida" in a and a[a.index("--saida") + 1] == "json" else saida)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
