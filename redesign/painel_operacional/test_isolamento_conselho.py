import unittest
from pathlib import Path

import server


class IsolamentoConselhoTests(unittest.TestCase):
    def test_testes_usam_pasta_temporaria_nao_o_estado_real(self):
        real = Path.home() / ".local/share/agata/painel-conselho"
        self.assertNotIn(real, [server._COUNCIL_DATA_DIR, *server._COUNCIL_DATA_DIR.parents])
        self.assertTrue(str(server._COUNCIL_DATA_DIR).startswith("/tmp") or "agata-conselho-teste-" in str(server._COUNCIL_DATA_DIR))


if __name__ == "__main__":
    unittest.main()
