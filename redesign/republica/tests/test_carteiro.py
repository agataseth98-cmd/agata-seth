"""Testes do carteiro.py: Correio, modelos e relogio simulados."""
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RAIZ / "scripts"))
s = importlib.util.spec_from_file_location("carteiro", RAIZ / "scripts/carteiro.py")
ct = importlib.util.module_from_spec(s); s.loader.exec_module(ct)

REG = {"vivos": [{"id": "loc", "via": "ollama", "modelo": "m1", "capacidades": []},
                 {"id": "nuv", "via": "gateway", "modelo": "m2", "capacidades": []},
                 {"id": "nuv2", "via": "gateway", "modelo": "m3", "capacidades": []}]}


def rec(n, texto, autor="claude", desig="Claude Code"):
    return {"n": n, "autor": autor, "designacao": desig, "texto": texto, "em_resposta_a": None, "h": "h"}


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        mock.patch.object(ct, "ESTADO", Path(self.d.name) / "c.json").start()
        self.env = []
        mock.patch.object(ct.correio, "enviar", side_effect=lambda u, a, d, t, em=None: self.env.append((a, d, t, em)) or {"n": 1}).start()
        mock.patch.object(ct.convocar, "guardar").start()
        mock.patch.object(ct, "CAIXA", Path(self.d.name) / "caixa.json").start()
        ct._CATALOGO.update(t=0.0, ids=set())
    def tearDown(self): mock.patch.stopall(); self.d.cleanup()

    def rodar(self, alvos, ok=True):
        def fake(al, perg, t):
            return [{"alvo": a, "ok": ok, "s": 1.0, "texto": "resp " + a["id"], "erro": "falhou"} for a in al]
        return mock.patch.object(ct.convocar, "rodar", side_effect=fake)


class InterpretarTests(unittest.TestCase):
    def test_pedido_valido(self):
        p = ct.interpretar(rec(5, "PARA: a, b\nPUBLICO: sim\nQual e a pergunta?"))
        self.assertEqual((p["alvos"], p["publico"], p["pergunta"]), (["a", "b"], True, "Qual e a pergunta?"))

    def test_sem_publico_e_sem_marca_nao_e_pedido(self):
        self.assertFalse(ct.interpretar(rec(5, "PARA: a\nQ?"))["publico"])
        self.assertIsNone(ct.interpretar(rec(5, "oi, tudo bem?")))

    def test_ignora_o_proprio_carteiro_e_respostas_de_modelo(self):
        self.assertIsNone(ct.interpretar(rec(5, "PARA: a\nQ", autor="carteiro")))
        self.assertIsNone(ct.interpretar(rec(5, "PARA: a\nQ", desig="respondido a pedido de x")))
        self.assertIsNone(ct.interpretar(rec(5, "PARA: a\nQ", desig="convocacao")))


class DespachoTests(Base):
    def pedido(self, alvos, publico=True, pergunta="Q"):
        return {"n": 7, "autor": "claude", "alvos": alvos, "publico": publico, "pergunta": pergunta, "cmds": [], "replica": False, "sintese": False}

    def test_entrega_e_grava_respostas_ligadas_ao_pedido(self):
        est = {"ultimo_n": 0, "despachos": []}
        with self.rodar(None):
            ct.despachar(self.pedido(["loc", "nuv"]), REG, "u", est)
        modelos = [e for e in self.env if e[0] != "carteiro"]
        self.assertEqual({e[0] for e in modelos}, {"loc", "nuv"})
        self.assertTrue(all(e[3] == 7 and e[1].startswith("respondido a pedido de claude") for e in modelos))
        self.assertIn("2 de 2", self.env[-1][2])
        self.assertEqual(len(est["despachos"]), 2)

    def test_nuvem_exige_publico_sim_e_nada_sai(self):
        with self.rodar(None) as r:
            ct.despachar(self.pedido(["nuv"], publico=False), REG, "u", {"despachos": []})
        r.assert_not_called(); self.assertIn("PUBLICO: sim", self.env[0][2])

    def test_local_dispensa_publico(self):
        with self.rodar(None) as r:
            ct.despachar(self.pedido(["loc"], publico=False), REG, "u", {"despachos": []})
        r.assert_called_once()

    def test_alvo_desconhecido_e_manual_nao_tentam_nada(self):
        with self.rodar(None) as r:
            ct.despachar(self.pedido(["xyz", "Seth"]), REG, "u", {"despachos": []})
        r.assert_not_called()
        txt = " ".join(e[2] for e in self.env)
        self.assertIn("desconhecido: xyz", txt); self.assertIn("WhatsApp", txt)

    def test_limites(self):
        with self.rodar(None) as r:
            ct.despachar(self.pedido(["loc"] * 5), REG, "u", {"despachos": []})
            ct.despachar(self.pedido(["loc"], pergunta="x" * 3001), REG, "u", {"despachos": []})
            ct.despachar(self.pedido(["loc"]), REG, "u", {"despachos": [100.0] * 60}, agora=200.0)
        r.assert_not_called(); self.assertEqual(len(self.env), 3)

    def test_janela_de_uma_hora_libera(self):
        est = {"despachos": [0.0] * 60}
        with self.rodar(None) as r:
            ct.despachar(self.pedido(["loc"]), REG, "u", est, agora=4000.0)
        r.assert_called_once()

    def test_falha_de_modelo_vira_aviso_sem_derrubar(self):
        with self.rodar(None, ok=False):
            out = ct.despachar(self.pedido(["loc"]), REG, "u", {"despachos": []})
        self.assertIn("Falharam: loc (falhou)", self.env[0][2])


