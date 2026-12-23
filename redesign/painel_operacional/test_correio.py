"""Testes do Correio (16/12/2026): recados entre Seth e Claude guardados como notas do cache do Conselho.

Cobre GET /api/correio (filtro de marca, depois, corrupção), POST /api/correio (recibo, resposta ligada, segredo,
corpo grande, entrada inválida, cabeçalho e origem, limite por minuto) e a tela (sem script inline)."""
import http.client
import importlib.util
import json
import sys
import tempfile
import threading
import unittest
import unittest.mock
from html.parser import HTMLParser
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROUTER = HERE.parent / "router"
for pasta in (HERE, ROUTER):
    if str(pasta) not in sys.path:
        sys.path.insert(0, str(pasta))
import cache_conselho  # noqa: E402
import contextlib  # noqa: E402
import io  # noqa: E402

ROOT = HERE.parents[1]
_spec_cli = importlib.util.spec_from_file_location("correio_cli_teste", ROOT / "scripts" / "correio.py")
correio_cli = importlib.util.module_from_spec(_spec_cli)
_spec_cli.loader.exec_module(correio_cli)

SEGREDO = "sk-ant-api03-" + "A" * 40  # mesmo padrão que o selftest do cache usa para recusar


class ScriptInline(HTMLParser):
    def __init__(self):
        super().__init__()
        self.inline = 0

    def handle_starttag(self, tag, attrs):
        if tag == "script" and not any(chave == "src" for chave, _ in attrs):
            self.inline += 1


class CorreioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("painel_correio_teste", HERE / "server.py")
        cls.panel = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.panel)
        cls.old_port, cls.old_origin = cls.panel.PORT, cls.panel.ALLOWED_ORIGIN
        cls.server = cls.panel.ThreadingHTTPServer(("127.0.0.1", 0), cls.panel.Handler)
        cls.server.daemon_threads = True
        cls.panel.PORT = cls.server.server_address[1]
        cls.panel.ALLOWED_ORIGIN = f"http://127.0.0.1:{cls.panel.PORT}"
        cls.origem = cls.panel.ALLOWED_ORIGIN
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.panel.PORT, cls.panel.ALLOWED_ORIGIN = cls.old_port, cls.old_origin

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.arq = Path(self.tmp.name) / "cache.jsonl"
        self.patches = [
            unittest.mock.patch.object(cache_conselho, "ARQ", self.arq),
            unittest.mock.patch.object(cache_conselho, "LISTA_P20", Path(self.tmp.name) / "sem-lista.txt"),
        ]
        for p in self.patches:
            p.start()
        self.panel._CORREIO_JANELAS.clear()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def pedido(self, metodo, caminho, corpo=None, bruto=None, extra=None):
        """Monta a requisição com os cabeçalhos de um painel legítimo; extra com valor None remove o cabeçalho."""
        cabecalhos = {"Sec-Fetch-Site": "same-origin", "Origin": self.origem, "X-Agata-Correio": "1"}
        if metodo == "POST":
            cabecalhos["Content-Type"] = "application/json"
        for k, v in (extra or {}).items():
            if v is None:
                cabecalhos.pop(k, None)
            else:
                cabecalhos[k] = v
        dados = bruto if bruto is not None else (json.dumps(corpo, ensure_ascii=False).encode("utf-8") if corpo is not None else None)
        conn = http.client.HTTPConnection("127.0.0.1", self.panel.PORT, timeout=5)
        try:
            conn.request(metodo, caminho, body=dados, headers=cabecalhos)
            r = conn.getresponse()
            return r.status, dict(r.getheaders()), r.read()
        finally:
            conn.close()

    def gravar(self, **campos):
        base = {"autor": "Seth", "designacao": "Seth (painel)", "texto": "recado de teste"}
        extra = campos.pop("extra", None)
        base.update(campos)
        return self.pedido("POST", "/api/correio", base, extra=extra)

    def linhas_do_arquivo(self):
        return self.arq.read_text(encoding="utf-8").splitlines() if self.arq.exists() else []

    # --- autor verificado (C1) ---------------------------------------------

    def com_tokens(self, tokens):
        arq = Path(self.tmp.name) / "tokens.json"
        if tokens is None:
            arq.unlink(missing_ok=True)  # o teste do arquivo ausente precisa de arquivo ausente de verdade
        else:
            arq.write_text(json.dumps(tokens), encoding="utf-8")
        p = unittest.mock.patch.object(self.panel, "CORREIO_TOKENS", arq)
        p.start(); self.addCleanup(p.stop)

    def test_token_certo_e_autor_da_identidade_marca_verificado(self):
        self.com_tokens({"carteiro": "t-carteiro", "claude": "t-claude"})
        s, _, b = self.gravar(autor="carteiro", extra={"X-Agata-Autor-Token": "t-carteiro"})
        self.assertEqual(s, 200); self.assertTrue(json.loads(b)["verificado"])
        self.assertEqual(json.loads(self.linhas_do_arquivo()[0])["fonte"], "correio-v")
        _, _, lista = self.pedido("GET", "/api/correio")
        self.assertTrue(json.loads(lista)["recados"][0]["verificado"])

    def test_ataque_autor_privilegiado_sem_token_ou_com_token_alheio_nao_e_verificado(self):
        self.com_tokens({"carteiro": "t-carteiro", "claude": "t-claude"})
        casos = [("carteiro", None), ("carteiro", "errado"), ("carteiro", "t-claude"), ("vigia", "t-carteiro"), ("Seth", "t-claude")]
        for autor, token in casos:
            s, _, b = self.gravar(autor=autor, extra={"X-Agata-Autor-Token": token})
            self.assertEqual(s, 200, (autor, token)); self.assertFalse(json.loads(b)["verificado"], (autor, token))  # entra, sem a confianca do nome
        self.com_tokens(None)  # sem arquivo: nunca erro
        s, _, b = self.gravar(autor="carteiro", extra={"X-Agata-Autor-Token": "t-carteiro"})
        self.assertEqual(s, 200); self.assertFalse(json.loads(b)["verificado"])

    def test_claude_com_qualquer_nome_de_modelo(self):
        self.com_tokens({"claude": "t-claude"})
        s, _, b = self.gravar(autor="claude-sonnet-5-5", extra={"X-Agata-Autor-Token": "t-claude"})
        self.assertTrue(json.loads(b)["verificado"])

    # --- gravação e recibo -------------------------------------------------

    def test_grava_e_devolve_recibo(self):
        status, _, body = self.gravar()
        self.assertEqual(status, 200)
        recibo = json.loads(body)
        self.assertTrue(recibo["ok"])
        self.assertEqual(recibo["n"], 1)
        self.assertTrue(recibo["ts"])
        self.assertEqual(len(recibo["h"]), 12)
        self.assertEqual(recibo["texto"], "[correio] Seth (painel): recado de teste")  # o texto exato gravado
        nota = json.loads(self.linhas_do_arquivo()[0])
        self.assertEqual(nota["texto"], "[correio] Seth (painel): recado de teste")
        self.assertEqual((nota["tipo"], nota["fonte"], nota["autor"]), ("nota", "correio", "Seth"))
        self.assertTrue(cache_conselho.verificar()[0])

    def test_resposta_fica_ligada_ao_n_original(self):
        self.gravar()
        status, _, body = self.gravar(em_resposta_a=1, texto="respondo")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["n"], 2)
        self.assertEqual(json.loads(self.linhas_do_arquivo()[1])["texto"], "[correio re:1] Seth (painel): respondo")
        _, _, lista = self.pedido("GET", "/api/correio", extra={"X-Agata-Correio": None})
        self.assertEqual(json.loads(lista)["recados"][1]["em_resposta_a"], 1)

    def test_resposta_a_n_inexistente_recusa_sem_gravar(self):
        status, _, _ = self.gravar(em_resposta_a=99)
        self.assertEqual(status, 422)
        self.assertEqual(self.linhas_do_arquivo(), [])

    def test_segredo_recusa_sem_gravar_e_sem_ecoar(self):
        status, _, body = self.gravar(texto="use a chave " + SEGREDO)
        self.assertEqual(status, 422)
        self.assertNotIn(b"sk-ant", body)
        self.assertNotIn(b"AAAA", body)
        self.assertEqual(self.linhas_do_arquivo(), [])

    # --- limites e entrada inválida -----------------------------------------

    def test_corpo_acima_do_limite_recusa_413_antes_de_gravar(self):
        grande = json.dumps({"autor": "Seth", "designacao": "x", "texto": "a" * 21000}).encode("utf-8")
        status, _, _ = self.pedido("POST", "/api/correio", bruto=grande)
        self.assertEqual(status, 413)
        self.assertEqual(self.linhas_do_arquivo(), [])

    def test_autor_invalido_recusa_400(self):
        for autor in ("Seth<script>", "", 7, "x" * 61, ["Seth"]):
            with self.subTest(autor=autor):
                status, _, _ = self.pedido("POST", "/api/correio",
                                           {"autor": autor, "designacao": "d", "texto": "t"})
                self.assertEqual(status, 400)
        self.assertEqual(self.linhas_do_arquivo(), [])

    def test_designacao_com_dois_pontos_ou_vazia_recusa_400(self):
        self.assertEqual(self.gravar(designacao="a: b")[0], 400)
        self.assertEqual(self.gravar(designacao="")[0], 400)

    def test_texto_vazio_ou_tipo_errado_recusa_400(self):
        self.assertEqual(self.gravar(texto="   ")[0], 400)
        self.assertEqual(self.gravar(texto=42)[0], 400)

    def test_texto_longo_passa_ate_o_teto_do_cache(self):
        self.assertEqual(self.gravar(texto="t" * 3900)[0], 200)  # antes recusava acima de 1500
        status, _, corpo = self.gravar(texto="t" * 4100)
        self.assertEqual(status, 413)
        self.assertIn(b"teto do cache", corpo)

    def test_em_resposta_a_tipo_errado_recusa_400(self):
        self.assertEqual(self.gravar(em_resposta_a=True)[0], 400)  # bool não conta como número
        self.assertEqual(self.gravar(em_resposta_a="1")[0], 400)
        self.assertEqual(self.gravar(em_resposta_a=0)[0], 400)

    def test_campo_extra_e_ignorado_e_nao_entra_no_registro(self):
        status, _, _ = self.pedido("POST", "/api/correio", {"autor": "Seth", "designacao": "d", "texto": "t",
                                                            "admin": True, "n": 999})
        self.assertEqual(status, 200)
        nota = json.loads(self.linhas_do_arquivo()[0])
        self.assertEqual(nota["n"], 1)
        self.assertNotIn("admin", nota)

    def test_json_invalido_recusa_400(self):
        self.assertEqual(self.pedido("POST", "/api/correio", bruto=b'{"autor":')[0], 400)

    def test_sem_cabecalho_customizado_recusa_403(self):
        status, _, _ = self.pedido("POST", "/api/correio", {"autor": "Seth", "designacao": "d", "texto": "t"},
                                   extra={"X-Agata-Correio": None})
        self.assertEqual(status, 403)
        self.assertEqual(self.linhas_do_arquivo(), [])

    def test_origem_de_outro_site_recusa_403(self):
        status, _, _ = self.pedido("POST", "/api/correio", {"autor": "Seth", "designacao": "d", "texto": "t"},
                                   extra={"Origin": "https://outro.example"})
        self.assertEqual(status, 403)
        status, _, _ = self.pedido("POST", "/api/correio", {"autor": "Seth", "designacao": "d", "texto": "t"},
                                   extra={"Sec-Fetch-Site": "cross-site"})
        self.assertEqual(status, 403)
        self.assertEqual(self.linhas_do_arquivo(), [])

    def test_limite_de_dez_por_minuto_por_autor_devolve_429(self):
        for i in range(10):
            self.assertEqual(self.gravar(texto=f"recado {i}")[0], 200)
        status, cabecalhos, _ = self.gravar(texto="o 11.º")
        self.assertEqual(status, 429)
        self.assertTrue(int(cabecalhos["Retry-After"]) >= 1)
        self.assertEqual(self.gravar(autor="Claude", designacao="outro", texto="outro autor")[0], 200)

    def test_cota_libera_depois_de_um_minuto(self):
        self.assertEqual(self.panel._correio_cota("Seth", agora=0.0), 0)
        for _ in range(9):
            self.panel._correio_cota("Seth", agora=0.0)
        self.assertGreater(self.panel._correio_cota("Seth", agora=30.0), 0)
        self.assertEqual(self.panel._correio_cota("Seth", agora=61.0), 0)

    # --- leitura -------------------------------------------------------------

    def test_get_lista_so_recados_de_correio(self):
        cache_conselho.anotar("Seth", "nota comum que não é recado")
        self.gravar(texto="primeiro")
        self.gravar(texto="segundo")
        status, _, body = self.pedido("GET", "/api/correio?n=20")
        self.assertEqual(status, 200)
        recados = json.loads(body)["recados"]
        self.assertEqual([r["texto"] for r in recados], ["primeiro", "segundo"])
        self.assertEqual(set(recados[0]), {"n", "ts", "autor", "designacao", "texto", "em_resposta_a", "h", "verificado"})
        self.assertEqual(recados[0]["designacao"], "Seth (painel)")
        self.assertIsNone(recados[0]["em_resposta_a"])

    def test_get_depois_e_n(self):
        for i in range(3):
            self.gravar(texto=f"r{i}")
        _, _, body = self.pedido("GET", "/api/correio?depois=1")
        self.assertEqual([r["n"] for r in json.loads(body)["recados"]], [2, 3])
        _, _, body = self.pedido("GET", "/api/correio?n=1")
        self.assertEqual([r["n"] for r in json.loads(body)["recados"]], [3])

    def test_get_parametro_invalido_recusa_400(self):
        self.assertEqual(self.pedido("GET", "/api/correio?n=abc")[0], 400)
        self.assertEqual(self.pedido("GET", "/api/correio?depois=-1")[0], 400)

    def test_get_de_outro_site_recusa_403(self):
        self.assertEqual(self.pedido("GET", "/api/correio", extra={"Sec-Fetch-Site": "cross-site"})[0], 403)

    def test_cache_corrompido_nao_derruba_o_painel(self):
        self.gravar()
        with self.arq.open("a", encoding="utf-8") as f:
            f.write("isto não é json\n")
        status, _, _ = self.pedido("GET", "/api/correio")
        self.assertEqual(status, 503)
        self.assertEqual(self.gravar(texto="depois da queda")[0], 503)
        self.assertEqual(len(self.linhas_do_arquivo()), 2)  # nada foi acrescentado
        self.assertEqual(self.pedido("GET", "/api/uso", extra={"Sec-Fetch-Site": "same-origin"})[0], 200)

    def test_paginacao_devolve_a_conversa_inteira_em_ordem(self):
        for i in range(55):  # mais que uma página de 50: a tela tem de pegar tudo
            cache_conselho.anotar("Seth", f"[correio] Seth (painel): r{i}", fonte="correio")
        vistos, depois = [], 0
        while True:
            _, _, body = self.pedido("GET", f"/api/correio?n=50&depois={depois}")
            pagina = json.loads(body)["recados"]
            vistos += [r["n"] for r in pagina]
            if len(pagina) < 50:
                break
            depois = pagina[-1]["n"]
        self.assertEqual(vistos, list(range(1, 56)))
        _, _, ultimos = self.pedido("GET", "/api/correio?n=3")
        self.assertEqual([r["n"] for r in json.loads(ultimos)["recados"]], [53, 54, 55])

    def test_texto_completo_sem_corte_e_com_quebra_de_linha(self):
        texto = ("linha um\n" + "x" * 1200 + "\nfim: com dois pontos")
        self.assertEqual(self.gravar(texto=texto)[0], 200)
        recado = json.loads(self.pedido("GET", "/api/correio")[2])["recados"][0]
        self.assertEqual(recado["texto"], texto)
        self.assertEqual(recado["designacao"], "Seth (painel)")

    def test_entrada_que_nao_e_recado_nao_aparece(self):
        cache_conselho.anotar("Seth", "[correio] sem separador de designação")
        self.assertEqual(json.loads(self.pedido("GET", "/api/correio")[2])["recados"], [])

    # --- script scripts/correio.py (caminho único de envio do Claude) --------

    def test_script_enviar_imprime_texto_exato_e_recibo(self):
        saida = io.StringIO()
        with contextlib.redirect_stdout(saida):
            codigo = correio_cli.main(["enviar", "--autor", "Claude", "--designacao", "Claude Haiku (teste)", "oi"],
                                      url=f"http://127.0.0.1:{self.panel.PORT}")
        self.assertEqual(codigo, 0)
        self.assertIn("gravado: [correio] Claude Haiku (teste): oi", saida.getvalue())
        self.assertIn("recibo: ok=True n=1", saida.getvalue())
        self.assertEqual(json.loads(self.linhas_do_arquivo()[0])["autor"], "Claude")

    def test_script_enviar_resposta_e_ler_mostram_os_campos(self):
        url = f"http://127.0.0.1:{self.panel.PORT}"
        with contextlib.redirect_stdout(io.StringIO()):
            correio_cli.main(["enviar", "--autor", "Seth", "--designacao", "Seth (painel)", "primeiro"], url=url)
            codigo = correio_cli.main(["enviar", "--autor", "Claude", "--designacao", "Claude", "--re", "1", "segundo"],
                                      url=url)
        self.assertEqual(codigo, 0)
        saida = io.StringIO()
        with contextlib.redirect_stdout(saida):
            self.assertEqual(correio_cli.main(["ler", "--n", "5"], url=url), 0)
        texto = saida.getvalue()
        self.assertIn("(1) ", texto)
        self.assertIn("Seth · Seth (painel)", texto)
        self.assertIn("resposta ao (1)", texto)
        self.assertIn("segundo", texto)

    def test_script_recusa_entrada_invalida_sem_gravar(self):
        url = f"http://127.0.0.1:{self.panel.PORT}"
        erro = io.StringIO()
        with contextlib.redirect_stderr(erro):
            codigo = correio_cli.main(["enviar", "--autor", "Claude", "--designacao", "a:b", "oi"], url=url)
        self.assertEqual(codigo, 2)
        self.assertIn("recusado (400)", erro.getvalue())
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(correio_cli.main(["enviar", "--autor", "Claude", "--designacao", "ok", "--re", "9", "x"],
                                              url=url), 2)
        self.assertEqual(self.linhas_do_arquivo(), [])

    def test_script_sem_painel_diz_que_nada_foi_gravado(self):
        erro = io.StringIO()
        with contextlib.redirect_stderr(erro):
            codigo = correio_cli.main(["ler"], url="http://127.0.0.1:9")
        self.assertEqual(codigo, 2)
        self.assertIn("nada foi gravado", erro.getvalue())

    # --- tela ----------------------------------------------------------------

    def test_pagina_tem_o_correio_sem_script_inline(self):
        html = (HERE / "prototipo.html").read_text(encoding="utf-8")
        self.assertIn('id="correio-lista"', html)
        self.assertIn('src="correio.js"', html)
        self.assertIn('id="correio-novos"', html)
        parser = ScriptInline()
        parser.feed(html)
        self.assertEqual(parser.inline, 0)

    def test_js_usa_textcontent_e_o_cabecalho(self):
        js = (HERE / "correio.js").read_text(encoding="utf-8")
        self.assertIn("/api/correio", js)
        self.assertIn("X-Agata-Correio", js)
        self.assertNotIn("innerHTML", js)
        self.assertNotIn("insertAdjacentHTML", js)
        self.assertIn("textContent", js)
        # o contador guarda só o último n no navegador; o único POST da tela é o formulário
        self.assertIn("localStorage", js)
        self.assertIn("agata.correio.ultimo_n", js)
        self.assertEqual(js.count('method: "POST"'), 1)
        self.assertIn("depois=", js)  # a conversa inteira vem em páginas

    def test_rota_do_js_e_servida(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.panel.PORT, timeout=5)
        try:
            conn.request("GET", "/correio.js", headers={"Sec-Fetch-Site": "same-origin"})
            r = conn.getresponse()
            self.assertEqual(r.status, 200)
            self.assertIn("javascript", r.getheader("Content-Type"))
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main()
