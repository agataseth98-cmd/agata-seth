#!/usr/bin/env python3
"""P-29, portao de avaliacao antes de mudar prompt (decisao do Humano via Seth, 17/12/2026, recado 2134): AVISO, nunca falha (exit 0 sempre).
Se o commit muda, num arquivo de config/gabaritos.json, uma linha que casa com o `padrao` dele, a mensagem deve trazer `gabarito: X/N` com N>=10;
senao avisa dizendo qual gabarito rodar. So subir a FALHA com a medida de falso positivo (criterio em redesign/inovacao/AUDITORIA-7-PASSOS.md).
Uso: portao_avaliacao.py avisar MENSAGEM_ARQ   (lê o staged; usado pelo .githooks/commit-msg)
     portao_avaliacao.py historico [N]          (repete a regra nos N ultimos commits, sem alterar nada)
     portao_avaliacao.py --selftest
Limite: o hash do gabarito pedido no desenho NAO e exigido (so X/N, N>=10); mensagem de commit nao prova que a medida foi feita."""
import json
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
GAB = re.compile(r"gabarito:\s*(?:\S+\s+)?(\d+)\s*/\s*(\d+)", re.I)


def ligacoes() -> list[dict]:
    return json.loads((RAIZ / "config/gabaritos.json").read_text())


def linhas_mudadas(diff: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}; atual = None
    for l in diff.splitlines():
        if l.startswith("+++ b/"): atual = l[6:]
        elif atual and l[:1] in "+-" and not l.startswith(("+++", "---")): out.setdefault(atual, []).append(l[1:])
    return out


def avisos(diff: str, mensagem: str, lig: list[dict]) -> list[str]:
    m = GAB.search(mensagem); ok = bool(m) and int(m.group(2)) >= 10
    mud = linhas_mudadas(diff); out = []
    for x in lig:
        if any(re.search(x["padrao"], l) for l in mud.get(x["arquivo"], [])) and not ok:
            out.append(f"P-29 AVISO: {x['arquivo']} mudou o prompt ({x['nota']}) sem 'gabarito: X/N' (N>=10) na mensagem. Por que importa: prompt mudado sem medida pode piorar o que ja passava. Rode {x['gabarito']} e escreva o resultado na mensagem.")
    return out


def sh(*a: str) -> str:
    return subprocess.run(a, cwd=RAIZ, capture_output=True, text=True).stdout


def historico(n: int) -> dict:
    lig = ligacoes(); toc = av = 0; lista = []
    for h in sh("git", "log", f"-n{n}", "--format=%h").split():
        diff = sh("git", "show", "--format=", "-U0", h); msg = sh("git", "log", "-1", "--format=%B", h)
        if any(x["arquivo"] in linhas_mudadas(diff) for x in lig):
            toc += 1
            if avisos(diff, msg, lig): av += 1; lista.append(h)
    return {"commits": n, "tocam_arquivo_ligado": toc, "avisariam": av, "hashes": lista}


def selftest() -> int:
    lig = [{"arquivo": "a.py", "padrao": "prompt", "gabarito": "g.py", "nota": "n"}]
    d = "+++ b/a.py\n-x = 1\n+prompt = 'novo'\n"
    assert avisos(d, "feat: mudei", lig) and avisos(d, "feat: x\n\ngabarito: g.py 8/10", lig) == []
    assert avisos(d, "gabarito: 9/9", lig) and avisos("+++ b/a.py\n+x = 2\n", "oi", lig) == [] and avisos("+++ b/b.py\n+prompt\n", "oi", lig) == []
    assert linhas_mudadas(d) == {"a.py": ["x = 1", "prompt = 'novo'"]}
    print("selftest ok"); return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--selftest"]: sys.exit(selftest())
    if a[:1] == ["historico"]: print(json.dumps(historico(int(a[1]) if len(a) > 1 else 200))); sys.exit(0)
    if a[:1] == ["avisar"] and len(a) > 1:
        try:
            for w in avisos(sh("git", "diff", "--cached", "-U0"), Path(a[1]).read_text(errors="replace"), ligacoes()): print(w, file=sys.stderr)
        except Exception as e:  # aviso nunca pode barrar commit
            print(f"P-29: nao consegui conferir ({e})", file=sys.stderr)
        sys.exit(0)
    print(__doc__); sys.exit(2)
