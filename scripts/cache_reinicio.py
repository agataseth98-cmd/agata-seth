#!/usr/bin/env python3
"""Reinício do cache do Conselho a cada 15 dias ((849)): o que é importante vai para a memória quente e o resto antigo é arquivado.

  preparar            grava a seleção (decisões antigas) para o Humano marcar; não muda nada
  aplicar SELECAO     acrescenta as marcadas [x] em MEMÓRIAS.md e move as entradas antigas para o arquivo local. Nada é apagado.
  --selftest"""
import datetime as dt
import fcntl
import re
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "redesign/router"))
import cache_conselho as c  # noqa: E402

MARCA = "<!-- ENTRADAS-NOVAS:AQUI"


def antigas(hoje: dt.date, dias: int = 15) -> list[dict]:
    corte = (hoje - dt.timedelta(days=dias)).isoformat()
    return [r for r in c.ler(0) if r["ts"][:10] < corte]


def preparar(saida: Path, hoje: dt.date) -> int:
    velhas = antigas(hoje)
    linhas = [f"# Seleção para a memória quente: {len(velhas)} entradas saem do cache (até {velhas[-1]['ts'][:10]}, n={velhas[-1]['n']}).",
              "# [x] vai para MEMÓRIAS.md; [ ] fica só no arquivo. Marque ou desmarque e rode `aplicar`.", ""] if velhas else []
    for r in velhas:
        fonte = (r.get("fonte") or "").lower()
        if r["tipo"] == "decisao" and ("humano" in fonte or "humano" in r["texto"][:200].lower()):
            linhas.append(f"- [{'x' if 'humano' in fonte else ' '}] c{r['n']} {r['ts'][:10]}: {' '.join(r['texto'].split())[:160]}")
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return len(velhas)


def aplicar(selecao: Path, memorias: Path, hoje: dt.date) -> tuple[int, int]:
    texto = selecao.read_text(encoding="utf-8")
    ate = int(re.search(r"n=(\d+)\)", texto).group(1))
    marcadas = [ln[6:] for ln in texto.splitlines() if ln.lower().startswith("- [x] ")]
    ok, _, motivo = c.verificar()
    if not ok:
        raise SystemExit("cache: " + motivo)
    with c.ARQ.with_suffix(".lock").open("a") as trava:
        fcntl.flock(trava, fcntl.LOCK_EX)
        linhas = c._linhas()
        fora = [ln for ln in linhas if c.json.loads(ln)["n"] <= ate]
        fica = linhas[len(fora):]
        if not fora or not fica:
            raise SystemExit("nada a arquivar (ou o cache ficaria vazio)")
        mem = memorias.read_text(encoding="utf-8")
        i = mem.index("\n", mem.index(MARCA)) + 1
        n = max(int(x) for x in re.findall(r"^\((\d+)\) ", mem, re.M)) + 1
        arq = c.ARQ.with_name(f"cache-arquivo-{hoje:%Y%m%d}.jsonl")
        if arq.exists():
            raise SystemExit(f"{arq} já existe")
        arq.write_bytes(b"\n".join(fora) + b"\n")
        arq.chmod(0o600)
        entrada = (f"\n({n}) DIÁRIO — {hoje:%d/%m/%Y} · **Reinício do cache do Conselho (849): {len(fora)} entradas arquivadas em {arq.name}; "
                   f"{len(marcadas)} decisões selecionadas.**\n\n" + "".join(f"- {m}\n" for m in marcadas))
        memorias.write_text(mem[:i] + entrada + mem[i:], encoding="utf-8")
        base = c.ARQ.with_suffix(".base")
        base.write_text(c._sha(fora[-1]), encoding="utf-8")
        tmp = c.ARQ.with_suffix(".tmp")
        tmp.write_bytes(b"\n".join(fica) + b"\n")
        tmp.chmod(0o600)
        tmp.replace(c.ARQ)
    return len(fora), len(marcadas)


def selftest() -> None:
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        c.ARQ, c.LISTA_P20 = d / "cache.jsonl", d / "p20"
        for t in ("velha um", "velha dois"):
            c.anotar("a", t, "decisao", "Humano, chat")
        mem = d / "M.md"
        mem.write_text(f"cab\n{MARCA} -->\n\n(7) DIÁRIO — x\n", encoding="utf-8")
        futuro = dt.date.today() + dt.timedelta(days=30)
        assert preparar(d / "s.md", futuro) == 2
        c.anotar("a", "nova", "fato")
        assert aplicar(d / "s.md", mem, futuro) == (2, 2)
        assert c.verificar()[0] and [r["texto"] for r in c.ler(0)] == ["nova"]
        c.anotar("a", "depois", "fato")
        assert c.verificar()[0] and c.ler(1)[0]["n"] == 4
        t = mem.read_text(encoding="utf-8")
        assert "(8) DIÁRIO" in t and "velha um" in t and t.index("(8)") < t.index("(7)")
    print("selftest: OK")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["--selftest"]:
        selftest()
    elif a[:1] == ["preparar"]:
        s = Path.home() / f".local/share/agata/cache-conselho/selecao-{dt.date.today():%Y%m%d}.md"
        print(preparar(s, dt.date.today()), "entradas antigas; seleção em", s)
    elif a[:1] == ["aplicar"] and len(a) == 2:
        print("arquivadas, selecionadas:", aplicar(Path(a[1]), RAIZ / "MEMÓRIAS.md", dt.date.today()))
    else:
        raise SystemExit(__doc__)