class AlcanceTests(Base):
    def pedido(self, alvos, publico=True):
        return {"n": 9, "autor": "claude", "alvos": alvos, "publico": publico, "pergunta": "Q", "cmds": [], "replica": False, "sintese": False}

    def test_modelo_do_catalogo_de_nuvem_pelo_id_inteiro(self):
        with mock.patch.object(ct, "catalogo_gateway", return_value={"groq/openai/gpt-oss-20b"}), self.rodar(None) as r:
            ct.despachar(self.pedido(["groq/openai/gpt-oss-20b"]), REG, "u", {"despachos": []})
        alvo = r.call_args[0][0][0]
        self.assertEqual((alvo["via"], alvo["modelo"]), ("gateway", "groq/openai/gpt-oss-20b"))
        self.assertRegex(self.env[0][0], r"^[A-Za-z0-9 ._()-]{1,60}$")

    def test_catalogo_de_nuvem_tambem_exige_publico(self):
        with mock.patch.object(ct, "catalogo_gateway", return_value={"x/y"}), self.rodar(None) as r:
            ct.despachar(self.pedido(["x/y"], publico=False), REG, "u", {"despachos": []})
        r.assert_not_called()

    def test_id_fora_do_catalogo_continua_desconhecido(self):
        with mock.patch.object(ct, "catalogo_gateway", return_value={"x/y"}), self.rodar(None) as r:
            ct.despachar(self.pedido(["nao/existe"]), REG, "u", {"despachos": []})
        r.assert_not_called(); self.assertIn("desconhecido", self.env[0][2])

    def test_manual_abre_item_na_caixa_e_a_resposta_dela_fecha(self):
        ct.despachar(self.pedido(["Seth"]), REG, "u", {"despachos": []})
        self.assertEqual([i["estado"] for i in ct.ler_caixa()], ["pendente"])
        ct.fechar_caixa(rec(50, "resposta", autor="Muse Spark", desig="Seth") | {"em_resposta_a": 9})
        self.assertEqual(ct.ler_caixa()[0]["estado"], "respondido")

    def test_resposta_de_outro_autor_nao_fecha(self):
        ct.despachar(self.pedido(["Seth"]), REG, "u", {"despachos": []})
        ct.fechar_caixa(rec(50, "x", autor="qualquer") | {"em_resposta_a": 9})
        self.assertEqual(ct.ler_caixa()[0]["estado"], "pendente")

    def test_catalogo_fora_do_ar_nao_quebra(self):
        ct._CATALOGO.update(t=0.0, ids=set())
        with mock.patch.object(ct.urllib.request, "urlopen", side_effect=OSError("fora")):
            self.assertEqual(ct.catalogo_gateway(), set())


