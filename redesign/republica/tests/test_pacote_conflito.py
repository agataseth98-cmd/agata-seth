"""Testes de pacote_tarefa.py e conflito_tarefas.py (sem rede, repositorio sintetico em temp)."""
import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]


def carregar(nome):
    s = importlib.util.spec_from_file_location(nome, RAIZ / f"scripts/{nome}.py")
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


pt, ct = carregar("pacote_tarefa"), carregar("conflito_tarefas")


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory(); self.r = Path(self.d.name)
        for n in ("a.py", "b.py", "c.py", "REGRAS.md"):
            (self.r / n).write_text("x = 1\n")
        (self.r / ".env").write_text("K=1")

    def tearDown(self): self.d.cleanup()

    def pac(self, id_, esc, lei=()):
        return pt.montar("obj " + id_, list(esc), list(lei), "pytest", id_, self.r)


class PacoteTests(Base):
    def test_pacote_traz_hashes_regras_e_canon(self):
        p = self.pac("t1", ["a.py"], ["b.py"])
        self.assertEqual(p["escrita"][0]["sha256"], pt.sha(self.r / "a.py"))
        self.assertIn("REGRAS.md", p["canon_sha256_16"])
        self.assertTrue(p["regras"]); self.assertGreater(p["tokens_estimados"], 0)

    def test_arquivo_novo_e_marcado(self):
        p = self.pac("t1", ["novo.py"])
        self.assertFalse(p["escrita"][0]["existe"]); self.assertIn("(novo)", pt.prompt(p))

    def test_recusa_segredo_e_fora_do_repo(self):
        for ruim in (".env", "../fora.py", "/etc/passwd", "sub/id_rsa", "x/chave.pem"):
            with self.subTest(ruim), self.assertRaises(SystemExit):
                self.pac("t", [ruim])

    def test_exige_objetivo_e_escrita(self):
        with self.assertRaises(SystemExit): pt.montar("", ["a.py"], [], None, "t", self.r)
        with self.assertRaises(SystemExit): pt.montar("obj", [], [], None, "t", self.r)

    def test_prompt_manda_nao_ler_o_canon(self):
        self.assertIn("Nao leia o canon", pt.prompt(self.pac("t1", ["a.py"])))

    def test_pacote_e_pequeno(self):
        self.assertLess(self.pac("t1", ["a.py"], ["b.py"])["tokens_estimados"], 2000)


class ConflitoTests(Base):
    def test_escrita_na_mesma_arquivo_colide(self):
        self.assertEqual(ct.colisao(self.pac("a", ["a.py"]), self.pac("b", ["a.py"])), ["a.py"])

    def test_escrita_contra_leitura_colide_e_leitura_com_leitura_nao(self):
        self.assertTrue(ct.colisao(self.pac("a", ["a.py"]), self.pac("b", ["b.py"], ["a.py"])))
        self.assertFalse(ct.colisao(self.pac("a", ["a.py"], ["c.py"]), self.pac("b", ["b.py"], ["c.py"])))

    def test_ondas_separam_so_o_que_colide(self):
        ps = [self.pac("a", ["a.py"]), self.pac("b", ["b.py"]), self.pac("c", ["a.py"])]
        self.assertEqual([[p["id"] for p in o] for o in ct.ondas(ps)], [["a", "b"], ["c"]])

    def test_main_exit_0_sem_colisao_e_1_com(self):
        def rodar(*ps):
            arqs = []
            for p in ps:
                f = self.r / f"{p['id']}.json"; f.write_text(json.dumps(p)); arqs.append(str(f))
            with contextlib.redirect_stdout(io.StringIO()) as o:
                return ct.main(arqs), o.getvalue()
        self.assertEqual(rodar(self.pac("a", ["a.py"]), self.pac("b", ["b.py"]))[0], 0)
        codigo, saida = rodar(self.pac("a", ["a.py"]), self.pac("b", ["a.py"]))
        self.assertEqual(codigo, 1); self.assertIn("COLIDEM a x b", saida)

    def test_ids_repetidos_recusam(self):
        f = self.r / "p.json"; f.write_text(json.dumps(self.pac("a", ["a.py"])))
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(ct.main([str(f), str(f)]), 2)


if __name__ == "__main__":
    unittest.main()
