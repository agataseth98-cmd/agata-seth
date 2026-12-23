#!/usr/bin/env python3
"""Fase 3 (16/12/2026): conversar com qualquer modelo cadastrado. Só dados falsos e gateway falso em porta livre; sem rede.

Cobre: catálogo só de ativos, classificação pelo servidor, 422 com segredo ou dado pessoal, 409 sem confirmação,
200 com confirmação, id inválido (400) e model_selection.json intocado.
"""
import http.client
import importlib.util
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

import chat_stream

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("painel_modelos_teste", HERE / "server.py")
panel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(panel)

SELECAO = HERE.parents[1] / "config" / "agata" / "model_selection.json"
SEGREDO_FALSO = "sk-" + "a1B2c3D4" * 5  # montado na hora: formato de chave, valor inventado
CPF_FALSO = "123.456.789-09"
FILAS = {"seth-livre": ["ollama-local/loc-ativo:latest", "nuvem/ativa", "nuvem/sem-sonda", "nuvem/caida"]}
SAUDE = {
    "a": {"modelo": "loc-ativo:latest", "estado": "ativo"},
    "b": {"modelo": "nuvem/ativa", "estado": "ativo"},
    "c": {"modelo": "nuvem/caida", "estado": "inativo", "motivo": "x"},
}


class GatewayFalso(BaseHTTPRequestHandler):
    def do_POST(self):
        pedido = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.recebidos.append((pedido, dict(self.headers)))
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        self.wfile.write(b'data: {"choices":[{"delta":{"content":"ok"}}]}\n\ndata: [DONE]\n\n')

    def log_message(self, *_):
        return


class CatalogoTests(unittest.TestCase):
    def test_so_ativos_e_nao_sondados_com_localidade(self):
        itens = chat_stream.catalogo_modelos(FILAS, SAUDE, ollama=["loc-novo:1b", "loc-ativo:latest"])
        por_id = {m["id"]: m for m in itens}
        self.assertNotIn("nuvem/caida", por_id)  # inativo na última sonda
        # Medido em 16/12/2026: o gateway atende "ollama-local/<x>" com o modelo de memoria dele, nao com <x>. Fora do seletor.
        self.assertNotIn("ollama-local/loc-ativo:latest", por_id)
        self.assertNotIn("ollama-local/loc-novo:1b", por_id)
        self.assertTrue(all(not m["local"] for m in itens))
        self.assertEqual(por_id["nuvem/sem-sonda"]["estado"], "nao sondado")
        self.assertFalse(por_id["nuvem/ativa"]["local"])
        self.assertTrue(por_id["nuvem/ativa"]["confirma"])
        self.assertEqual(len(por_id), len(itens))  # sem repetição
        for m in itens:
            self.assertEqual(set(m) >= {"id", "rotulo", "local", "estado"}, True)

    def test_sem_arquivos_de_sonda_ou_filas_nao_quebra(self):
        self.assertEqual(chat_stream.catalogo_modelos({}, {}, ollama=[]), [])

    def test_checar_externo_ordem_422_409_ok(self):
        msgs = [{"role": "user", "content": "texto limpo"}]
        self.assertEqual(chat_stream.checar_externo(msgs, None)[0], 409)
        self.assertEqual(chat_stream.checar_externo(msgs, "true")[0], 409)  # só o booleano true vale
        self.assertIsNone(chat_stream.checar_externo(msgs, True))
        self.assertEqual(chat_stream.checar_externo([{"role": "user", "content": SEGREDO_FALSO}], True)[0], 422)


class RotaModelosTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.antigos = (panel.PORT, panel.ALLOWED_ORIGIN, panel.GATEWAY_CHAT_URL)
        cls.server = panel.ThreadingHTTPServer(("127.0.0.1", 0), panel.Handler)
        cls.server.daemon_threads = True
        panel.PORT = cls.server.server_address[1]
        panel.ALLOWED_ORIGIN = f"http://127.0.0.1:{panel.PORT}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.gateway = ThreadingHTTPServer(("127.0.0.1", 0), GatewayFalso)
        cls.gateway.daemon_threads = True
        cls.gateway.recebidos = []
        threading.Thread(target=cls.gateway.serve_forever, daemon=True).start()
        panel.GATEWAY_CHAT_URL = f"http://127.0.0.1:{cls.gateway.server_address[1]}/v1/chat/completions"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.gateway.shutdown()
        cls.gateway.server_close()
        panel.PORT, panel.ALLOWED_ORIGIN, panel.GATEWAY_CHAT_URL = cls.antigos

    def setUp(self):
        self.gateway.recebidos.clear()
        self.antes = SELECAO.read_bytes() if SELECAO.exists() else None
        itens = chat_stream.catalogo_modelos(FILAS, SAUDE, ollama=[])
        for p in (mock.patch.object(chat_stream, "catalogo_modelos", return_value=itens),
                  mock.patch.object(panel.ferramentas_seth, "esquemas", return_value=[])):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.selecao_intocada)

    def selecao_intocada(self):
        depois = SELECAO.read_bytes() if SELECAO.exists() else None
        self.assertEqual(self.antes, depois)

    def post(self, caminho, corpo):
        conn = http.client.HTTPConnection("127.0.0.1", panel.PORT, timeout=10)
        try:
            conn.request("POST", caminho, body=json.dumps(corpo).encode("utf-8"),
                         headers={"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{panel.PORT}"})
            r = conn.getresponse()
            return r.status, r.read().decode("utf-8")
        finally:
            conn.close()

    def stream(self, modelo, texto="olá", **extra):
        return self.post("/api/seth/chat/stream",
                         {"mensagens": [{"role": "user", "content": texto}], "modelo": modelo, **extra})

    def test_lista_traz_fixos_e_so_ativos_com_campos(self):
        conn = http.client.HTTPConnection("127.0.0.1", panel.PORT, timeout=10)
        conn.request("GET", "/api/seth/modelos")
        dados = json.loads(conn.getresponse().read())
        conn.close()
        ids = [m["id"] for m in dados["modelos"]]
        self.assertEqual(ids[:2], ["seth-livre", "seth-public"])
        self.assertIn("nuvem/ativa", ids)
        self.assertNotIn("nuvem/caida", ids)
        for m in dados["modelos"]:
            self.assertIsInstance(m["local"], bool)
            self.assertTrue(m["estado"])

    def test_externo_sem_confirmacao_409_e_nada_sai(self):
        status, corpo = self.stream("nuvem/ativa")
        self.assertEqual(status, 409)
        self.assertIn("sair da Máquina", corpo)
        self.assertEqual(self.gateway.recebidos, [])

    def test_externo_confirmado_200_vai_na_faixa_publica_sem_contexto(self):
        status, corpo = self.stream("nuvem/ativa", confirmado_externo=True)
        self.assertEqual(status, 200)
        self.assertIn('"texto"', corpo)
        (pedido, cab), = self.gateway.recebidos
        self.assertEqual(pedido["model"], "nuvem/ativa")
        self.assertNotIn("tools", pedido)
        self.assertEqual(cab.get("X-Agata-Data-Classification"), "public")

    def test_externo_com_segredo_ou_dado_pessoal_422_sem_repetir_o_texto(self):
        for texto, rotulo in ((SEGREDO_FALSO, "segredo"), (f"meu cpf {CPF_FALSO}", "dado pessoal")):
            with self.subTest(rotulo=rotulo):
                status, corpo = self.stream("nuvem/ativa", texto, confirmado_externo=True)
                self.assertEqual(status, 422)
                self.assertIn(rotulo, corpo)
                self.assertNotIn(SEGREDO_FALSO, corpo)
                self.assertNotIn(CPF_FALSO, corpo)
        self.assertEqual(self.gateway.recebidos, [])

    def test_segredo_nas_instrucoes_tambem_e_422(self):
        status, _ = self.stream("nuvem/ativa", confirmado_externo=True, instrucoes=SEGREDO_FALSO)
        self.assertEqual(status, 422)

    def test_local_do_catalogo_fica_fora_ate_o_gateway_honrar_a_escolha(self):
        status, _ = self.stream("ollama-local/loc-ativo:latest")
        self.assertEqual(status, 400)
        self.assertEqual(self.gateway.recebidos, [])

    def test_seth_padrao_local_nao_pede_confirmacao_nem_ganha_faixa_publica(self):
        status, _ = self.stream("seth-livre")
        self.assertEqual(status, 200)
        (pedido, cab), = self.gateway.recebidos
        self.assertEqual(pedido["model"], "seth-livre")
        self.assertNotIn("X-Agata-Data-Classification", cab)

    def test_cliente_que_manda_classificacao_e_ignorado(self):
        status, _ = self.post("/api/seth/chat/stream", {
            "mensagens": [{"role": "user", "content": "oi"}], "modelo": "seth-livre",
            "agata_data_classification": "public", "classificacao": "public", "localidade": "externo"})
        self.assertEqual(status, 200)
        (pedido, cab), = self.gateway.recebidos
        self.assertNotIn("agata_data_classification", pedido)
        self.assertNotIn("X-Agata-Data-Classification", cab)
        # e o cliente não rebaixa o externo: sem confirmado_externo segue 409, ainda que "diga" ser local
        status, _ = self.post("/api/seth/chat/stream", {
            "mensagens": [{"role": "user", "content": "oi"}], "modelo": "nuvem/ativa", "local": True,
            "agata_data_classification": "public"})
        self.assertEqual(status, 409)

    def test_id_fora_da_lista_400(self):
        for ruim in ("nuvem/caida", "nuvem/inexistente", "../x", 7, ["nuvem/ativa"], {"id": "x"}):
            with self.subTest(modelo=ruim):
                self.assertEqual(self.stream(ruim, confirmado_externo=True)[0], 400)
        self.assertEqual(self.gateway.recebidos, [])

    def test_chat_inteiro_segue_a_mesma_regra(self):
        corpo = {"messages": [{"role": "user", "content": "oi"}], "modelo": "nuvem/ativa"}
        self.assertEqual(self.post("/api/seth/chat", corpo)[0], 409)
        self.assertEqual(self.post("/api/seth/chat", {**corpo, "messages": [{"role": "user", "content": SEGREDO_FALSO}],
                                                      "confirmado_externo": True})[0], 422)
        self.assertEqual(self.post("/api/seth/chat", {**corpo, "modelo": "nuvem/caida"})[0], 400)


if __name__ == "__main__":
    unittest.main()
