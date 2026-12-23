"""Testes do disjuntor da rota local (16/12/2026): disjuntor_local.py. Sem rede, relógio falso, sem gravar em lugar nenhum.

Cobre: 3 estouros abrem; um sucesso zera; cooldown e meio-aberto (prova única, prova falha reabre, prova ok fecha);
falha tardia não estende o cooldown; modelos independentes; SETH_DISJUNTOR_LOCAL=0 desliga; SETH_DISJUNTOR_N e
SETH_DISJUNTOR_COOLDOWN_S (valor inválido = padrão); entrada inválida (tipo errado, vazio); uma linha de journal por
abertura e fechamento, sem texto de usuário; thread-safety (um só abre, uma só prova); a escolha da rota local
respeita o disjuntor (rotas_locais.escolher).
Rodar: python3 -m unittest redesign.router.test_disjuntor_local
"""
import contextlib
import io
import json
import os
import sys
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import disjuntor_local as dj  # noqa: E402
import rotas_locais as rl  # noqa: E402


class Relogio:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def novo(n=3, cooldown=600.0):
    r = Relogio()
    return dj.Disjuntor(n, cooldown, r), r


class DisjuntorTestes(unittest.TestCase):
    def setUp(self):
        # o disjuntor é por processo: env de desligar/ajustar nunca vaza para outros testes
        self._env = mock.patch.dict(os.environ, {}, clear=False)
        self._env.start()
        for k in ("SETH_DISJUNTOR_LOCAL", "SETH_DISJUNTOR_N", "SETH_DISJUNTOR_COOLDOWN_S"):
            os.environ.pop(k, None)

    def tearDown(self):
        self._env.stop()

    def test_tres_estouros_abrem_e_dois_nao(self):
        d, _ = novo()
        d.registrar_falha("m")
        d.registrar_falha("m")
        self.assertTrue(d.permitir("m"))
        d.registrar_falha("m")
        self.assertFalse(d.permitir("m"))

    def test_sucesso_zera_a_contagem(self):
        d, _ = novo()
        d.registrar_falha("m")
        d.registrar_falha("m")
        d.registrar_sucesso("m")
        d.registrar_falha("m")
        d.registrar_falha("m")
        self.assertTrue(d.permitir("m"))  # contagem recomeçou: são 2, não 4
        d.registrar_falha("m")
        self.assertFalse(d.permitir("m"))

    def test_cooldown_e_uma_so_prova(self):
        d, r = novo()
        for _ in range(3):
            d.registrar_falha("m")
        r.t = 599.9
        self.assertFalse(d.permitir("m"))
        r.t = 600.0
        self.assertTrue(d.permitir("m"))   # a prova
        self.assertFalse(d.permitir("m"))  # outra chamada enquanto a prova está em curso

    def test_prova_que_falha_reabre_por_novo_cooldown(self):
        d, r = novo()
        for _ in range(3):
            d.registrar_falha("m")
        r.t = 600.0
        self.assertTrue(d.permitir("m"))
        d.registrar_falha("m")
        r.t = 1199.0
        self.assertFalse(d.permitir("m"))
        r.t = 1200.0
        self.assertTrue(d.permitir("m"))

    def test_prova_que_responde_fecha_e_zera(self):
        d, r = novo()
        for _ in range(3):
            d.registrar_falha("m")
        r.t = 600.0
        self.assertTrue(d.permitir("m"))
        d.registrar_sucesso("m")
        self.assertTrue(d.permitir("m"))
        self.assertTrue(d.permitir("m"))  # fechado: sem prova a cada pedido
        d.registrar_falha("m")
        d.registrar_falha("m")
        self.assertTrue(d.permitir("m"))  # contagem nova: 2 não abrem

    def test_falha_tardia_nao_estende_o_cooldown(self):
        d, r = novo()
        for _ in range(3):
            d.registrar_falha("m")
        r.t = 300.0
        d.registrar_falha("m")  # pedido que começou antes de abrir
        r.t = 600.0
        self.assertTrue(d.permitir("m"))

    def test_sucesso_tardio_com_aberto_nao_fecha(self):
        d, r = novo()
        for _ in range(3):
            d.registrar_falha("m")
        d.registrar_sucesso("m")
        self.assertFalse(d.permitir("m"))

    def test_modelos_independentes(self):
        d, _ = novo()
        for _ in range(3):
            d.registrar_falha("a")
        self.assertFalse(d.permitir("a"))
        self.assertTrue(d.permitir("b"))
        d.registrar_falha("b")
        d.registrar_falha("b")
        self.assertTrue(d.permitir("b"))

    def test_env_desliga(self):
        d, _ = novo()
        for _ in range(3):
            d.registrar_falha("m")
        self.assertFalse(d.permitir("m"))
        os.environ["SETH_DISJUNTOR_LOCAL"] = "0"
        self.assertTrue(d.permitir("m"))

    def test_env_ajusta_n_e_cooldown(self):
        os.environ["SETH_DISJUNTOR_N"] = "2"
        os.environ["SETH_DISJUNTOR_COOLDOWN_S"] = "30"
        d = dj.Disjuntor(relogio=Relogio())
        self.assertEqual((d.n, d.cooldown), (2, 30.0))

    def test_env_invalida_usa_padrao(self):
        for valor in ("abc", "0", "-3", ""):
            os.environ["SETH_DISJUNTOR_N"] = valor
            os.environ["SETH_DISJUNTOR_COOLDOWN_S"] = valor
            d = dj.Disjuntor(relogio=Relogio())
            self.assertEqual((d.n, d.cooldown), (dj.N_PADRAO, dj.COOLDOWN_PADRAO), valor)

    def test_entrada_invalida_recusada(self):
        d, _ = novo()
        for ruim in (None, 123, "", ["m"]):
            with self.subTest(valor=ruim):
                with self.assertRaises(TypeError):
                    d.permitir(ruim)
                with self.assertRaises(TypeError):
                    d.registrar_falha(ruim)
                with self.assertRaises(TypeError):
                    d.registrar_sucesso(ruim)

    def test_journal_uma_linha_por_abre_e_fecha_sem_texto(self):
        d, r = novo(n=3, cooldown=600.0)
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            for _ in range(3):
                d.registrar_falha("modelo-x")
            r.t = 600.0
            d.permitir("modelo-x")
            d.registrar_sucesso("modelo-x")
        linhas = buf.getvalue().splitlines()
        self.assertEqual(linhas, [
            "disjuntor local: abre modelo=modelo-x n=3 cooldown=600s",
            "disjuntor local: fecha (prova respondeu) modelo=modelo-x n=3 cooldown=600s",
        ])

    def test_thread_safety_um_so_abre_e_uma_so_prova(self):
        d, r = novo(n=3, cooldown=600.0)
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            ths = [threading.Thread(target=lambda: [d.registrar_falha("m") for _ in range(50)]) for _ in range(8)]
            for t in ths:
                t.start()
            for t in ths:
                t.join()
        self.assertEqual(buf.getvalue().count("disjuntor local: abre"), 1)
        self.assertFalse(d.permitir("m"))
        r.t = 600.0
        provas = []
        lock = threading.Lock()

        def pede():
            ok = d.permitir("m")
            with lock:
                provas.append(ok)

        ths = [threading.Thread(target=pede) for _ in range(16)]
        for t in ths:
            t.start()
        for t in ths:
            t.join()
        self.assertEqual(provas.count(True), 1)

    def test_modulo_de_atalho_segue_o_estado_global(self):
        original = dj.DISJUNTOR
        try:
            dj.DISJUNTOR = dj.Disjuntor(2, 60.0, Relogio())
            dj.registrar_falha("g")
            dj.registrar_falha("g")
            self.assertFalse(dj.permitir("g"))
            dj.registrar_sucesso("g")
        finally:
            dj.DISJUNTOR = original


