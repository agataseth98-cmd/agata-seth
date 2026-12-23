#!/usr/bin/env python3
"""Sombra do LLM local no vigia (recado 2037, item 2): repete os ULTIMOS recados do Correio no classificador local e compara com a regra
mecanica (vigia.mecanico), que segue mandando. So mede: nao acorda, nao grava no Correio. Criterio de aceite sugerido: concordancia >= 90% e
nenhum caso em que a regra diz 'claude' e o LLM diz 'ninguem' (acordar a menos e o defeito caro). Uso: vigia_sombra.py [N=60] | acumular (incremental, estado em vigia/sombra.json) | --selftest"""
import json
import os
import sys
import tempfile
from pathlib import Path

import correio
import vigia


def comparar(regs: list[dict], chamar=None) -> dict:
    """So recados em que a regra decide (verdade de referencia); devolve contagens e os desacordos."""
    ok, desacordos, falhas, outro, outro_ok = 0, [], 0, 0, 0
    for r in regs:
        if str(r.get("autor", "")).lower().startswith(vigia.PROPRIOS + ("claude",)):
            continue  # a regra descarta por AUTOR, que o LLM nao ve (so ve o texto); comparar isso seria injusto
        regra = vigia.mecanico({**r, "designacao": "", "verificado": False})
        if regra is None:
            continue
        try:
            para = json.loads((chamar or vigia._ollama)(vigia.prompt_destino_v1(r))).get("para", "")
        except (OSError, ValueError, AttributeError):
            falhas += 1; continue
        e_outro = regra == "ninguem" and bool(vigia.PARA_OUTRO.match(r.get("texto", "")[:300]))  # 'PARA: <outro modelo>': cabecalho que a regra le e o LLM nao precisa ler
        outro += e_outro; outro_ok += e_outro and para == regra
        if para == regra:
            ok += 1
        else:
            desacordos.append({"n": r["n"], "regra": regra, "llm": para, "outro": e_outro, "texto": " ".join(r["texto"].split())[:80]})
    total = ok + len(desacordos)
    # corrigida (b): sem 'PARA: outro'. Justificativa: no laco vivo o LLM so ve o que a regra deixa em aberto (mecanico None); esse cabecalho a regra resolve antes. Os erros reais seguem em 'desacordos'.
    tc, oc = total - outro, ok - outro_ok
    return {"comparados": total, "concordam": ok, "falhas": falhas, "taxa": round(ok / total, 3) if total else None, "desacordos": desacordos,
            "perigosos": [d for d in desacordos if d["regra"] == "claude" and d["llm"] == "ninguem"],
            "outro": outro, "outro_ok": outro_ok, "taxa_corrigida": round(oc / tc, 3) if tc else None, "comparados_corrigidos": tc, "concordam_corrigidos": oc}


LIMIAR = 100    # comparaveis; com 0 perigosos, a regra dos 3 limita a taxa de perigosos a ~3/100 = 3% (IC 95%), e a concordancia a +-8 pontos
MAX_RODADA = 40  # chamadas ao LLM por rodada (teto de custo/tempo; o resto fica para a proxima)
EST = Path(os.environ.get("AGATA_VIGIA_DIR", Path.home() / ".local/share/agata/vigia")) / "sombra-v1.json"  # v1 do prompt; sombra.json guarda a linha de base do prompt atual (52 comparaveis, 80,8%)


