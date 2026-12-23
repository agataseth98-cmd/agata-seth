import json
import os
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent


class NovaVersaoPainelTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["AGATA_NV_DIR"] = self.tmp.name + "/dados"
        os.environ["AGATA_NV_CACHE"] = self.tmp.name + "/cache"
        os.environ["AGATA_CONEXOES_DIR"] = self.tmp.name + "/cofre"
        import nova_versao_painel
        self.m = nova_versao_painel

    def tearDown(self):
        self.tmp.cleanup()

    def test_recusa_acao_e_consulta_fora_do_contrato(self):
        with self.assertRaises(ValueError):
            self.m.executar("rm -rf", {})
        with self.assertRaises(ValueError):
            self.m.executar("consultar", {"consulta": "x" * 301})
        with self.assertRaises(ValueError):
            self.m.executar("skills", {"consulta": "   "})

    def test_orcamento_recusa_fora_do_limite_e_registra_mudanca(self):
        with self.assertRaises(ValueError):
            self.m.executar("salvar_orcamento", {"orcamento": {"max_chamadas": -1}})
        with self.assertRaises(ValueError):
            self.m.executar("salvar_orcamento", {"orcamento": {"provedores": {"outro": True}}})
        r = self.m.executar("salvar_orcamento", {"orcamento": {"provedores": {"local": True, "gratuito": True},
                                                               "max_chamadas": 50}})
        self.assertTrue(r["resultado"]["mudou"])
        ledger = Path(os.environ["AGATA_NV_DIR"]) / "eventos" / "ledger.jsonl"
        ev = [json.loads(x) for x in ledger.read_text().splitlines()]
        self.assertEqual(ev[-1]["source"], "orcamento")
        self.assertEqual(ev[-1]["antes"]["provedores"]["gratuito"], False)
        self.assertEqual(ev[-1]["depois"]["provedores"]["gratuito"], True)

    def test_acervo_ok_e_vazio(self):
        import cadastro  # noqa: E402
        self.assertEqual(self.m._acervo("acervo_listar", {})["estado"], "vazio")
        cadastro.criar("b" * 64, "md", "ok.md")
        a = self.m._acervo("acervo_listar", {})
        self.assertEqual((a["estado"], a["ilegiveis"], len(a["itens"])), ("ok", 0, 1))

    def test_listar_continua_devolvendo_so_os_legiveis(self):
        import cadastro  # noqa: E402
        cadastro.criar("c" * 64, "md", "legivel.md")
        ruim = cadastro.pasta() / "ext:ruim.json"
        ruim.write_text("{ quebrado", encoding="utf-8")
        try:
            self.assertEqual(len(cadastro.listar()), 1)
            self.assertEqual(cadastro.listar_com_falhas()[1], 1)
        finally:
            ruim.unlink()

    def test_acervo_com_registro_ilegivel_diz_parcial_e_conta(self):
        import cadastro  # noqa: E402
        cadastro.criar("a" * 64, "md", "ok.md")
        ruim = cadastro.pasta() / "ext:ruim.json"
        ruim.write_text("{ isto não é json", encoding="utf-8")
        try:
            a = self.m._acervo("acervo_listar", {})
        finally:
            ruim.unlink()
        self.assertEqual(a["estado"], "parcial")
        self.assertEqual(a["ilegiveis"], 1)
        self.assertEqual(len(a["itens"]), 1)

    def test_acervo_com_erro_devolve_estado_erro_sem_itens(self):
        original = self.m._acervo
        def quebra(acao, dados):
            raise RuntimeError("disco fora")
        self.m._acervo = quebra
        try:
            a = self.m._estado_acervo()
        finally:
            self.m._acervo = original
        self.assertEqual(a["estado"], "erro")
        self.assertEqual(a["itens"], [])

    def test_medir_recuperacao_respeita_a_trava_comum_com_as_medicoes(self):
        # D8 (17/11/2026): a trava de recuperação é a mesma de medicoes_painel; com ela ocupada, a recusa traz o motivo.
        import medicoes_painel
        medicoes_painel.TRAVA_RECUPERACAO.acquire()
        try:
            with self.assertRaises(RuntimeError) as cm:
                self.m.executar("medir_recuperacao", {"split": "dev"})
            self.assertEqual(str(cm.exception), medicoes_painel.MOTIVO_RECUPERACAO_OCUPADA)
            self.assertNotEqual(self.m._AVAL.get("estado"), "rodando")
        finally:
            medicoes_painel.TRAVA_RECUPERACAO.release()

    def test_rodada_de_recuperacao_devolve_a_trava_ao_terminar_mesmo_com_erro(self):
        import medicoes_painel
        self.assertTrue(medicoes_painel.TRAVA_RECUPERACAO.acquire(blocking=False))   # a rodada herda a trava
        self.m._AVAL.clear(); self.m._AVAL.update(estado="rodando")
        self.m._rodar_avaliacao(lambda: (_ for _ in ()).throw(ValueError("conjunto quebrado")), True)
        self.assertEqual(self.m._AVAL["estado"], "falhou")
        self.assertTrue(medicoes_painel.TRAVA_RECUPERACAO.acquire(blocking=False))   # devolvida
        medicoes_painel.TRAVA_RECUPERACAO.release()
        self.m._AVAL.clear(); self.m._AVAL.update(estado="ocioso")

    def test_recuperacao_ocupada_por_outra_rodada_nao_pega_a_trava(self):
        import medicoes_painel
        self.m._AVAL.clear(); self.m._AVAL.update(estado="rodando")
        try:
            with self.assertRaises(RuntimeError) as cm:
                self.m._iniciar_avaliacao(lambda: {"estado": "concluida"}, "recuperacao", com_trava=True)
            self.assertEqual(str(cm.exception), "ocupado")
            self.assertTrue(medicoes_painel.TRAVA_RECUPERACAO.acquire(blocking=False))   # a recusa não prende a trava
            medicoes_painel.TRAVA_RECUPERACAO.release()
        finally:
            self.m._AVAL.clear(); self.m._AVAL.update(estado="ocioso")

    def test_estado_sem_dados_diz_nao_medido(self):
        e = self.m.estado()
        self.assertEqual(e["corpo"]["saude"]["estado"], "não medido")
        self.assertIsNone(e["alexandria"]["indice"])
        self.assertEqual(e["orcamento"]["provedores"], {"local": True, "gratuito": False, "assinatura": False, "pago": False})

    def test_chave_gravada_nao_volta_na_resposta_nem_no_estado(self):
        chave = "sk-ant-" + "q" * 48
        r = self.m.executar("gravar_chave", {"provedor": "claude", "chave": chave})
        bruto = json.dumps([r, self.m.estado()], ensure_ascii=False)
        self.assertNotIn("q" * 48, bruto)
        self.assertIn('"no_cofre": true', bruto)
        with self.assertRaises(ValueError):
            self.m.executar("gravar_chave", {"provedor": "claude", "chave": "curta"})
        with self.assertRaises(ValueError):
            self.m.executar("testar_rotas", {"categorias": ["tudo"]})
        html = (HERE / "prototipo.html").read_text(encoding="utf-8")
        self.assertIn('id="nv-api-chave" type="password" autocomplete="new-password"', html)

    def test_pesquisa_gratuita_recusa_entrada_vazia_sem_sair_para_a_rede(self):
        with self.assertRaises(ValueError):
            self.m.executar("acervo_externa_pesquisar", {"consulta": "   "})
        with self.assertRaises(ValueError):
            self.m.executar("acervo_externa_guardar", {"titulo": ""})

    def test_js_externo_e_sem_innerhtml(self):
        html = (HERE / "prototipo.html").read_text(encoding="utf-8")
        self.assertIn('<script src="nova_versao.js"></script>', html)
        js = (HERE / "nova_versao.js").read_text(encoding="utf-8")
        self.assertNotIn("innerHTML", js)

    def test_paginas_sem_estilo_inline_porque_a_csp_bloqueia(self):
        # style-src 'self': atributo style é ignorado pelo navegador; foi a causa da tela crua dos lotes 1 e 2
        import re
        html = (HERE / "prototipo.html").read_text(encoding="utf-8")
        # Uma folha só (prototipo.css), com as classes nv-* absorvidas; nova_versao.css saiu.
        self.assertIn('<link rel="stylesheet" href="prototipo.css">', html)
        self.assertNotIn('href="nova_versao.css"', html)
        self.assertNotIn("style=", html)
        self.assertEqual(len(re.findall(r'<div class="sub nv-page[^"]*" id="sub-nv-', html)), 9)
        js = (HERE / "nova_versao.js").read_text(encoding="utf-8")
        self.assertNotIn(".style.", js)
        self.assertNotIn('"style"', js)
        import server
        self.assertNotIn("/nova_versao.css", server._ASSETS)
        self.assertIn("style-src 'self'", (HERE / "server.py").read_text(encoding="utf-8"))

    def test_avaliacao_pelo_painel_respeita_os_portoes(self):
        import json as _j
        with self.assertRaises(ValueError):
            self.m.executar("salvar_politica", {"margem_minima": 5, "teto_latencia_ms": 1000, "teto_reais": 0})
        with self.assertRaises(ValueError):
            self.m.executar("ver_execucao", {"run_id": "../../etc/passwd"})
        with self.assertRaises(ValueError):
            self.m.executar("avaliar", {"split": "dev", "rotas": "tudo"})
        # reservado sem conjunto/revisão: recusa volta na hora, sem abrir rodada
        base = Path(os.environ["AGATA_NV_DIR"]) / "avaliacao" / "teste-reservado"
        base.mkdir(parents=True)
        t = {"task_id": "ope-teste", "grupo": "operacao", "split": "teste", "pedido": "p", "autor": "teste", "criterios": [{"tipo": "abstem"}]}
        (base / "conjunto.jsonl").write_text(_j.dumps(t) + "\n", encoding="utf-8")
        r = self.m.executar("avaliar", {"split": "teste", "rotas": ["x"], "condicoes": ["alexandria"], "repeticoes": 1})
        self.assertIn("revisão", r["resultado"]["recusado"])
        e = self.m.estado()["avaliacao"]
        self.assertEqual(e["reservado"]["tarefas"], 1)
        self.assertIsNone(e["reservado"]["revisado_por"])
        self.assertNotIn("criterios", _j.dumps(e))   # o estado nunca traz o gabarito
        self.m.executar("revisar_reservado", {})
        self.assertTrue(self.m.estado()["avaliacao"]["reservado"]["revisado_por"])


if __name__ == "__main__":
    unittest.main()
