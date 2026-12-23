import importlib.util, json, tempfile, unittest, urllib.error
from pathlib import Path
from unittest import mock
RAIZ = Path(__file__).resolve().parents[3]
s = importlib.util.spec_from_file_location("saude_modelos", RAIZ / "scripts/saude_modelos.py")
sm = importlib.util.module_from_spec(s); s.loader.exec_module(sm)


def http(c): return urllib.error.HTTPError("u", c, "x", {}, None)


class SaudeTests(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory(); mock.patch.object(sm, "ARQ", Path(self.d.name) / "s.json").start()
    def tearDown(self): mock.patch.stopall(); self.d.cleanup()

    def test_classifica_causas(self):
        for erro, trecho, cod in ((http(404), "removido", 404), (http(410), "descontinuado", 410),
                                  (http(429), "cota", 429), (http(529), "sobrecarregado", 529),
                                  (TimeoutError("timed out"), "prazo", None),
                                  (urllib.error.URLError("refused"), "fora do ar", None)):
            with self.subTest(trecho):
                m, c = sm.classificar(erro); self.assertIn(trecho, m); self.assertEqual(c, cod)

    def test_falhas_seguidas_e_recuperacao(self):
        sm.registrar("m", "x/m", http(503), 1); sm.registrar("m", "x/m", http(503), 1)
        e = sm.carregar()["m"]; self.assertEqual((e["estado"], e["falhas_seguidas"]), ("inativo", 2))
        desde = e["desde"]
        sm.registrar("m", "x/m", None, 2)
        e = sm.carregar()["m"]; self.assertEqual((e["estado"], e["falhas_seguidas"]), ("ativo", 0))
        self.assertNotEqual(e["desde"], None); self.assertTrue(desde)

    def test_nunca_derruba_quem_chama(self):
        with mock.patch.object(sm, "ARQ", Path("/proc/nao/pode/escrever.json")):
            sm.registrar("m", "x", http(500), 1)  # nao levanta

    def test_arquivo_sem_texto_de_usuario_e_modo_0600(self):
        sm.registrar("m", "x/m", None, 1)
        self.assertEqual(oct(sm.ARQ.stat().st_mode & 0o777), "0o600")
        self.assertEqual(set(sm.carregar()["m"]), {"modelo", "falhas_seguidas", "estado", "motivo", "http", "ultimo_ok", "desde", "latencia_s"})

    def test_gravacoes_paralelas_nao_se_perdem(self):
        import concurrent.futures as cf
        with cf.ThreadPoolExecutor(8) as ex:
            list(ex.map(lambda i: sm.registrar(f"m{i}", "x", None, 1), range(40)))
        self.assertEqual(len(sm.carregar()), 40)

    def test_quadro_vazio_e_cheio(self):
        self.assertIn("sem registro", sm.quadro({}))
        sm.registrar("m", "x/m", http(404), 1); self.assertIn("removido", sm.quadro(sm.carregar()))


if __name__ == "__main__":
    unittest.main()
