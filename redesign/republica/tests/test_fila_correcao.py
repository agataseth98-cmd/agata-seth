"""Testes do fila_correcao.py: o selftest cobre dedup (numero nao separa), fechar exige evidencia e reabertura."""
import subprocess, sys, unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]


class FilaCorrecao(unittest.TestCase):
    def test_selftest(self):
        r = subprocess.run([sys.executable, str(RAIZ / "scripts/fila_correcao.py"), "--selftest"], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "selftest ok"), r.stderr)
