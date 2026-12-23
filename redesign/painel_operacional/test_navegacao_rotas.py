#!/usr/bin/env python3
"""Teste de navegação: sobe o servidor e verifica cada rota e âncora HTTP.

Critérios:
- Todas as rotas conhecidas respondem (200 ou 302 para /prototipo)
- O HTML de /prototipo contém as 8 seções-âncora
- Nenhum script ou style inline (CSP)
- Os assets servidos retornam 200 com o Content-Type correto
"""
import http.client
import importlib.util
import threading
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("painel_teste", HERE / "server.py")
panel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(panel)

SECOES = ["panorama", "conversa", "conselho", "consciencia", "modelos", "monitor", "sistema", "conhecimento", "historia", "custos", "qualidade"]

ROTAS_REDIRECT = [
    ("/", "/prototipo#panorama"),
    ("/index.html", "/prototipo#panorama"),
    ("/frentes", "/prototipo#panorama"),
    ("/operator_console", "/prototipo#qualidade"),
    ("/operator_console/", "/prototipo#qualidade"),
    ("/conselho-rede", "/prototipo#conselho"),
    ("/conselho-rede/", "/prototipo#conselho"),
]

ASSETS = [
    ("/prototipo.css", "text/css"),
    ("/prototipo.js", "javascript"),
    ("/abrir.js", "javascript"),
    ("/nova_versao.js", "javascript"),
    ("/historia.js", "javascript"),
    ("/operator_console/app.js", "javascript"),
    ("/conselho-rede/app.js", "javascript"),
]


class NavegacaoRotasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old_port, cls.old_origin = panel.PORT, panel.ALLOWED_ORIGIN
        cls.server = panel.ThreadingHTTPServer(("127.0.0.1", 0), panel.Handler)
        cls.server.daemon_threads = True
        panel.PORT = cls.server.server_address[1]
        panel.ALLOWED_ORIGIN = f"http://127.0.0.1:{panel.PORT}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)
        panel.PORT, panel.ALLOWED_ORIGIN = cls.old_port, cls.old_origin

    @staticmethod
    def _lower_headers(raw):
        return {k.lower(): v for k, v in raw}

    def request(self, method, path, follow=False):
        conn = http.client.HTTPConnection("127.0.0.1", panel.PORT, timeout=3)
        try:
            conn.request(method, path)
            resp = conn.getresponse()
            status = resp.status
            headers = self._lower_headers(resp.getheaders())
            body = resp.read().decode("utf-8", errors="replace")
            if follow and status in (301, 302, 303, 307):
                location = headers.get("location", "")
                conn.close()
                conn = http.client.HTTPConnection("127.0.0.1", panel.PORT, timeout=3)
                conn.request("GET", location.split("#")[0] if location.startswith("/") else location)
                resp = conn.getresponse()
                return resp.status, resp.read().decode("utf-8", errors="replace"), self._lower_headers(resp.getheaders())
            return status, body, headers
        finally:
            conn.close()

    def test_prototipo_responde_200_com_html(self):
        status, body, headers = self.request("GET", "/prototipo")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers.get("content-type", ""))

    def test_prototipo_contem_todas_as_secoes_ancora(self):
        status, body, _ = self.request("GET", "/prototipo")
        self.assertEqual(status, 200)
        for secao in SECOES:
            self.assertIn(f'id="{secao}"', body, f"Seção âncora '{secao}' não encontrada no HTML")

    def test_prototipo_csp_presente(self):
        status, _, headers = self.request("GET", "/prototipo")
        self.assertEqual(status, 200)
        csp = headers.get("content-security-policy", "")
        self.assertIn("default-src 'none'", csp)
        self.assertIn("script-src 'self'", csp)
        self.assertIn("style-src 'self'", csp)

    def test_redirects_das_rotas_legadas(self):
        for rota, destino in ROTAS_REDIRECT:
            with self.subTest(rota=rota):
                status, _, headers = self.request("GET", rota)
                self.assertIn(status, (301, 302, 303, 307), f"{rota} não redirecionou: {status}")
                location = headers.get("location", headers.get("Location", ""))
                self.assertTrue(
                    location.endswith(destino) or location == destino,
                    f"{rota} redirecionou para {location}, esperava {destino}",
                )

    def test_assets_respondem_200_com_tipo_correto(self):
        for caminho, tipo_esperado in ASSETS:
            with self.subTest(asset=caminho):
                status, body, headers = self.request("GET", caminho)
                self.assertEqual(status, 200, f"{caminho} retornou {status}")
                content_type = headers.get("content-type", "")
                self.assertIn(tipo_esperado, content_type, f"{caminho}: tipo {content_type}")
                self.assertGreater(len(body), 0, f"{caminho} retornou corpo vazio")

    def test_redirects_seguidos_chegam_a_200(self):
        for rota, _ in ROTAS_REDIRECT:
            with self.subTest(rota=rota):
                status, body, _ = self.request("GET", rota, follow=True)
                self.assertEqual(status, 200, f"{rota} seguido não chegou a 200")
                self.assertIn("<!doctype html>", body[:200].lower(),
                              f"{rota} seguido não retornou HTML")

    def test_rota_inexistente_retorna_404(self):
        status, _, _ = self.request("GET", "/rota-que-nao-existe-xyz")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
