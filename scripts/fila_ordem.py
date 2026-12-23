#!/usr/bin/env python3
"""Fila de correcao ORDENADA POR DEPENDENCIA (recado 2110), so leitura: ordena os itens abertos por prioridade e por dependencia (o que destrava o que),
e mostra dono, o que bloqueia cada um e o proximo livre (dono Claude, sem dependencia aberta, sem decisao do Humano). Mapa em config/fila-dependencias.json;
item aberto fora do mapa entra no fim (prio 7). Uso: fila_ordem.py | --selftest"""
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))


def ordenar(abertos: list[dict], mapa: dict) -> list[dict]:
    ids = {x["id"] for x in abertos}
    info = {}
    for x in abertos:
        m = mapa.get(x["id"], {})
        deps = [d for d in m.get("depende", []) if d in ids]     # dependencia ja fechada nao bloqueia
        humano = bool(m.get("humano")) or x["origem"].startswith(("decisao:", "bloqueio:"))
        info[x["id"]] = {**x, "prio": m.get("prio", 7), "deps": deps, "dono": "Humano" if humano else "Claude"}
    for i in info.values():
        i["destrava"] = sorted(j["id"] for j in info.values() if i["id"] in j["deps"])
    ordem, feitos = [], set()
    while len(ordem) < len(info):
        prontos = sorted((i for i in info.values() if i["id"] not in feitos and all(d in feitos for d in i["deps"])), key=lambda i: (i["prio"], i["id"]))
        if not prontos:  # ciclo: nao deveria existir; despeja o resto em vez de travar
            prontos = sorted((i for i in info.values() if i["id"] not in feitos), key=lambda i: (i["prio"], i["id"]))
        ordem.append(prontos[0]); feitos.add(prontos[0]["id"])
    return ordem


def proximo_livre(ordem: list[dict]) -> dict | None:
    return next((i for i in ordem if i["dono"] == "Claude" and not i["deps"]), None)


def selftest() -> int:
    ab = [{"id": "a", "origem": "melhoria:x"}, {"id": "b", "origem": "melhoria:y"}, {"id": "c", "origem": "decisao:z"}, {"id": "d", "origem": "melhoria:w"}]
    mapa = {"a": {"prio": 2, "depende": ["b"]}, "b": {"prio": 3, "depende": []}, "c": {"prio": 1, "depende": []}, "d": {"prio": 9, "depende": ["fechado"]}}
    o = ordenar(ab, mapa)
    assert [i["id"] for i in o] == ["c", "b", "a", "d"]           # a espera b (dependencia manda sobre prio); c e do Humano
    assert o[2]["deps"] == ["b"] and o[1]["destrava"] == ["a"] and o[3]["deps"] == []   # 'fechado' nao esta aberto: nao bloqueia
    assert proximo_livre(o)["id"] == "b" and o[0]["dono"] == "Humano"
    assert proximo_livre(ordenar([{"id": "z", "origem": "decisao:q"}], {})) is None
    print("selftest ok"); return 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    import fila_correcao
    mapa = json.loads((RAIZ / "config/fila-dependencias.json").read_text())
    ordem = ordenar([x for x in fila_correcao.carregar() if x["estado"] == "aberto"], mapa)
    for n, i in enumerate(ordem, 1):
        bloq = ("espera " + ",".join(i["deps"])) if i["deps"] else ("decisao do Humano" if i["dono"] == "Humano" else "livre")
        print(f"{n:>2}. [p{i['prio']}] {i['id']} {i['dono']:6} {bloq:22} destrava: {','.join(i['destrava']) or '-'} | {i['origem']}")
    p = proximo_livre(ordem)
    print("PROXIMO LIVRE:", f"{p['id']} ({p['origem']})" if p else "nenhum")
