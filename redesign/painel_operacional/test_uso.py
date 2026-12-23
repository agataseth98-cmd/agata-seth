"""Testes de Quem responde agora (16/12/2026): leitura do registro de uso, GET /api/uso e a tela (sem script inline)."""
import http.client
import importlib.util
import json
import os
import sys
import tempfile
import threading
import unittest
import unittest.mock
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:  # o server.py também põe a pasta no caminho; aqui vale para rodar o teste sozinho
    sys.path.insert(0, str(HERE))
import uso_painel as uso  # noqa: E402
AGORA = datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc)
DIA = "2026-12-16.jsonl"


def linha(ts, real="qwen3-30b", onde="gpu", lat=1.0, status="ok", **extra):
    return json.dumps({"ts": ts, "modelo_pedido": "seth", "modelo_real": real, "onde": onde,
                       "latencia_s": lat, "status": status, "fila": 0, "http": 200, **extra}, ensure_ascii=False)


class _Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = unittest.mock.patch.dict(os.environ, {"SETH_USO_DIR": self.tmp.name})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def escrever(self, linhas, nome=DIA):
        Path(self.tmp.name, nome).write_text("\n".join(linhas) + "\n", encoding="utf-8")


class UsoPainelTests(_Base):
    def test_vazio_quando_nao_ha_arquivo(self):
        dados = uso.estado(AGORA)
        self.assertEqual((dados["state"], dados["ultimos"], dados["por_modelo"]), ("vazio", [], []))
        self.assertEqual(dados["schema_version"], 1)

    def test_vazio_quando_arquivo_so_tem_lixo(self):
        self.escrever(["isso nao e json", "[1, 2]", ""])
        self.assertEqual(uso.estado(AGORA)["state"], "vazio")

    def test_agregacao_p50_erro_e_ultima_latencia(self):
        self.escrever([
            linha("2026-12-16T11:00:00+00:00", lat=1.0),
            linha("2026-12-16T11:05:00+00:00", lat=3.0),
            linha("2026-12-16T11:10:00+00:00", lat=2.0, status="timeout"),
            linha("2026-12-16T11:20:00+00:00", real="qwen3-4b", onde="cpu", lat=40.0),
        ])
        dados = uso.estado(AGORA)
        self.assertEqual(dados["state"], "ok")
        por = {m["modelo_real"]: m for m in dados["por_modelo"]}
        q = por["qwen3-30b"]
        self.assertEqual((q["n"], q["n_erro"], q["latencia_p50_s"], q["latencia_ultima_s"], q["onde"]),
                         (3, 1, 2.0, 2.0, "gpu"))
        self.assertEqual((por["qwen3-4b"]["onde"], por["qwen3-4b"]["latencia_p50_s"]), ("cpu", 40.0))
        self.assertEqual(dados["por_modelo"][0]["modelo_real"], "qwen3-4b")  # o mais recente primeiro

    def test_janela_de_24_horas_deixa_de_fora_pedido_antigo(self):
        self.escrever([linha("2026-12-14T11:00:00+00:00", real="antigo"), linha("2026-12-16T11:00:00+00:00")])
        self.escrever([linha("2026-12-14T11:00:00+00:00", real="antigo")], nome="2026-12-14.jsonl")
        dados = uso.estado(AGORA)
        self.assertEqual([m["modelo_real"] for m in dados["por_modelo"]], ["qwen3-30b"])
        self.assertIn("antigo", [u["modelo_real"] for u in dados["ultimos"]])

    def test_ultimos_sao_vinte_mais_recentes(self):
        self.escrever([linha(f"2026-12-16T10:{m:02d}:00+00:00") for m in range(30)])
        dados = uso.estado(AGORA)
        self.assertEqual(len(dados["ultimos"]), uso.ULTIMOS_MAX)
        self.assertEqual(dados["ultimos"][0]["ts"], "2026-12-16T10:29:00+00:00")

    def test_linha_corrompida_e_ignorada(self):
        self.escrever([
            linha("2026-12-16T11:00:00+00:00", lat=1.5),
            '{"ts": "2026-12-16T11:01:00+00:00", "modelo_real": "qwen3-30b", "status": "ok"',  # JSON truncado
            linha("2026-12-16T11:02:00"),  # sem fuso: não serve
            linha("2026-12-16T11:03:00+00:00", status="meio-termo"),  # status fora do set
            linha("2026-12-16T11:04:00+00:00", real=""),  # sem modelo
        ])
        dados = uso.estado(AGORA)
        self.assertEqual(len(dados["ultimos"]), 1)
        self.assertEqual(dados["por_modelo"][0]["n"], 1)

    def test_entrada_invalida_vira_valor_seguro(self):
        # tipo errado, onde fora do set, campo extra com texto de usuário
        self.escrever([linha("2026-12-16T11:00:00+00:00", onde="marte", lat="rapido",
                             texto_usuario="oi, meu segredo", prompt="x")])
        dados = uso.estado(AGORA)
        self.assertEqual(dados["por_modelo"][0]["onde"], "desconhecido")
        self.assertIsNone(dados["por_modelo"][0]["latencia_p50_s"])
        self.assertIsNone(dados["ultimos"][0]["latencia_s"])

    def test_nenhum_campo_de_texto_vaza(self):
        self.escrever([linha("2026-12-16T11:00:00+00:00", texto_usuario="conteudo-da-conversa-xyz",
                             prompt="pergunta-secreta", resposta="resposta-secreta")])
        bruto = json.dumps(uso.estado(AGORA), ensure_ascii=False)
        for proibido in ("conteudo-da-conversa-xyz", "pergunta-secreta", "resposta-secreta", "texto_usuario", "prompt"):
            self.assertNotIn(proibido, bruto)
        chaves = set(uso.estado(AGORA)["ultimos"][0])
        self.assertEqual(chaves, {"ts", "modelo_pedido", "modelo_real", "onde", "latencia_s", "status", "fila", "http"})

    def test_nome_longo_e_cortado(self):
        self.escrever([linha("2026-12-16T11:00:00+00:00", real="m" * 500)])
        self.assertEqual(len(uso.estado(AGORA)["por_modelo"][0]["modelo_real"]), uso.TEXTO_MAX)

    def test_diretorio_vem_do_ambiente(self):
        self.assertEqual(uso.diretorio(), Path(self.tmp.name))