class RecursosTests(Base):
    def pedido(self, **kw):
        base = {"n": 11, "autor": "claude", "alvos": ["loc", "nuv"], "publico": True, "pergunta": "Q", "cmds": [],
                "replica": False, "sintese": False}
        return base | kw

    def test_sintaxe_completa_interpretada(self):
        p = ct.interpretar(rec(5, "PARA: todos\nPUBLICO: sim\nREPLICA: sim\nSINTESE: sim\nPergunta aqui"))
        self.assertEqual((p["alvos"], p["replica"], p["sintese"], p["pergunta"]), (["todos"], True, True, "Pergunta aqui"))

    def test_comando_sem_pergunta(self):
        self.assertEqual(ct.interpretar(rec(5, "AJUDA: sim"))["cmds"], ["AJUDA"])
        self.assertEqual(ct.interpretar(rec(5, "SAUDE: sim\nSONDA: sim"))["cmds"], ["SAUDE", "SONDA"])

    def test_ajuda_e_caixa_respondem_pelo_correio(self):
        ct.despachar(self.pedido(alvos=[], cmds=["AJUDA", "CAIXA"], pergunta=""), REG, "u", {"despachos": []})
        self.assertIn("Sintaxe", self.env[0][2]); self.assertIn("caixa de saida", self.env[1][2])

    def test_todos_usa_o_registro_inteiro(self):
        with self.rodar(None) as r:
            ct.despachar(self.pedido(alvos=["todos"]), REG, "u", {"despachos": []})
        self.assertEqual({a["id"] for a in r.call_args[0][0]}, {"loc", "nuv", "nuv2"})

    def test_resumo_mecanico_diz_quem_falhou_e_por_que(self):
        res = [{"alvo": {"id": "a"}, "ok": True, "s": 2.0, "texto": "x"},
               {"alvo": {"id": "b"}, "ok": False, "s": 1.0, "erro": "timeout (X: y)"}]
        txt = ct._resumo(res)
        self.assertIn("1 de 2", txt); self.assertIn("b (timeout)", txt)

    def test_replica_so_com_duas_respostas_e_grava(self):
        feitas = []
        def rep(ok, perg, t): feitas.append(len(ok)); return [{"alvo": r["alvo"], "ok": True, "texto": "rep"} for r in ok]
        with self.rodar(None), mock.patch.object(ct.convocar, "rodar_replica", side_effect=rep):
            ct.despachar(self.pedido(replica=True), REG, "u", {"despachos": []})
            ct.despachar(self.pedido(replica=True, alvos=["loc"]), REG, "u", {"despachos": []})
        self.assertEqual(feitas, [2])
        self.assertEqual(sum(e[1] == "replica a todos" for e in self.env), 2)

    def test_replica_conta_o_dobro_no_limite(self):
        est = {"despachos": []}
        with self.rodar(None), mock.patch.object(ct.convocar, "rodar_replica", return_value=[]):
            ct.despachar(self.pedido(replica=True), REG, "u", est)
        self.assertEqual(len(est["despachos"]), 4)

    def test_sintese_usa_modelo_local_e_se_declara_automatica(self):
        with self.rodar(None), mock.patch.object(ct.convocar, "chamar_modelo", return_value="resumo"), \
             mock.patch.object(ct.saude_modelos, "registrar"):
            ct.despachar(self.pedido(sintese=True), REG, "u", {"despachos": []})
        sint = [e for e in self.env if e[1] == "sintese automatica"]
        self.assertIn("SINTESE AUTOMATICA por loc", sint[0][2]); self.assertIn("nao e parecer", sint[0][2])

    def test_sintese_falha_vira_aviso(self):
        with self.rodar(None), mock.patch.object(ct.convocar, "chamar_modelo", side_effect=OSError("x")), \
             mock.patch.object(ct.saude_modelos, "registrar"):
            ct.despachar(self.pedido(sintese=True), REG, "u", {"despachos": []})
        self.assertTrue(any("sintese falhou" in e[2] for e in self.env))


