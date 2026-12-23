#!/usr/bin/env python3
"""Gabarito de DX para spec de feature grande (fila melhoria:sdd-spec-feature-grande, recado 2214, ideia 3: DX.md = simplicidade da interface).
Confere `<componente>/spec/DX.md` contra o modelo `redesign/sdd_flow/templates/DX.md`: secoes Superficie (1 a 5 itens '- '), Exemplo minimo (1 bloco de codigo de ate 3 linhas),
Defaults (nao vazia), Erros (cada item com '->' dizendo o que fazer; 1 ou mais), Reversao (nao vazia). Sai com 1 e lista as lacunas; so le arquivos.
CRITERIO declarado ANTES (17/12/2026): o gabarito vale se (a) o DX.md de um componente REAL passa, (b) 3 DX.md quebrados de proposito falham cada um pela lacuna certa
(controle negativo no --selftest) e (c) o DX.md nao quebra a ancora do componente. Uso: dx_check.py COMPONENTE | --selftest"""
import re
import sys
from pathlib import Path


def secao(texto: str, nome: str) -> str | None:
    m = re.search(rf"^## {re.escape(nome)}\s*$(.*?)(?=^## |\Z)", texto, re.M | re.S)
    return m.group(1).strip() if m else None


def verificar(texto: str) -> list[str]:
    g = []
    s = secao(texto, "Superficie")
    itens = [l for l in (s or "").splitlines() if l.startswith("- ")]
    if not 1 <= len(itens) <= 5: g.append(f"Superficie: {len(itens)} itens (precisa de 1 a 5; o resto e interno)")
    e = secao(texto, "Exemplo minimo")
    blocos = re.findall(r"```[a-z]*\n(.*?)```", e or "", re.S)
    if len(blocos) != 1 or not 1 <= len([l for l in blocos[0].splitlines() if l.strip()]) <= 3: g.append("Exemplo minimo: precisa de 1 bloco de codigo com 1 a 3 linhas")
    for nome in ("Defaults", "Reversao"):
        if not (secao(texto, nome) or "").strip(): g.append(f"{nome}: ausente ou vazia")
    er = [l for l in (secao(texto, "Erros") or "").splitlines() if l.startswith("- ")]
    if not er: g.append("Erros: nenhum item")
    g += [f"Erros: item sem '->' (diga o que fazer): {l[:50]}" for l in er if "->" not in l]
    return g


def selftest() -> int:
    ok = "## Superficie\n- `a`: faz a\n## Exemplo minimo\n```bash\na x\n```\n## Defaults\nsem opcao\n## Erros\n- `falhou` -> rode b\n## Reversao\ngit revert\n"
    assert verificar(ok) == []
    assert any("Superficie" in x for x in verificar(ok.replace("- `a`: faz a", "".join(f"- `c{i}`: x\n" for i in range(6)))))          # 6 itens
    assert any("Exemplo" in x for x in verificar(ok.replace("a x\n", "a\nb\nc\nd\n")))                                                      # 4 linhas
    assert any("sem '->'" in x for x in verificar(ok.replace("-> rode b", "e pronto")))                                                   # erro sem acao
    mod = (Path(__file__).resolve().parents[1] / "redesign/sdd_flow/templates/DX.md").read_text()
    assert verificar(mod) == []                                                                                                         # o proprio modelo passa
    print("selftest ok"); return 0


if __name__ == "__main__":
    if "--selftest" in sys.argv: sys.exit(selftest())
    if len(sys.argv) != 2: print(__doc__); sys.exit(2)
    f = Path(sys.argv[1]) / "spec" / "DX.md"
    if not f.exists(): print(f"{f}: nao existe"); sys.exit(1)
    g = verificar(f.read_text(encoding="utf-8"))
    print("\n".join(g) if g else "DX: OK"); sys.exit(1 if g else 0)
