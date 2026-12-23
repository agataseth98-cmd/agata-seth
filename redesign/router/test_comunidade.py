"""Camada `comunidade` (prior de leaderboards) e preferência por modelo local na escolha por capacidade (15/12/2026)."""
import sombra_capacidade as sc

LOC = "ollama-local/qwen3-30b-a3b-64k:latest"
NUV = "nvidia/nvidia/nemotron-3.5-super-vl-120b-a12b"


def _reg(med_nuv=None, med_loc=None):
    mod = {m: {"catalogo": {"janela": 100000}, "medido": med or []} for m, med in ((LOC, med_loc), (NUV, med_nuv))}
    return {"filas": {"seth-livre": [NUV, LOC]}, "modelos": mod}


def _req(**k):
    base = {"tipo": "conversa", "tokens_est": 500, "privado": False, "ferramentas": False, "stream": False}
    return dict(base, **k)


def test_comunidade_entra_como_prior_antes_do_medido():
    com = {"modelos": {NUV: {"qualidade_conversa": {"valor": 0.9}}}}
    own = [{"metrica": "qualidade_conversa", "valor": 0.2, "amostra": 30}]
    reg = sc.com_comunidade(_reg(med_nuv=own), com)
    med = reg["modelos"][NUV]["medido"]
    assert med[0]["origem"] == "comunidade" and med[-1]["valor"] == 0.2   # a medida própria é a última e vence
    assert sc._ultima(sc._medidas(reg["modelos"][NUV]), "qualidade_conversa") == 0.2


def test_sem_medida_propria_a_comunidade_basta_para_escolher():
    com = {"modelos": {NUV: {"qualidade_conversa": {"valor": 0.9}}}}
    r = sc.escolher(_req(), "seth-livre", sc.com_comunidade(_reg(), com), {})
    assert r and r["modelo"] == NUV and r["n"] >= sc.AMOSTRA_MIN


def test_local_primeiro_no_desempate():
    com = {"modelos": {NUV: {"qualidade_conversa": {"valor": 0.90}}, LOC: {"qualidade_conversa": {"valor": 0.87}}}}
    r = sc.escolher(_req(), "seth-livre", sc.com_comunidade(_reg(), com), {})
    assert r["modelo"] == LOC   # 0.87 + bônus local 0.05 > 0.90


def test_nuvem_vence_quando_a_diferenca_passa_do_bonus():
    com = {"modelos": {NUV: {"qualidade_conversa": {"valor": 0.95}}, LOC: {"qualidade_conversa": {"valor": 0.75}}}}
    assert sc.escolher(_req(), "seth-livre", sc.com_comunidade(_reg(), com), {})["modelo"] == NUV


def test_pessoal_so_local_e_abaixo_do_piso_cai_no_combo():
    com = {"modelos": {NUV: {"qualidade_conversa": {"valor": 0.95}}, LOC: {"qualidade_conversa": {"valor": 0.5}}}}
    assert sc.escolher(_req(privado=True), "seth-livre", sc.com_comunidade(_reg(), com), {}) is None


def test_sem_comunidade_nada_muda():
    reg = _reg()
    assert sc.com_comunidade(reg, {}) is reg and sc.com_comunidade(reg, {"modelos": "x"}) is reg


def test_teto_do_benchmark_proprio_nao_vence_a_comunidade():
    """Medida própria de 1,0 (saturada) cede à comunidade; medida própria abaixo do teto continua mandando."""
    reg = {"modelos": {"a": {"medido": [{"metrica": "qualidade_codigo", "valor": 1.0, "amostra": 9}]},
                       "b": {"medido": [{"metrica": "qualidade_codigo", "valor": 0.8, "amostra": 9}]}}, "filas": {}}
    com = {"modelos": {"a": {"qualidade_codigo": {"valor": 0.5}}, "b": {"qualidade_codigo": {"valor": 0.9}}}}
    r = sc.com_comunidade(reg, com)["modelos"]
    assert [x["valor"] for x in r["a"]["medido"]] == [0.5]
    assert [x["valor"] for x in r["b"]["medido"]] == [0.9, 0.8]