class ApurarTests(Base):
    def test_conta_voto_unico_por_autor_e_ignora_replica_e_carteiro(self):
        rs = [rec(1, "D1:a D2:b", autor="m1") | {"em_resposta_a": 9}, rec(2, "D1: (a) x D2:c", autor="m2") | {"em_resposta_a": 9},
              rec(3, "D1:b", autor="m3") | {"em_resposta_a": 9}, rec(4, "D1:b", autor="m1", desig="replica a todos") | {"em_resposta_a": 9},
              rec(5, "D1:b", autor="carteiro") | {"em_resposta_a": 9}, rec(6, "D1:b", autor="m4") | {"em_resposta_a": 8}]
        txt = ct.apurar(rs, 9)
        self.assertIn("D1: a=2, b=1", txt); self.assertIn("D2: ", txt); self.assertNotIn("b=2", txt)

    def test_sem_voto_diz_que_nao_ha(self):
        self.assertIn("nenhum voto", ct.apurar([], 9))

    def test_cabecalho_apurar_vira_comando(self):
        self.assertEqual(ct.interpretar(rec(5, "APURAR: 1431"))["cmds"], ["APURAR:1431"])


class EspelhoTests(Base):
    def acao(self, id_, site="gemini", status="completed", texto="resposta", criado=1000.0, ok=True):
        return {"id": id_, "kind": "send", "status": status, "created": str(criado),
                "payload": {"site": site}, "result": {"ok": ok, "text": texto, "error": ""}}

    def test_espelha_concluida_uma_vez_so(self):
        est = {"espelho_desde": 500.0}
        estado = {"actions": [self.acao("a" * 32), self.acao("b" * 32, status="pending"), self.acao("c" * 32, site="grok", ok=False)]}
        self.assertEqual(ct.espelhar("u", est, estado), 1)
        self.assertEqual(ct.espelhar("u", est, estado), 0)
        autor, desig, txt, em = self.env[0]
        self.assertEqual((autor, desig, em), ("gemini web", "chat web via Conselho", None))
        self.assertIn("e dado", txt); self.assertIn("resposta", txt)

    def test_resposta_curta_demais_leva_aviso_de_captura(self):
        ct.espelhar("u", {"espelho_desde": 0}, {"actions": [self.acao("a" * 32, site="grok", texto="Grok")]})
        self.assertIn("ATENCAO", self.env[0][2]); self.assertIn("Grok", self.env[0][2])

    def test_ignora_acao_anterior_ao_marco_e_site_estranho(self):
        est = {"espelho_desde": 2000.0}
        estado = {"actions": [self.acao("a" * 32, criado=1000.0), self.acao("b" * 32, site="x y", criado=3000.0)]}
        self.assertEqual(ct.espelhar("u", est, estado), 0); self.assertEqual(self.env, [])

    def test_texto_longo_e_cortado_e_guardado(self):
        est = {"espelho_desde": 0.0}
        with mock.patch.object(ct.convocar, "guardar") as g:
            ct.espelhar("u", est, {"actions": [self.acao("a" * 32, texto="x" * 5000)]})
        g.assert_called_once(); self.assertLess(len(self.env[0][2]), 4000)

    def test_correio_recusa_nao_repete(self):
        est = {"espelho_desde": 0.0}
        with mock.patch.object(ct.correio, "enviar", side_effect=ct.correio.CorreioErro(422, "segredo")):
            ct.espelhar("u", est, {"actions": [self.acao("a" * 32)]})
            self.assertEqual(ct.espelhar("u", est, {"actions": [self.acao("a" * 32)]}), 0)


class VigiaTests(Base):
    def acao(self, status, id_="a" * 32, resultado=None):
        return {"id": id_, "kind": "send", "status": status, "created": "1000", "payload": {"site": "zai"}, "result": resultado}

    def test_avisa_a_causa_uma_vez_por_transicao(self):
        est = {"espelho_desde": 0}
        for st in ("approved", "pending", "pending"):
            ct.vigiar_conselho("u", est, {"actions": [self.acao(st)]})
        txt = [e[2] for e in self.env]
        self.assertEqual(len(txt), 1); self.assertIn("expirou na fila", txt[0]); self.assertIn("ondas de 2", txt[0])

    def test_running_para_unknown_e_error_com_o_erro(self):
        est = {"espelho_desde": 0}
        ct.vigiar_conselho("u", est, {"actions": [self.acao("running", "b" * 32), self.acao("running", "c" * 32)]})
        ct.vigiar_conselho("u", est, {"actions": [self.acao("unknown", "b" * 32),
                                                  self.acao("error", "c" * 32, {"ok": False, "error": "timeout esperando resposta"})]})
        txt = " ".join(e[2] for e in self.env)
        self.assertIn("bloqueado de proposito", txt); self.assertIn("timeout esperando resposta", txt)

    def test_primeira_vez_e_transicao_normal_nao_avisam(self):
        est = {"espelho_desde": 0}
        for st in ("pending", "approved", "running", "completed"):
            ct.vigiar_conselho("u", est, {"actions": [self.acao(st)]})
        self.assertEqual(self.env, [])