def acumular(regs: list[dict], chamar=None, est_p: Path = EST, enviar=None) -> dict:
    """Incremental e idempotente: cada recado (n) e medido uma vez; soma ao estado; ao atingir LIMIAR comparaveis, manda UM recibo ao Correio
    (autor 'vigia-sombra', que o vigia ignora: nao acorda ninguem). Nao liga ao laco vivo; quem agenda e o Humano."""
    est = json.loads(est_p.read_text()) if est_p.exists() else {"vistos": [], "comparados": 0, "concordam": 0, "falhas": 0, "perigosos": [], "desacordos": [], "avisado": False}
    novos = [r for r in sorted(regs, key=lambda r: int(r["n"])) if int(r["n"]) not in set(est["vistos"])]
    lote = []
    for r in novos:
        lote.append(r)
        if vigia.mecanico({**r, "designacao": "", "verificado": False}) is not None and not str(r.get("autor", "")).lower().startswith(vigia.PROPRIOS + ("claude",)):
            if sum(1 for x in lote if x.get("_cmp")) >= MAX_RODADA:
                lote.pop(); break
            r["_cmp"] = True
    res = comparar(lote, chamar)
    est["vistos"] += [int(r["n"]) for r in lote]
    if lote:
        est["cursor"] = int(lote[-1]["n"])  # lote e um prefixo contiguo e ordenado dos novos: o proximo ler_desde continua daqui
    est["comparados"] += res["comparados"]; est["concordam"] += res["concordam"]; est["falhas"] += res["falhas"]
    for k in ("outro", "outro_ok"):
        est[k] = est.get(k, 0) + res[k]
    est["desacordos"] += res["desacordos"]; est["perigosos"] += res["perigosos"]
    if est["comparados"] >= LIMIAR and not est["avisado"]:
        est["avisado"] = True
        (enviar or _recibo)(f"Sombra do LLM local atingiu {est['comparados']} comparaveis: {est['concordam']} concordam ({est['concordam'] / est['comparados']:.1%}), "
                            f"{len(est['perigosos'])} perigosos (regra claude, LLM ninguem), {len(est['desacordos'])} desacordos. Corrigida (sem 'PARA: outro modelo'): {est['concordam'] - est.get('outro_ok', 0)}/{est['comparados'] - est.get('outro', 0)}. Criterio: >=90% e 0 perigosos. Urgencia nao medida (sem rotulo de referencia).")
    est_p.parent.mkdir(parents=True, exist_ok=True); est_p.write_text(json.dumps(est, ensure_ascii=False))
    return est


def cursor(est_p: Path = EST) -> int:
    return json.loads(est_p.read_text()).get("cursor", 0) if est_p.exists() else 0  # sem cursor (estado antigo): le tudo, vistos deduplica


def _recibo(texto: str) -> None:
    correio.enviar(correio.URL, "vigia-sombra", "Vigia sombra", texto)