class ScriptInline(HTMLParser):
    def __init__(self):
        super().__init__()
        self.inline = 0

    def handle_starttag(self, tag, attrs):
        if tag == "script" and not any(chave == "src" for chave, _ in attrs):
            self.inline += 1


class UsoRotaETelaTests(_Base):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("painel_uso_teste", HERE / "server.py")
        cls.panel = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.panel)
        cls.old_port, cls.old_origin = cls.panel.PORT, cls.panel.ALLOWED_ORIGIN
        cls.server = cls.panel.ThreadingHTTPServer(("127.0.0.1", 0), cls.panel.Handler)
        cls.server.daemon_threads = True
        cls.panel.PORT = cls.server.server_address[1]
        cls.panel.ALLOWED_ORIGIN = f"http://127.0.0.1:{cls.panel.PORT}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.panel.PORT, cls.panel.ALLOWED_ORIGIN = cls.old_port, cls.old_origin

    def get(self, path, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.panel.PORT, timeout=5)
        try:
            conn.request("GET", path, headers=headers or {})
            r = conn.getresponse()
            return r.status, r.read()
        finally:
            conn.close()

    def test_rota_api_uso_devolve_vazio_sem_arquivo(self):
        status, body = self.get("/api/uso", {"Sec-Fetch-Site": "same-origin"})
        self.assertEqual(status, 200)
        dados = json.loads(body)
        self.assertEqual(dados["state"], "vazio")
        self.assertIn("observed_at", dados)

    def test_rota_api_uso_recusa_origem_cruzada(self):
        self.assertEqual(self.get("/api/uso", {"Sec-Fetch-Site": "cross-site"})[0], 403)

    def test_pagina_tem_a_tela_sem_script_inline(self):
        html = (HERE / "prototipo.html").read_text(encoding="utf-8")
        self.assertIn('id="uso-quem-responde"', html)
        self.assertIn('src="uso.js"', html)
        parser = ScriptInline()
        parser.feed(html)
        self.assertEqual(parser.inline, 0)

    def test_js_monta_com_textcontent_e_chama_a_rota(self):
        js = (HERE / "uso.js").read_text(encoding="utf-8")
        self.assertIn("/api/uso", js)
        self.assertIn("15000", js)
        self.assertNotIn("innerHTML", js)
        self.assertNotIn("insertAdjacentHTML", js)


if __name__ == "__main__":
    unittest.main()
