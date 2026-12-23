"""Gabarito factual: o corretor pega data inventada e aceita 'nao consta'; sem chamar modelo."""
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]


class Gabarito(unittest.TestCase):
    def test_selftest(self):
        r = subprocess.run([sys.executable, str(RAIZ / "scripts/gabarito_factual.py"), "--selftest"], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "selftest ok"), r.stderr)


if __name__ == "__main__":
    unittest.main()
