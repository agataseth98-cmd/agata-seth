"""Testes do conferir_anonimato.py: o selftest cobre achar, lista vazia e nome ausente (sem escrever nome real no repositorio)."""
import subprocess, sys, unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]


class Anonimato(unittest.TestCase):
    def test_selftest(self):
        r = subprocess.run([sys.executable, str(RAIZ / "scripts/conferir_anonimato.py"), "--selftest"], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "selftest ok"), r.stderr)


class Pendencias(unittest.TestCase):
    def test_selftest(self):
        r = subprocess.run([sys.executable, str(RAIZ / "scripts/pendencias.py"), "--selftest"], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "selftest ok"), r.stderr)
