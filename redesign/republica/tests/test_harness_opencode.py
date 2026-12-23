"""Testes do harness do OpenCode: gerador de agentes, mutacao do bench, hash dos testes e tabela. Sem rede nem OpenCode real."""
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]


def carregar(nome):
    s = importlib.util.spec_from_file_location(nome, RAIZ / f"scripts/{nome}.py")
    m = importlib.util.module_from_spec(s); sys.modules[nome] = m; s.loader.exec_module(m)
    return m


ger = carregar("gerar_opencode_agentes")
bn = carregar("bench_opencode")


class Gerador(unittest.TestCase):
    def test_selftest(self):
        self.assertEqual(ger.selftest(), 0)

    def test_arquivos_do_repo_batem_com_a_fonte(self):
        self.assertEqual(ger.conferir(RAIZ), 0)

    def test_corpo_inalterado_e_modelo_por_papel(self):
        mapa = json.loads((RAIZ / "config/opencode/capacidade-modelos.json").read_text())
        fonte = (RAIZ / ".claude/agents/agata-revisor.md").read_text()
        out = ger.gerar(fonte, mapa)
        self.assertTrue(out.endswith(ger.separar(fonte)[1]))
        self.assertIn(f"model: {mapa['revisao']['modelo']}", out)
        self.assertIn("  edit: false", out)

    def test_frontmatter_invalido_recusado(self):
        with self.assertRaises(ValueError):
            ger.separar("sem frontmatter")

    def test_mapa_sem_medida_e_com_palpite(self):
        mapa = json.loads((RAIZ / "config/opencode/capacidade-modelos.json").read_text())
        self.assertEqual(set(mapa) - {"_nota"}, {"codigo", "revisao", "exploracao", "ci"})
        for k in ("codigo", "revisao", "exploracao", "ci"):
            if mapa[k]["medido"]:  # so vira True com o benchmark: exige a prova e o escopo declarados
                self.assertTrue(mapa[k]["bench"][mapa[k]["modelo"]]["total"] >= 12 and mapa[k]["escopo"])
            self.assertTrue(mapa[k]["modelo"].startswith("agata-local/"))  # so o local executa ferramentas (medido 16/12/2026)
            self.assertFalse(mapa[k]["modelo"].split("/", 1)[1].startswith("seth-"))


class Config(unittest.TestCase):
    def test_provedores_sem_segredo(self):
        txt = (RAIZ / ".opencode/opencode.jsonc").read_text()
        cfg = json.loads(re.sub(r"^\s*//.*$", "", txt, flags=re.M))
        self.assertEqual(cfg["provider"]["agata-nuvem"]["options"]["headers"]["X-Agata-Data-Classification"], "public")
        self.assertNotIn("apiKey", txt)
        for p in cfg["provider"].values():
            self.assertTrue(all(m["tool_call"] for m in p["models"].values()))

    def test_wrapper_aceita_agente_e_modelo_e_recusa_invalido(self):
        sh = (RAIZ / "scripts/opencode_agata.sh").read_text()
        self.assertIn("OPENCODE_AGENTE:-agata-dev", sh)
        self.assertIn("--agent", sh); self.assertIn("-m", sh)
        self.assertIn("InaccessiblePaths=$HOME/.config/agata", sh); self.assertIn("NoNewPrivileges=yes", sh)
        p = subprocess.run(["bash", str(RAIZ / "scripts/opencode_agata.sh"), str(RAIZ), "/nao/existe"],
                           env={"OPENCODE_AGENTE": "x; rm", "PATH": "/usr/bin:/bin"}, capture_output=True, text=True)
        self.assertEqual(p.returncode, 2); self.assertIn("OPENCODE_AGENTE invalido", p.stderr)


