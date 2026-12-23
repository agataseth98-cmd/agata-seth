"""Sombra da opcao C: o corretor pega vazamento, acao errada e PARAR ignorado; sem chamar modelo."""
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]


class SombraC(unittest.TestCase):
    def test_selftest(self):
        r = subprocess.run([sys.executable, str(RAIZ / "scripts/sombra_c.py"), "--selftest"], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "selftest ok"), r.stderr)



class SombraVariantes(unittest.TestCase):
    def test_selftest_do_compor(self):
        r = subprocess.run([sys.executable, str(RAIZ / "scripts/sombra_variantes.py"), "--selftest"], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip().splitlines()[-1]), (0, "selftest ok"), r.stderr)


if __name__ == "__main__":
    unittest.main()
