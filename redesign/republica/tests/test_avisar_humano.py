"""Testes do avisar_humano.py: o selftest cobre canais, canal caido, repeticao a cada 15 min e pergunta respondida."""
import subprocess, sys, unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]


class AvisarHumano(unittest.TestCase):
    def test_selftest(self):
        r = subprocess.run([sys.executable, str(RAIZ / "scripts/avisar_humano.py"), "--selftest"], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "selftest ok"), r.stderr)