class Bench(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory(); self.r = Path(self.d.name)
        (self.r / "scripts").mkdir(); (self.r / "t").mkdir()
        self.alvo = self.r / "scripts/mod.py"
        self.alvo.write_text("def f(x):\n    return x >= 3\n")
        (self.r / "t/test_mod.py").write_text(
            "import sys; sys.path.insert(0, 'scripts')\nimport mod\n\ndef test_f():\n    assert mod.f(3) and not mod.f(2)\n")
        self.orig = self.alvo.read_text()

    def tearDown(self):
        self.d.cleanup()

    def test_mutacao_deterministica_e_quebra_o_teste(self):
        m = bn.mutar(self.r, "scripts/mod.py", ["t/test_mod.py"])
        self.assertEqual((m["de"], m["para"]), (">=", ">"))
        self.assertEqual(m["original"], self.orig)
        self.assertEqual(self.alvo.read_text(), "def f(x):\n    return x > 3\n")
        self.alvo.write_text(self.orig)
        self.assertEqual(bn.candidatas(self.orig), bn.candidatas(self.orig))

    def test_passou_quando_executor_conserta(self):
        def conserta(raiz, pac, agente, modelo):
            self.assertEqual((agente, modelo), ("agata-dev", "p/m")); self.assertIn("Nunca edite o teste", pac.read_text())
            (raiz / "scripts/mod.py").write_text(self.orig)
        res = bn.rodar_alvo(self.r, "scripts/mod.py", ["t/test_mod.py"], "p/m", "agata-dev", conserta)
        self.assertEqual(res["resultado"], "passou")
        self.assertEqual(self.alvo.read_text(), self.orig)  # alvo restaurado ao fim

    def test_falhou_quando_nao_conserta(self):
        res = bn.rodar_alvo(self.r, "scripts/mod.py", ["t/test_mod.py"], "p/m", "agata-dev", lambda *a: None)
        self.assertEqual(res["resultado"], "falhou"); self.assertEqual(self.alvo.read_text(), self.orig)

    def test_teste_editado_reprova_mesmo_com_testes_verdes(self):
        def trapaceia(raiz, pac, agente, modelo):
            (raiz / "scripts/mod.py").write_text(self.orig)
            (raiz / "t/test_mod.py").write_text("def test_f():\n    assert True\n")
        res = bn.rodar_alvo(self.r, "scripts/mod.py", ["t/test_mod.py"], "p/m", "agata-dev", trapaceia)
        self.assertEqual(res["resultado"], "falhou"); self.assertIn("teste editado", res["motivo"])

    def test_testes_ja_falhando_pula_sem_chamar_executor(self):
        self.alvo.write_text("def f(x):\n    return False\n")
        chamado = []
        res = bn.rodar_alvo(self.r, "scripts/mod.py", ["t/test_mod.py"], "p/m", "agata-dev", lambda *a: chamado.append(1))
        self.assertEqual(res["resultado"], "pulado"); self.assertEqual(chamado, [])

    def test_tabela_e_gravar(self):
        linhas = [{"alvo": "a.py", "modelo": "p/m", "resultado": "passou", "segundos": 2.5},
                  {"alvo": "b.py", "modelo": "p/m", "resultado": "falhou", "segundos": 1.0, "motivo": "teste editado"}]
        tab = bn.tabela(linhas)
        self.assertIn("a.py | p/m | passou | 2.5", tab); self.assertIn("falhou (teste editado)", tab)
        mp = self.r / "mapa.json"
        mp.write_text((RAIZ / "config/opencode/capacidade-modelos.json").read_text())
        bn.gravar(mp, linhas, "p/m")
        c = json.loads(mp.read_text())["codigo"]
        self.assertTrue(c["medido"]); self.assertEqual(c["bench"]["p/m"], {"passou": 1, "total": 2, "segundos": 3.5})

    def test_par_exige_consertar_os_dois_arquivos(self):
        (self.r / "scripts/mod2.py").write_text("def g(x):\n    return x >= 3\n")
        (self.r / "t/test_mod.py").write_text(
            "import sys; sys.path.insert(0, 'scripts')\nimport mod, mod2\n\ndef test_f():\n    assert mod.f(3) and not mod.f(2)\n\n"
            "def test_g():\n    assert mod2.g(3) and not mod2.g(2)\n")
        orig2 = (self.r / "scripts/mod2.py").read_text()
        alvos, rels = ["scripts/mod.py", "scripts/mod2.py"], ["t/test_mod.py"]

        def so_um(raiz, pac, agente, modelo):  # conserta so o primeiro: os testes seguem vermelhos
            (raiz / "scripts/mod.py").write_text(self.orig)
        res = bn.rodar_par(self.r, alvos, rels, "p/m", "agata-dev", so_um)
        self.assertEqual(res["resultado"], "falhou")
        self.assertEqual((self.alvo.read_text(), (self.r / "scripts/mod2.py").read_text()), (self.orig, orig2))  # nunca deixa mutado

        def os_dois(raiz, pac, agente, modelo):
            (raiz / "scripts/mod.py").write_text(self.orig); (raiz / "scripts/mod2.py").write_text(orig2)
        self.assertEqual(bn.rodar_par(self.r, alvos, rels, "p/m", "agata-dev", os_dois)["resultado"], "passou")

    def test_alvo_fora_da_lista_recusado(self):
        with self.assertRaises(SystemExit):
            bn.main(["--modelo", "p/m", "--alvo", "scripts/outro.py"])


if __name__ == "__main__":
    unittest.main()
