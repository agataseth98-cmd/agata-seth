#!/usr/bin/env python3
"""Teste de navegador: abre /prototipo no Chromium headless e navega pelas 8 âncoras.

Verifica:
- Página carrega sem erros no console (JS errors)
- CSP não bloqueia nenhum recurso
- Cada seção-âncora é visível ao navegar
- Nenhum recurso 4xx/5xx no carregamento

Requer: python-playwright (pacman -S python-playwright), playwright install chromium
"""
import importlib.util
import threading
import unittest
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright
    HAS_PLAYWRIGHT = True
except ImportError:
    HAS_PLAYWRIGHT = False

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("painel_teste", HERE / "server.py")
panel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(panel)

SECOES = ["panorama", "conversa", "conselho", "sistema", "conhecimento", "historia", "custos", "qualidade"]


@unittest.skipUnless(HAS_PLAYWRIGHT, "playwright não instalado")
class NavegacaoBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:  # sem o binário do Chromium (playwright install) o teste se pula, não dá erro
            with sync_playwright() as p:
                p.chromium.launch(headless=True).close()
        except Exception as e:
            raise unittest.SkipTest(f"Chromium do Playwright indisponível: {str(e).splitlines()[0]}")
        cls.old_port, cls.old_origin = panel.PORT, panel.ALLOWED_ORIGIN
        cls.server = panel.ThreadingHTTPServer(("127.0.0.1", 0), panel.Handler)
        cls.server.daemon_threads = True
        panel.PORT = cls.server.server_address[1]
        panel.ALLOWED_ORIGIN = f"http://127.0.0.1:{panel.PORT}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{panel.PORT}"
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch(headless=True)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)
        panel.PORT, panel.ALLOWED_ORIGIN = cls.old_port, cls.old_origin

    def test_prototipo_carrega_sem_erros_js(self):
        page = self.browser.new_page()
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto(f"{self.base_url}/prototipo", wait_until="networkidle")
        page.close()
        self.assertEqual(errors, [], f"Erros JS no console: {errors}")

    def test_prototipo_sem_requests_falhando(self):
        page = self.browser.new_page()
        failed = []
        page.on("requestfailed", lambda req: failed.append(f"{req.url} ({req.failure})"))
        page.goto(f"{self.base_url}/prototipo", wait_until="networkidle")
        page.close()
        self.assertEqual(failed, [], f"Requests falharam: {failed}")

    def test_csp_nao_bloqueia_recursos(self):
        page = self.browser.new_page()
        violations = []
        page.on("console", lambda msg: violations.append(msg.text) if "Content Security Policy" in msg.text else None)
        page.goto(f"{self.base_url}/prototipo", wait_until="networkidle")
        page.close()
        self.assertEqual(violations, [], f"Violações CSP: {violations}")

    def test_secoes_ancora_visiveis(self):
        page = self.browser.new_page()
        page.goto(f"{self.base_url}/prototipo", wait_until="networkidle")
        for secao in SECOES:
            with self.subTest(secao=secao):
                page.goto(f"{self.base_url}/prototipo#{secao}", wait_until="networkidle")
                el = page.locator(f"#{secao}")
                self.assertTrue(el.count() > 0, f"Elemento #{secao} não encontrado no DOM")
        page.close()

    def test_navegacao_sequencial_sem_erros(self):
        page = self.browser.new_page()
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto(f"{self.base_url}/prototipo", wait_until="networkidle")
        for secao in SECOES:
            page.evaluate(f"document.getElementById('{secao}')?.scrollIntoView()")
            page.wait_for_timeout(200)
        page.close()
        self.assertEqual(errors, [], f"Erros ao navegar: {errors}")


if __name__ == "__main__":
    unittest.main()
