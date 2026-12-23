"""Compreensao (recado 1849, 16/12/2026): o que o AGENTS.md manda ler ou rodar existe de verdade. Todo modelo parte dele; referencia quebrada
e o modelo seguindo uma instrucao que nao leva a lugar nenhum. So skills (caminho ou 'skill `nome`') e scripts/ citados; nome de modelo nao conta."""
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
TEXTO = (RAIZ / "AGENTS.md").read_text(encoding="utf-8")


def skills_citadas(texto: str) -> set[str]:
    return set(re.findall(r"\.agents/skills/([a-z0-9-]+)/SKILL\.md", texto)) | set(re.findall(r"skill `([a-z0-9-]+)`", texto))


def scripts_citados(texto: str) -> set[str]:
    return set(re.findall(r"`((?:scripts|redesign/[\w/]+)/[\w.-]+\.(?:py|sh))`", texto))


class Compreensao(unittest.TestCase):
    def test_skills_citadas_existem(self):
        citadas = skills_citadas(TEXTO)
        self.assertTrue({"agata-fluxo", "agata-mapear-humano", "agata-voz"} <= citadas, citadas)  # o minimo que o AGENTS.md exige
        faltando = sorted(s for s in citadas if not (RAIZ / ".agents/skills" / s / "SKILL.md").exists())
        self.assertEqual(faltando, [])

    def test_scripts_citados_existem(self):
        citados = scripts_citados(TEXTO)
        self.assertIn("scripts/turno.py", citados)
        self.assertEqual(sorted(c for c in citados if not (RAIZ / c).exists()), [])

    def test_o_regex_pega_o_quebrado_e_ignora_nome_de_modelo(self):
        t = "leia a skill `agata-fantasma`, rode `scripts/nada.py`; cabecalho `agata-seth` so pelo gateway"
        self.assertEqual(skills_citadas(t), {"agata-fantasma"})
        self.assertEqual(scripts_citados(t), {"scripts/nada.py"})


if __name__ == "__main__":
    unittest.main()
