"""Seth viva (16/12/2026): clipes, rotas, ganchos de estado em prototipo.js e CSP. Sem navegador (texto e HTTP local)."""
import http.client, re, threading, unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

import server

HERE = Path(__file__).resolve().parent
HTML = (HERE / "prototipo.html").read_text(encoding="utf-8")
JS = (HERE / "prototipo.js").read_text(encoding="utf-8")
AVATAR = (HERE / "seth-avatar.js").read_text(encoding="utf-8")
CLIPES = ("repouso", "acordando", "trabalhando", "falando", "atenta", "inteira")


class AvatarTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.porta = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown(); cls.httpd.server_close()

    def get(self, caminho, **cab):
        c = http.client.HTTPConnection("127.0.0.1", self.porta)
        c.request("GET", caminho, headers={"Host": f"127.0.0.1:{server.PORT}", **cab})
        r = c.getresponse(); corpo = r.read(); c.close()
        return r, corpo

    def test_clipes_existem_com_tamanho(self):
        for n in CLIPES:
            self.assertGreater((HERE / "assets/seth" / f"{n}.mp4").stat().st_size, 0, n)

    def test_mapa_estado_para_clipe(self):
        mapa = dict(re.findall(r"(\w+): \"?(\w+)\"?(?=[,\n])", AVATAR[AVATAR.index("const CLIPE"):AVATAR.index("const UMA_VEZ")]))
        esperado = {"ocioso": "repouso", "pronta": "repouso", "ouvindo": "repouso", "desligado": "repouso", "abrindo": "acordando",
                    "pensando": "trabalhando", "consultando": "trabalhando", "transcrevendo": "trabalhando", "criando": "trabalhando",
                    "falando": "falando", "interrompida": "atenta", "parando": "atenta", "celebrar": "inteira"}
        for k, v in esperado.items():
            self.assertEqual(mapa.get(k), v, k)
        for v in set(mapa.values()):
            self.assertIn(v, CLIPES)

    def test_rotas_servem_video_e_script(self):
        for n in CLIPES:
            r, corpo = self.get(f"/assets/seth/{n}.mp4")
            self.assertEqual(r.status, 200, n)
            self.assertEqual(r.getheader("Content-Type"), "video/mp4")
            self.assertGreater(len(corpo), 0)
        r, _ = self.get("/seth-avatar.js")
        self.assertEqual(r.status, 200)
        self.assertIn("media-src 'self'", r.getheader("Content-Security-Policy"))

    def test_video_tem_etag_cache_e_range(self):
        r, inteiro = self.get("/assets/seth/repouso.mp4")
        etag = r.getheader("ETag")
        self.assertEqual((r.getheader("Accept-Ranges"), r.getheader("Cache-Control")), ("bytes", "private, max-age=86400"))
        r, corpo = self.get("/assets/seth/repouso.mp4", Range="bytes=0-99")
        self.assertEqual((r.status, len(corpo), r.getheader("Content-Range")), (206, 100, f"bytes 0-99/{len(inteiro)}"))
        self.assertEqual(corpo, inteiro[:100])
        r, corpo = self.get("/assets/seth/repouso.mp4", Range="bytes=-50")
        self.assertEqual((r.status, corpo), (206, inteiro[-50:]))
        r, corpo = self.get("/assets/seth/repouso.mp4", Range=f"bytes={len(inteiro) - 10}-")
        self.assertEqual((r.status, corpo), (206, inteiro[-10:]))
        r, _ = self.get("/assets/seth/repouso.mp4", Range=f"bytes={len(inteiro) + 5}-")
        self.assertEqual(r.status, 416)
        r, corpo = self.get("/assets/seth/repouso.mp4", Range="lixo")
        self.assertEqual((r.status, len(corpo)), (200, len(inteiro)))
        r, corpo = self.get("/assets/seth/repouso.mp4", **{"If-None-Match": etag})
        self.assertEqual((r.status, corpo), (304, b""))

    def test_script_e_html_seguem_no_store(self):
        r, _ = self.get("/seth-avatar.js")
        self.assertEqual(r.getheader("Cache-Control"), "no-store")

    def test_rota_fora_da_lista_da_404(self):
        for p in ("/assets/seth/outro.mp4", "/assets/seth/", "/assets/seth/../../server.py", "/assets/seth/repouso.mp4/x", "/assets/seth/repouso.webm"):
            self.assertEqual(self.get(p)[0].status, 404, p)

    def test_prototipo_chama_o_avatar_nos_pontos_de_transicao(self):
        self.assertIn("sethAvatarEstado(estado)", JS[JS.index("function chamadoIr("):JS.index("function chamadoVoltarAOuvir")])
        self.assertIn("SETH_AVATAR_DO_STATUS[texto]", JS[JS.index("function sethStatus("):][:200])
        self.assertIn('sethAvatarEstado("desligado")', JS[JS.index("function chamadoDesligar("):][:400])
        self.assertIn('sethAvatarEstado("falando")', JS[JS.index("async function ouvirResposta("):][:1200])

    def test_enviar_para_a_fala_em_curso(self):
        corpo = JS[JS.index("async function sethEnviar("):][:400]
        self.assertIn("vozParar()", corpo)
        self.assertIn("chamadoPararFala(chamado.fala)", corpo)
        self.assertLess(corpo.index("vozParar()"), corpo.index("sethEmCurso()"))

    def test_html_moldura_e_script_defer_sem_inline(self):
        self.assertIn('<script src="seth-avatar.js" defer></script>', HTML)
        self.assertIn('id="seth-avatar"', HTML)
        self.assertRegex(HTML, r'id="seth-avatar"[^>]*aria-label="Seth: ')
        self.assertRegex(HTML, r"<video[^>]*\bmuted\b[^>]*\bplaysinline\b[^>]*preload=\"metadata\"")
        for texto in (HTML, AVATAR):
            self.assertEqual(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>", texto), [])
            self.assertEqual(re.findall(r'\sstyle="|\son\w+="', texto), [])
        self.assertNotIn(".style.", AVATAR)
        self.assertNotIn("innerHTML", AVATAR)

    def test_avatar_respeita_movimento_reduzido_e_falha_do_video(self):
        self.assertIn("prefers-reduced-motion", AVATAR)
        self.assertIn('addEventListener("error"', AVATAR)
        self.assertIn("registro", AVATAR)


if __name__ == "__main__":
    unittest.main()
