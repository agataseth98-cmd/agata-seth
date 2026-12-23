"""Assimilacao (recado 1849, 16/12/2026): o que um modelo aprende vira texto na skill E e servido pela Alexandria a quem chegar depois.
Ponta a ponta com uma skill temporaria: agata_aprender grava, skills.servir_aprendizados le. Sem isso o aprendizado ficaria so no arquivo."""
import importlib.util
import shutil
import tempfile
import unittest
import unittest.mock
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]


def carregar(nome, caminho):
    s = importlib.util.spec_from_file_location(nome, caminho)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
    return m


class Assimilacao(unittest.TestCase):
    def setUp(self):
        import sys
        sys.path.insert(0, str(RAIZ / "scripts")); sys.path.insert(0, str(RAIZ / "redesign/alexandria"))
        self.aprender = carregar("agata_aprender_t", RAIZ / "scripts/agata_aprender.py")
        self.skills = carregar("skills_t", RAIZ / "redesign/alexandria/skills.py")
        self.repo = Path(tempfile.mkdtemp(dir=Path.home() / ".cache")); self.addCleanup(shutil.rmtree, self.repo, True)
        self.arq = self.repo / ".agents/skills/agata-temporaria/SKILL.md"
        self.arq.parent.mkdir(parents=True)
        self.arq.write_text("---\nname: agata-temporaria\ndescription: teste\n---\n# T\n\n### Aprendizados\n(vazio)\n", encoding="utf-8")
        for m in (self.aprender, self.skills):
            p = unittest.mock.patch.object(m, "REPO", self.repo); p.start(); self.addCleanup(p.stop)

    def test_o_que_foi_aprendido_e_servido(self):
        antes = self.skills.servir_aprendizados("agata-temporaria")
        self.assertEqual(antes["aprendizados"], "(vazio)")
        with unittest.mock.patch("sys.argv", ["x", "--skill", "agata-temporaria", "--autor", "modelo-teste", "A lição do teste. Detalhe medido."]):
            self.assertEqual(self.aprender.main(), 0)
        depois = self.skills.servir_aprendizados("agata-temporaria")
        self.assertTrue(depois["encontrada"]); self.assertIn("A lição do teste", depois["aprendizados"]); self.assertIn("modelo-teste", depois["aprendizados"])
        self.assertNotEqual(antes["sha256"], depois["sha256"])  # quem ja leu sabe que mudou

    def test_skill_inexistente_ou_nome_invalido_nao_e_servida(self):
        self.assertFalse(self.skills.servir_aprendizados("agata-nao-existe")["encontrada"])
        self.assertFalse(self.skills.servir_aprendizados("../etc")["encontrada"])


if __name__ == "__main__":
    unittest.main()
