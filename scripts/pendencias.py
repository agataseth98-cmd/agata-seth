#!/usr/bin/env python3
"""Fila unica de pendencias, so leitura: junta fila de correcao, impedimentos (e falhas em contagem) e perguntas abertas ao Humano
(recado 1773, passo 4). Nao grava nada; cada lista continua sendo dona do seu arquivo.
Uso: pendencias.py [--json] | --selftest"""
import hashlib
import json
import sys
import tempfile
import time
from pathlib import Path

import avisar_humano
import fila_correcao
import impedimentos


def juntar(fila: list[dict], imp: list[dict], perguntas: list[dict]) -> list[dict]:
    out = [{"tipo": "pergunta", "id": p["id"], "texto": p["texto"][:90], "desde": p.get("aberta"), "dono": "Humano"}
           for p in perguntas if p.get("estado") == "aberta"]
    out += [{"tipo": "impedimento", "id": f"{x['modelo']}/{x['funcao']}", "texto": f"{x['erro'][:60]} | substituto: {x.get('substituto') or 'nenhum'}",
             "desde": x.get("desde"), "dono": "Claude"} for x in imp if x["estado"] == "impedido"]
    out += [{"tipo": "falha", "id": f"{x['modelo']}/{x['funcao']}", "texto": f"{len(x['evidencias'])} de {impedimentos.LIMITE_FALHAS} evidencias",
             "desde": None, "dono": "Claude"} for x in imp if x["estado"] == "falha"]
    # id 'decisao:*' = decisao maior que so o Humano toma; sobe separada das correcoes do sistema (papel da Seth: trazer so a decisao maior)
    # origem 'bloqueio:*' = parada completa registrada (motivo, o que falta, quem decide, caminho de volta no texto): o vigia nao cutuca por ela
    tipo = lambda o: "bloqueio" if o.startswith("bloqueio:") else "decisao" if o.startswith("decisao:") else "correcao"
    out += [{"tipo": tipo(x.get("origem", "")), "id": x["id"], "texto": f"{x['erro'][:70]} (x{x['ocorrencias']})",
             "desde": x.get("aberto_em"), "dono": "Claude" if tipo(x.get("origem", "")) == "correcao" else "Humano"}
            for x in fila if x["estado"] == "aberto"]
    return out


def assinaturas(pasta: Path | None = None, agora: float | None = None, dias: int = 7) -> list[dict]:
    """Pacotes esperando a assinatura do Humano: propostas/*.diff recentes sem APROVADO-<nome>. Mostra o comando e o hash; nunca assina.
    shortcut: 7 dias, para nao listar proposta velha e esquecida; upgrade quando houver estado 'superada' lido do arquivo."""
    pasta = pasta or Path(__file__).resolve().parents[1] / "propostas"
    agora = agora or time.time()
    out = []
    for d in sorted(pasta.glob("*.diff")) if pasta.exists() else []:
        if (pasta / f"APROVADO-{d.stem}").exists() or agora - d.stat().st_mtime > dias * 86400:
            continue
        out.append({"tipo": "assinatura", "id": d.stem, "texto": f'bash scripts/aprovar.sh {d.stem} "motivo" | sha256 {hashlib.sha256(d.read_bytes()).hexdigest()}',
                    "desde": d.stat().st_mtime, "dono": "Humano"})
    return out


def coletar() -> list[dict]:
    return juntar(fila_correcao.carregar(), impedimentos.carregar(), avisar_humano.carregar()) + assinaturas()


def resumo(itens: list[dict], limite: int = 1500) -> str:
    return "; ".join(f"{x['tipo']} {x['id']}: {x['texto']}" for x in itens)[:limite] or "nenhuma"


def selftest() -> int:
    r = juntar([{"id": "a", "estado": "aberto", "erro": "e", "ocorrencias": 2, "aberto_em": 1}, {"id": "b", "estado": "fechado", "erro": "e", "ocorrencias": 1},
                {"id": "h1", "origem": "decisao:x", "estado": "aberto", "erro": "d", "ocorrencias": 1, "aberto_em": 2}],
               [{"modelo": "m", "funcao": "codigo", "estado": "impedido", "erro": "x"}, {"modelo": "n", "funcao": "revisao", "estado": "falha", "evidencias": ["1"]},
                {"modelo": "o", "funcao": "ci", "estado": "liberado", "erro": "y"}],
               [{"id": "p1", "texto": "q", "estado": "aberta"}, {"id": "p2", "texto": "r", "estado": "respondida"}])
    assert [x["tipo"] for x in r] == ["pergunta", "impedimento", "falha", "correcao", "decisao"] and r[-1]["dono"] == "Humano", r
    d = Path(tempfile.mkdtemp(dir=Path.home() / ".cache"))
    (d / "a.diff").write_text("x"); (d / "b.diff").write_text("y"); (d / "APROVADO-b").write_text("ok")
    (d / "velho.diff").write_text("z"); import os; os.utime(d / "velho.diff", (1, 1))
    a = assinaturas(d)
    assert [x["id"] for x in a] == ["a"] and a[0]["texto"].endswith(hashlib.sha256(b"x").hexdigest()) and a[0]["dono"] == "Humano", a
    import shutil; shutil.rmtree(d, ignore_errors=True)  # sem residuo
    print("selftest ok"); return 0


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    itens = coletar()
    if "--json" in argv:
        print(json.dumps(itens, ensure_ascii=False, indent=1))
    else:
        for x in itens:
            print(f"{x['tipo']:<12} {x['dono']:<7} {x['id'][:42]:<42} {x['texto']}")
        print(f"{len(itens)} pendencia(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
