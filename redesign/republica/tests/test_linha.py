"""Linha e cutuca (recado 1852): regra local de leitura que aponta recado sem recibo e conversa parada."""
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]


class Linha(unittest.TestCase):
    def test_selftest(self):
        r = subprocess.run([sys.executable, str(RAIZ / "scripts/linha.py"), "--selftest"], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "selftest ok"), r.stderr)

    def test_retomada_inclui_a_linha(self):
        r = subprocess.run([sys.executable, str(RAIZ / "scripts/retomada.py")], capture_output=True, text=True, timeout=60)
        self.assertIn("CUTUCADAS:", r.stdout, r.stderr)


if __name__ == "__main__":
    unittest.main()