class EscolhaRespeitaDisjuntor(unittest.TestCase):
    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        base = Path(self._tmp.name)
        ficha = base / "ficha.json"
        ficha.write_text(json.dumps({"schema_version": 1, "decisoes": {}, "rotas": [{
            "id": "local-a", "provedor": "ollama", "modelo": "a:1b", "categoria": "local", "tipos": ["conversa"],
            "classes_permitidas": ["pessoal", "publico"], "prioridade": 10, "treina_com_prompts": "nao_aplica",
            "cota": "-", "compartilhada_com_seth": False, "cota_medida": False, "conferida_em": "x", "fonte": "t"}]}),
            encoding="utf-8")
        self.ficha = ficha
        self.painel = base / "sem-painel.jsonl"
        self._env = mock.patch.dict(os.environ, {}, clear=False)
        self._env.start()
        for k in ("SETH_ROTAS_LOCAIS", "SETH_DISJUNTOR_LOCAL"):
            os.environ.pop(k, None)
        self._orig = dj.DISJUNTOR
        self.r = Relogio()
        dj.DISJUNTOR = dj.Disjuntor(3, 600.0, self.r)

    def tearDown(self):
        dj.DISJUNTOR = self._orig
        self._env.stop()
        self._tmp.cleanup()

    def _escolher(self):
        payload = {"model": "seth-livre", "messages": [{"role": "user", "content": "oi"}]}
        return rl.escolher(payload, "conversa", False, ficha=self.ficha, painel=self.painel, checar_ollama=False)

    def test_rota_some_enquanto_o_disjuntor_esta_aberto(self):
        self.assertEqual(self._escolher()["id"], "local-a")
        for _ in range(3):
            dj.registrar_falha("a:1b")
        self.assertIsNone(self._escolher())  # vai direto à fila de sempre
        self.r.t = 600.0
        self.assertEqual(self._escolher()["id"], "local-a")  # a prova
        dj.registrar_sucesso("a:1b")
        self.assertEqual(self._escolher()["id"], "local-a")


if __name__ == "__main__":
    unittest.main()
