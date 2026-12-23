"""Testes do impedimentos.py: o selftest cobre registrar, verificar e a recusa de liberacao sem gabarito completo."""
import subprocess, sys, unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]


class Impedimentos(unittest.TestCase):
    def test_selftest(self):
        r = subprocess.run([sys.executable, str(RAIZ / "scripts/impedimentos.py"), "--selftest"], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "selftest ok"), r.stderr)
