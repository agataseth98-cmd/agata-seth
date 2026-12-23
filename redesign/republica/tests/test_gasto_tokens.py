"""Testes do gasto_tokens.py: o selftest cobre leitura tolerante, separacao de pedidos sem latencia de modelo e a estimativa rotulada."""
import subprocess, sys, unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]


class GastoTokens(unittest.TestCase):
    def test_selftest(self):
        r = subprocess.run([sys.executable, str(RAIZ / "scripts/gasto_tokens.py"), "--selftest"], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "selftest ok"), r.stderr)