class PersistenciaTests(Base):
    def test_dedup_do_espelho_sobrevive_entre_voltas_sem_recado_novo(self):
        ct.gravar_estado({"ultimo_n": 40, "despachos": [], "espelho_desde": 0})
        estado = {"actions": [{"id": "a" * 32, "kind": "send", "status": "completed", "created": "1000",
                               "payload": {"site": "grok"}, "result": {"ok": True, "text": "x", "error": ""}}]}
        class R:
            def __enter__(s): return s
            def __exit__(s, *a): pass
            def read(s): return __import__("json").dumps(estado).encode()
        with mock.patch.object(ct.urllib.request, "urlopen", return_value=R()), mock.patch.object(ct, "proximos", return_value=[]):
            ct.rodada("u", REG); ct.rodada("u", REG)
        self.assertEqual(sum(e[1] == "chat web via Conselho" for e in self.env), 1)


class RodadaTests(Base):
    def test_primeira_vez_so_marca_ponto_de_partida(self):
        with mock.patch.object(ct.correio, "ler", return_value=[rec(40, "PARA: loc\nQ")]), \
             mock.patch.object(ct, "proximos") as p:
            self.assertEqual(ct.rodada("u", REG), 0)
        p.assert_not_called(); self.assertEqual(ct.ler_estado()["ultimo_n"], 40)

    def test_processa_so_o_novo_e_avanca_o_marcador(self):
        ct.gravar_estado({"ultimo_n": 40, "despachos": []})
        novos = [rec(41, "bom dia"), rec(42, "PARA: loc\nQ")]
        with mock.patch.object(ct, "proximos", return_value=novos), self.rodar(None):
            self.assertEqual(ct.rodada("u", REG), 1)
        self.assertEqual(ct.ler_estado()["ultimo_n"], 42)

    def test_resposta_de_modelo_nao_dispara_novo_pedido(self):
        ct.gravar_estado({"ultimo_n": 40, "despachos": []})
        eco = rec(41, "PARA: nuv\nQ", autor="loc", desig="respondido a pedido de claude")
        with mock.patch.object(ct, "proximos", return_value=[eco]), self.rodar(None) as r:
            self.assertEqual(ct.rodada("u", REG), 0)
        r.assert_not_called()


class QuadroConselhoTests(Base):
    def acao(self, site, status, id_, created="1000", resultado=None):
        return {"id": id_, "kind": "send", "status": status, "created": created, "payload": {"site": site}, "result": resultado}

    def quadro(self, acoes, est=None):
        return ct.quadro_conselho({"actions": acoes}, est or {}, 1600.0)

    def test_chat_sem_acao_e_todos_os_chats_aparecem(self):
        q = self.quadro([])
        self.assertIn("deepseek: sem acao de envio", q); self.assertIn("kimi: sem acao de envio", q)

    def test_chat_completo_mostra_tamanho_e_idade(self):
        q = self.quadro([self.acao("zai", "completed", "z1", resultado={"ok": True, "text": "x" * 120})])
        self.assertIn("zai: completed ha 10min, resposta de 120 caracteres", q); self.assertNotIn("curta demais", q)

    def test_chat_com_erro_traz_causa_e_erro(self):
        q = self.quadro([self.acao("grok", "error", "g1", resultado={"ok": False, "error": "aba sem login"})])
        self.assertIn("grok: error", q); self.assertIn("aba nao respondeu", q); self.assertIn("aba sem login", q)

    def test_expirou_na_fila_usa_o_estado_anterior(self):
        q = self.quadro([self.acao("gemini", "pending", "m1")], {"conselho_status": {"m1": "approved"}})
        self.assertIn("expirou na fila", q)

    def test_resposta_curta_e_marcada(self):
        q = self.quadro([self.acao("grok", "completed", "g2", resultado={"ok": True, "text": "Grok"})])
        self.assertIn("resposta de 4 caracteres (curta demais)", q)

    def test_pega_so_a_ultima_acao_e_resultado_invalido_nao_quebra(self):
        q = self.quadro([self.acao("zai", "error", "z1", created="10"), self.acao("zai", "completed", "z2", created="20", resultado="lixo{")])
        self.assertIn("zai: completed", q); self.assertNotIn("zai: error", q)

    def test_cabe_no_limite_do_correio_e_comando_nada_envia_ao_painel(self):
        acoes = [self.acao(s, "error", s, resultado={"error": "e" * 500}) for s in ct.CHATS_WEB]
        self.assertLessEqual(len(self.quadro(acoes)), ct.convocar.MAX_RESPOSTA)
        self.assertEqual(ct.interpretar(rec(5, "CONSELHO: sim"))["cmds"], ["CONSELHO"])
        self.assertIn("CONSELHO", ct.AJUDA)

    def test_painel_fora_do_ar_nao_quebra(self):
        with mock.patch.object(ct.urllib.request, "urlopen", side_effect=OSError("fora")):
            self.assertIn("painel fora do ar", ct._comando("CONSELHO", REG, "u", {}, 0.0))


