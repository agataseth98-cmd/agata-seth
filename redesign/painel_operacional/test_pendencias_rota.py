"""Passo 5 (16/12/2026): GET /api/pendencias, só leitura, e a faixa fixa (pendencias.js) sem script inline nem innerHTML."""
import http.client
import importlib.util
import json
import threading
import unittest
import unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEGREDO = "sk-ant-api03-" + "A" * 40


class PendenciasRota(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("painel_pendencias_teste", HERE / "server.py")
        cls.panel = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.panel)
        cls.old = cls.panel.PORT, cls.panel.ALLOWED_ORIGIN
        cls.server = cls.panel.ThreadingHTTPServer(("127.0.0.1", 0), cls.panel.Handler)
        cls.server.daemon_threads = True
        cls.panel.PORT = cls.server.server_address[1]
        cls.panel.ALLOWED_ORIGIN = f"http://127.0.0.1:{cls.panel.PORT}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close()
        cls.panel.PORT, cls.panel.ALLOWED_ORIGIN = cls.old

    def pedir(self, metodo, caminho):
        c = http.client.HTTPConnection("127.0.0.1", self.panel.PORT, timeout=5)
        try:
            c.request(metodo, caminho, headers={"Origin": self.panel.ALLOWED_ORIGIN, "Sec-Fetch-Site": "same-origin"})
            r = c.getresponse()
            return r.status, r.read()
        finally:
            c.close()

    def com_itens(self, itens):
        m = unittest.mock.patch.object(self.panel._pendencias_modulo(), "coletar", return_value=itens)
        m.start(); self.addCleanup(m.stop)

    def test_lista_so_leitura_e_filtra_segredo(self):
        self.com_itens([{"tipo": "pergunta", "id": "p1", "texto": "decida A ou B", "desde": 1, "dono": "Humano"},
                        {"tipo": "correcao", "id": "c1", "texto": "chave " + SEGREDO, "desde": 2, "dono": "Claude"}])
        s, b = self.pedir("GET", "/api/pendencias")
        self.assertEqual(s, 200)
        itens = json.loads(b)["itens"]
        self.assertEqual([x["id"] for x in itens], ["p1"])  # o item com segredo nao chega a tela
        self.assertNotIn(SEGREDO, b.decode())

    def test_nao_ha_escrita(self):
        for metodo in ("POST", "PUT", "DELETE"):
            s, _ = self.pedir(metodo, "/api/pendencias")
            self.assertGreaterEqual(s, 400, metodo)

    def test_falha_da_fonte_devolve_500_sem_vazar(self):
        m = unittest.mock.patch.object(self.panel._pendencias_modulo(), "coletar", side_effect=OSError("/home/x/segredo"))
        m.start(); self.addCleanup(m.stop)
        s, b = self.pedir("GET", "/api/pendencias")
        self.assertEqual(s, 500); self.assertNotIn(b"segredo", b)

    def test_rastro_filtra_corta_e_so_le(self):
        regs = [{"n": "9", "ts": "t", "autor": "a", "tipo": "nota", "texto": "assinatura feita " + SEGREDO, "h": "h" * 64},
                {"n": "8", "ts": "t", "autor": "b", "tipo": "nota", "texto": "conversa comum sem palavra-chave", "h": "g" * 64},
                {"n": "7", "ts": "t", "autor": "c", "tipo": "decisao", "texto": "Humano escolheu B " + "x" * 400, "h": "f" * 64},
                {"n": "6", "ts": "t", "autor": "d", "tipo": "fato", "texto": "a falha do vigia foi corrigida", "h": "e" * 64}]
        m = unittest.mock.patch.object(self.panel.cache_conselho, "ler", return_value=regs)
        m.start(); self.addCleanup(m.stop)
        s, b = self.pedir("GET", "/api/rastro")
        self.assertEqual(s, 200)
        itens = json.loads(b)["itens"]
        self.assertEqual([x["n"] for x in itens], ["7", "6"])        # segredo some, conversa sem palavra-chave fica de fora
        self.assertLessEqual(len(itens[0]["texto"]), 220); self.assertEqual(len(itens[0]["h"]), 12)
        self.assertNotIn(SEGREDO, b.decode())
        for metodo in ("POST", "PUT", "DELETE"):
            self.assertGreaterEqual(self.pedir(metodo, "/api/rastro")[0], 400, metodo)

    def test_alexandria_so_metadados_filtrados_e_so_leitura(self):
        meta = [{"nome": "agata-x", "descricao": "serve para x " + SEGREDO, "sha256": "a" * 16, "aprendizados": 2, "ultimo_aprendizado": "17/12/2026", "caminho": "/home/x/segredo"},
                {"nome": "agata-y", "descricao": "serve para y", "sha256": "b" * 16, "aprendizados": 0, "ultimo_aprendizado": None, "caminho": ".agents/skills/agata-y/SKILL.md"}]
        m = unittest.mock.patch.object(self.panel._alexandria_skills(), "metadados_skills", return_value=meta)
        m.start(); self.addCleanup(m.stop)
        s, b = self.pedir("GET", "/api/alexandria")
        self.assertEqual(s, 200)
        d = json.loads(b)
        self.assertEqual([x["nome"] for x in d["skills"]], ["agata-y"])           # a descricao com segredo some
        self.assertEqual(set(d["skills"][0]), {"nome", "descricao", "aprendizados", "ultimo_aprendizado"})   # sem sha, sem caminho, sem texto
        self.assertNotIn(SEGREDO, b.decode()); self.assertNotIn("segredo", b.decode())
        for metodo in ("POST", "PUT", "DELETE"):
            self.assertGreaterEqual(self.pedir(metodo, "/api/alexandria")[0], 400, metodo)

    def test_js_servido_e_sem_html_dinamico(self):
        s, b = self.pedir("GET", "/pendencias.js")
        self.assertEqual(s, 200)
        js = b.decode()
        for proibido in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "POST"):
            self.assertNotIn(proibido, js)  # so le; texto vira textContent
        s, html = self.pedir("GET", "/prototipo")
        self.assertIn('<script src="pendencias.js" defer></script>', html.decode())


if __name__ == "__main__":
    unittest.main()
