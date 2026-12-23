"""Registro de melhorias (aprimoramento): derivado do git e da fila, so leitura."""
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]


class Melhorias(unittest.TestCase):
    def test_selftest(self):
        r = subprocess.run([sys.executable, str(RAIZ / "scripts/melhorias.py"), "--selftest"], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "selftest ok"), r.stderr)

    def test_saida_real_tem_as_duas_secoes(self):
        r = subprocess.run([sys.executable, str(RAIZ / "scripts/melhorias.py"), "5"], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("## Abertas", r.stdout); self.assertIn("## Feitas", r.stdout)


if __name__ == "__main__":
    unittest.main()