if __name__ == "__main__":
    unittest.main()


class QuadroCausaTests(unittest.TestCase):
    def test_error_e_unknown_trazem_causa_mesmo_com_o_estado_atual_guardado(self):
        estado = {"actions": [
            {"id": "e" * 32, "kind": "send", "status": "error", "created": "1000", "payload": {"site": "zai"},
             "result": {"ok": False, "error": "timeout esperando resposta"}},
            {"id": "u" * 32, "kind": "send", "status": "unknown", "created": "1000", "payload": {"site": "kimi"}, "result": None}]}
        txt = ct.quadro_conselho(estado, {"conselho_status": {"e" * 32: "error", "u" * 32: "unknown"}}, 2000.0)
        self.assertNotIn("estado desconhecido", txt)
        self.assertIn("timeout esperando resposta", txt); self.assertIn("bloqueado de proposito", txt)


class FuncaoImpedidaTests(Base):
    def test_interpretar_le_a_funcao(self):
        self.assertEqual(ct.interpretar(rec(5, "PARA: a\nFUNCAO: Tarefa-Factual\nQ"))["funcao"], "tarefa-factual")

    def test_modelo_impedido_na_funcao_e_pulado_e_o_outro_responde(self):
        ped = {"n": 7, "autor": "claude", "alvos": ["loc", "nuv"], "publico": True, "pergunta": "Q", "cmds": [], "replica": False,
               "sintese": False, "funcao": "tarefa-factual"}
        with mock.patch.object(ct.impedimentos, "ARQ", Path(self.d.name) / "i.json"):
            ct.impedimentos.registrar("m1", "tarefa-factual", "data sem fonte", "recado 1579")  # m1 e o modelo de "loc"
            with self.rodar(None) as r:
                ct.despachar(ped, REG, "u", {"despachos": []})
        self.assertEqual([a["id"] for a in r.call_args[0][0]], ["nuv"])
        self.assertTrue(any("impedido na funcao tarefa-factual, pulado: loc" in e[2] for e in self.env))


class FilaAutomaticaTests(Base):
    def test_chat_que_cai_em_error_entra_na_fila_de_correcao(self):
        with mock.patch.object(ct.fila_correcao, "ARQ", Path(self.d.name) / "fila.json"):
            est = {"conselho_status": {"a" * 32: "running"}, "espelho_desde": 0}
            painel = {"actions": [{"id": "a" * 32, "kind": "send", "status": "error", "created": "10", "payload": {"site": "zai"},
                                   "result": {"error": "timeout esperando resposta"}}]}
            ct.vigiar_conselho("u", est, painel)
            itens = ct.fila_correcao.carregar()
        self.assertEqual((len(itens), itens[0]["origem"]), (1, "conselho:zai")); self.assertIn("timeout", itens[0]["erro"])


class PendenciasComandoTests(unittest.TestCase):
    def test_comando_devolve_a_fila_unica_sem_gravar(self):
        import pendencias
        out = ct._comando("PENDENCIAS", {}, "", {}, 0.0)
        self.assertTrue(out.startswith("[carteiro] pendencias: "))
        self.assertEqual(pendencias.resumo([]), "nenhuma")
        self.assertIn("PENDENCIAS", ct.CABECALHOS)