def selftest() -> int:
    rs = [{"n": 1, "autor": "Muse Spark", "texto": "Claude, faca X"}, {"n": 2, "autor": "Muse Spark", "texto": "Claude, faca Y"}, {"n": 3, "autor": "x", "texto": "ola"}]
    r = comparar(rs, lambda p: '{"para":"claude"}')
    assert r["comparados"] == 2 and r["taxa"] == 1.0 and not r["perigosos"]
    r = comparar(rs, lambda p: '{"para":"ninguem"}')
    assert r["taxa"] == 0 and len(r["perigosos"]) == 2
    assert comparar(rs, lambda p: "lixo")["falhas"] == 2
    ep = Path(tempfile.mkdtemp(dir=Path.home() / ".cache")) / "s.json"; avisos = []
    lote = [{"n": i, "autor": "Muse Spark", "texto": "Claude, faca X"} for i in range(1, 11)] + [{"n": 11, "autor": "x", "texto": "ola"}]
    e = acumular(lote, lambda p: '{"para":"claude"}', ep, avisos.append)
    ro = comparar([{"n": 20, "autor": "x", "texto": "PARA: glm-4.7-flash votacao"}, {"n": 21, "autor": "x", "texto": "Claude, faca X"}], lambda p: '{"para":"seth"}')
    assert ro["comparados"] == 2 and ro["outro"] == 1 and ro["taxa_corrigida"] == 0 and len(ro["desacordos"]) == 2          # erro real segue visivel
    ro = comparar([{"n": 20, "autor": "x", "texto": "PARA: glm-4.7-flash votacao"}, {"n": 21, "autor": "x", "texto": "Claude, faca X"}], lambda p: '{"para":"claude"}')
    assert ro["taxa"] == 0.5 and ro["taxa_corrigida"] == 1.0 and ro["comparados_corrigidos"] == 1
    assert e["comparados"] == 10 and e["concordam"] == 10 and len(e["vistos"]) == 11 and not avisos
    e = acumular(lote, lambda p: '{"para":"ninguem"}', ep, avisos.append)       # mesmos n: nao conta de novo
    assert e["comparados"] == 10 and not e["perigosos"]
    mais = [{"n": i, "autor": "Muse Spark", "texto": "Claude, faca Y"} for i in range(100, 160)]
    e = acumular(mais, lambda p: '{"para":"ninguem"}', ep, avisos.append)       # teto por rodada (MAX_RODADA) e limiar
    assert e["comparados"] == 10 + MAX_RODADA and len(e["perigosos"]) == MAX_RODADA and not avisos  # 50 < LIMIAR
    e = acumular(mais, lambda p: '{"para":"ninguem"}', ep, avisos.append)       # o resto entra na rodada seguinte, recibo so uma vez
    assert e["comparados"] == 70 and not avisos
    e = acumular(mais, lambda p: '{"para":"ninguem"}', ep, avisos.append)       # 3a rodada: 70 + 20 restantes = 80 (so ha 60 novos)
    assert e["comparados"] == 70 and not avisos                                    # sem recado novo nao ha o que medir
    # >50 recados: nenhum comparavel se perde (paginacao + cursor), mesmo com o teto por rodada
    todos = [{"n": i, "autor": "Muse Spark", "texto": "Claude, faca Z"} for i in range(1, 131)]
    paginas = []
    def falso(req):
        d = int(req.full_url.split("depois=")[1].split("&")[0]); paginas.append(d)
        return {"recados": [r for r in todos if r["n"] > d][:50]}
    assert [r["n"] for r in correio.ler_desde("http://x", 0, chamar=falso)] == list(range(1, 131)) and paginas == [0, 50, 100]
    ep2 = ep.parent / "s2.json"; vistos = set(); av2 = []
    for _ in range(5):
        e = acumular(correio.ler_desde("http://x", cursor(ep2), chamar=falso), lambda p: '{"para":"claude"}', ep2, av2.append)
        vistos = set(e["vistos"])
    assert vistos == set(range(1, 131)) and e["comparados"] == 130, (len(vistos), e["comparados"])  # 130 comparaveis, 40 por rodada: 4 rodadas
    assert len(av2) == 1  # recibo UNICO ao passar de 100
    import shutil; shutil.rmtree(ep.parent)
    print("selftest ok"); return 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    if sys.argv[1:2] == ["modelo"] and len(sys.argv) == 3:  # repete TODOS os comparaveis num modelo local (prompt v1), so mede
        import time
        vigia.MODELO = sys.argv[2]; t0 = time.time()
        res = comparar(correio.ler_desde(correio.URL, 0)); dt = time.time() - t0
        res["modelo"], res["s_por_comparavel"] = sys.argv[2], round(dt / max(res["comparados"] + res["falhas"], 1), 2)
        res["erros_reais"] = [d for d in res["desacordos"] if not d["outro"]]; res.pop("desacordos")
        print(json.dumps(res, ensure_ascii=False)); sys.exit(0)
    if sys.argv[1:2] == ["acumular"]:
        e = acumular(correio.ler_desde(correio.URL, cursor()))
        print(json.dumps({k: (len(v) if isinstance(v, list) else v) for k, v in e.items()}, ensure_ascii=False)); sys.exit(0)
    n = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 60
    res = comparar(correio.ler(correio.URL, n))
    print(json.dumps(res, ensure_ascii=False, indent=1))
