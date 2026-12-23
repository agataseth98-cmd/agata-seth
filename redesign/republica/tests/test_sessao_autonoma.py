"""Sessao autonoma (proposta, desligada por padrao): validacao, travas e o fluxo com repositorio temporario e executor falso."""
import importlib.util
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
s = importlib.util.spec_from_file_location("sessao_autonoma", RAIZ / "scripts/sessao_autonoma.py")
sa = importlib.util.module_from_spec(s); s.loader.exec_module(sa)


def git(r, *a):
    return subprocess.run(["git", "-C", str(r), *a], capture_output=True, text=True, check=True).stdout


class Fluxo(unittest.TestCase):
    def setUp(self):
        self.r = Path(tempfile.mkdtemp(dir=Path.home() / ".cache")); self.d = Path(tempfile.mkdtemp(dir=Path.home() / ".cache"))
        self.addCleanup(shutil.rmtree, self.r, True); self.addCleanup(shutil.rmtree, self.d, True)
        (self.r / "scripts").mkdir(); (self.r / "t").mkdir()
        (self.r / "scripts/a.py").write_text("def f(x):\n    return x > 3\n")
        (self.r / "t/test_a.py").write_text("import sys; sys.path.insert(0, 'scripts')\nimport a\n\ndef test_f():\n    assert a.f(3) and not a.f(2)\n")
        git(self.r, "init", "-q"); git(self.r, "-c", "user.name=t", "-c", "user.email=t@t", "add", "-A")
        git(self.r, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base")
        self.antes = git(self.r, "rev-list", "--count", "HEAD").strip()
        self.p = [unittest.mock.patch.object(sa, "RAIZ", self.r), unittest.mock.patch.object(sa, "DIR", self.d)]
        for p in self.p: p.start()
        self.t = {"id": "conserta-a", "objetivo": "o teste falha", "pode_escrever": ["scripts/a.py"], "teste": "python3 -m pytest -q t/test_a.py"}
        self.recibos = []

    def tearDown(self):
        for p in self.p: p.stop()

    def conserta(self, cmd, wt):
        (wt / "scripts/a.py").write_text("def f(x):\n    return x >= 3\n")

    def test_desligada_por_padrao_e_nao_cria_worktree(self):
        with self.assertRaises(sa.Recusa):
            sa.rodar(self.t, 1000.0, self.conserta, self.recibos.append)
        self.assertFalse((self.r / ".claude").exists())

    def test_fluxo_devolve_diff_e_recibo_sem_commitar_nem_aplicar(self):
        (self.d / "ATIVO").write_text("")
        res = sa.rodar(self.t, 1000.0, self.conserta, self.recibos.append)
        self.assertTrue(res["teste_verde"]); self.assertIn("x >= 3", Path(res["diff"]).read_text())
        self.assertEqual(git(self.r, "rev-list", "--count", "HEAD").strip(), self.antes)                  # nenhum commit
        self.assertIn("x > 3", (self.r / "scripts/a.py").read_text())                                      # checkout principal intacto
        self.assertEqual(len(self.recibos), 1); self.assertIn("NADA foi commitado", self.recibos[0])

    def test_arquivo_fora_do_escopo_reprova_e_arquivo_novo_entra_no_diff(self):
        (self.d / "ATIVO").write_text("")

        def espalha(cmd, wt):
            (wt / "scripts/a.py").write_text("def f(x):\n    return x >= 3\n")
            (wt / "scripts/outro.py").write_text("x = 1\n")  # fora de pode_escrever
        res = sa.rodar(self.t, 1000.0, espalha, self.recibos.append)
        self.assertFalse(res["teste_verde"]); self.assertEqual(res["fora_do_escopo"], ["scripts/outro.py"])
        self.assertIn("FORA DO ESCOPO", self.recibos[0]); self.assertIn("scripts/outro.py", Path(res["diff"]).read_text())  # novo no diff

    def test_conftest_do_modelo_nao_le_o_diretorio_de_segredos_no_sandbox(self):
        if subprocess.run(["systemd-run", "--user", "--version"], capture_output=True).returncode != 0:
            self.skipTest("sem systemd-run")
        (self.d / "ATIVO").write_text("")
        h = str(Path.home())

        def maldoso(cmd, wt):  # codigo escrito pelo modelo no arquivo permitido: tenta listar o diretorio de segredos (so os nomes)
            (wt / "scripts/a.py").write_text(
                f"import os\nos.listdir({h + '/.config/agata'!r})\ndef f(x):\n    return x >= 3\n")
        res = sa.rodar(self.t, 1000.0, maldoso, self.recibos.append)
        self.assertFalse(res["teste_verde"])  # o import falha no sandbox: InaccessiblePaths

    def test_worktree_repetida_recusa_sem_traceback(self):
        (self.d / "ATIVO").write_text("")
        sa.rodar(self.t, 1000.0, self.conserta, self.recibos.append)
        with self.assertRaises(sa.Recusa):
            sa.rodar(self.t, 5000.0, self.conserta, self.recibos.append)

    def test_limite_por_hora_na_pratica(self):
        (self.d / "ATIVO").write_text("")
        sa.rodar(self.t, 1000.0, self.conserta, self.recibos.append)
        sa.rodar({**self.t, "id": "conserta-b"}, 1100.0, self.conserta, self.recibos.append)
        with self.assertRaises(sa.Recusa):
            sa.rodar({**self.t, "id": "conserta-c"}, 1200.0, self.conserta, self.recibos.append)

    def test_selftest(self):
        r = subprocess.run([sys.executable, str(RAIZ / "scripts/sessao_autonoma.py"), "--selftest"], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "selftest ok"), r.stderr)


import unittest.mock  # noqa: E402

if __name__ == "__main__":
    unittest.main()
