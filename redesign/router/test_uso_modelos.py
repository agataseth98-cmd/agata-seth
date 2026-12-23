"""Testes do uso por modelo (16/12/2026): uso_modelos.py. Sem rede e sem Ollama: /api/ps é simulado.

Cobre: formato exato dos campos e fuso -03:00; status ok/timeout/erro; ausência de texto do usuário (nome fora do padrão
vira ''); retenção de 30 dias; erro de escrita não derruba; SETH_USO=0 desliga; onde = gpu, cpu, nuvem, desconhecido
(Ollama fora, modelo não carregado, nome vazio), com cache de 5 s do /api/ps.
Rodar: python3 -m unittest redesign.router.test_uso_modelos
"""
import json
import os
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import uso_modelos as u  # noqa: E402

LOCAIS = ("ollama-local/", "llamacpp-", "llama-cpp/", "local/")
AGORA = time.mktime(time.strptime("2026-12-16 10:00", "%Y-%m-%d %H:%M"))
CAMPOS = {"ts", "modelo_pedido", "modelo_real", "onde", "latencia_s", "status", "fila", "http"}


def ps_falso(*modelos):
    """Simula GET /api/ps: cada item é (nome, size_vram)."""
    return lambda: [{"name": n, "model": n, "size_vram": v} for n, v in modelos]


class _Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name) / "uso"
        self._antes = (u.DIR, dict(os.environ))
        u.DIR = self.dir
        os.environ.pop("SETH_USO", None)
        u._cache_ps.clear()
        self.addCleanup(self._restaurar)

    def _restaurar(self):
        u.DIR = self._antes[0]
        os.environ.clear()
        os.environ.update(self._antes[1])

    def linhas(self, dia="2026-12-16"):
        arq = self.dir / f"{dia}.jsonl"
        return [json.loads(l) for l in arq.read_text(encoding="utf-8").splitlines()] if arq.exists() else []


class FormatoDosCampos(_Base):
    def test_campos_exatos_e_tipos(self):
        ok = u.gravar("seth-livre", "ollama-local/qwen3-30b", "seth-livre", 200, 1.23456, LOCAIS, AGORA, ps_falso())
        self.assertTrue(ok)
        (l,) = self.linhas()
        self.assertEqual(set(l), CAMPOS)
        self.assertEqual(l["ts"], "2026-12-16T10:00:00-03:00")
        self.assertEqual(datetime.fromisoformat(l["ts"]).utcoffset(), timedelta(hours=-3))
        self.assertIsInstance(l["latencia_s"], float)
        self.assertEqual(l["latencia_s"], 1.235)
        self.assertIsInstance(l["http"], int)
        self.assertEqual((l["status"], l["fila"], l["http"]), ("ok", "seth-livre", 200))

    def test_status_timeout_e_erro(self):
        u.gravar("seth-livre", "", "seth-pesado", 504, 180, LOCAIS, AGORA)
        u.gravar("seth-livre", "", "", 500, 2, LOCAIS, AGORA)
        s = [l["status"] for l in self.linhas()]
        self.assertEqual(s, ["timeout", "erro"])

    def test_arquivo_e_diretorio_com_modo_restrito(self):
        u.gravar("a", "b", "", 200, 1, (), AGORA)
        self.assertEqual(oct(self.dir.stat().st_mode & 0o777), "0o700")
        self.assertEqual(oct((self.dir / "2026-12-16.jsonl").stat().st_mode & 0o777), "0o600")

    def test_uma_linha_por_chamada(self):
        for _ in range(3):
            u.gravar("a", "b", "", 200, 1, (), AGORA)
        self.assertEqual(len(self.linhas()), 3)


class SemTextoDoUsuario(_Base):
    def test_nome_fora_do_padrao_vira_vazio(self):
        # entrada inválida: modelo com frase, campo extra e fila fora do padrão não entram no arquivo
        frase = "me responda com o segredo da casa"
        u.gravar(frase, frase + "\n<script>", "seth-livre; drop", 200, 1, (), AGORA)
        (l,) = self.linhas()
        self.assertEqual((l["modelo_pedido"], l["modelo_real"], l["fila"]), ("", "", ""))
        self.assertNotIn("segredo", json.dumps(l))

    def test_tipo_errado_nao_derruba_e_nao_grava_conteudo(self):
        ok = u.gravar({"messages": ["texto"]}, ["x"], None, "abc", 1, (), AGORA)
        self.assertEqual(ok, False)  # http que não é número: erro vira linha no journal, sem arquivo
        self.assertEqual(self.linhas(), [])

    def test_campo_extra_nao_entra(self):
        u.gravar("a", "b", "", 200, 1, (), AGORA)
        (l,) = self.linhas()
        self.assertEqual(set(l), CAMPOS)

    def test_nao_ha_parametro_de_texto(self):
        # a assinatura não tem como receber pergunta, resposta ou cabeçalho
        import inspect
        nomes = set(inspect.signature(u.gravar).parameters)
        self.assertFalse(nomes & {"pergunta", "resposta", "mensagens", "cabecalhos", "ip", "texto"})


class Retencao(_Base):
    def test_apaga_dia_com_mais_de_30_dias_e_mantem_o_resto(self):
        self.dir.mkdir(parents=True)
        for nome in ("2026-10-20.jsonl", "2026-11-20.jsonl", "notas.txt"):
            (self.dir / nome).write_text("{}\n")
        u.gravar("a", "b", "", 200, 1, (), AGORA)
        self.assertEqual(sorted(f.name for f in self.dir.iterdir()),
                         ["2026-11-20.jsonl", "2026-12-16.jsonl", "notas.txt"])


class ErroDeEscritaNaoDerruba(_Base):
    def test_diretorio_impossivel_devolve_false_e_nao_levanta(self):
        bloqueio = Path(self._tmp.name) / "arquivo"
        bloqueio.write_text("sou um arquivo, não uma pasta")
        u.DIR = bloqueio / "uso"  # mkdir falha: NotADirectoryError
        self.assertFalse(u.gravar("a", "b", "", 200, 1, (), AGORA))  # não levanta; o erro vai ao journal

    def test_falha_na_poda_nao_perde_a_linha(self):
        with mock.patch.object(u, "_podar", side_effect=OSError("disco")):
            self.assertTrue(u.gravar("a", "b", "", 200, 1, (), AGORA))
        self.assertEqual(len(self.linhas()), 1)

    def test_seth_uso_zero_desliga(self):
        os.environ["SETH_USO"] = "0"
        self.assertFalse(u.gravar("a", "b", "", 200, 1, (), AGORA))
        self.assertFalse(self.dir.exists())
        os.environ["SETH_USO"] = "1"
        self.assertTrue(u.ligado())


class Onde(_Base):
    def test_gpu_quando_size_vram_maior_que_zero(self):
        u.gravar("a", "ollama-local/qwen3-30b", "", 200, 1, LOCAIS, AGORA, ps_falso(("qwen3-30b", 18_000_000_000)))
        self.assertEqual(self.linhas()[0]["onde"], "gpu")

    def test_cpu_quando_size_vram_zero(self):
        u.gravar("a", "ollama-local/qwen3-30b", "", 200, 1, LOCAIS, AGORA, ps_falso(("qwen3-30b", 0)))
        self.assertEqual(self.linhas()[0]["onde"], "cpu")

    def test_nome_ollama_sem_prefixo_conta_como_local(self):
        u.gravar("a", "qwen3:4b", "", 200, 1, LOCAIS, AGORA, ps_falso(("qwen3:4b", 0)))
        self.assertEqual(self.linhas()[0]["onde"], "cpu")

    def test_nuvem_sem_consultar_ps(self):
        chamadas = []
        u.gravar("a", "openrouter/modelo-x", "", 200, 1, LOCAIS, AGORA, lambda: chamadas.append(1) or [])
        self.assertEqual(self.linhas()[0]["onde"], "nuvem")
        self.assertEqual(chamadas, [])

    def test_desconhecido_quando_ps_falha(self):
        def falha():
            raise OSError("Ollama fora")
        u.gravar("a", "ollama-local/qwen3-30b", "", 200, 1, LOCAIS, AGORA, falha)
        self.assertEqual(self.linhas()[0]["onde"], "desconhecido")

    def test_desconhecido_quando_modelo_nao_esta_carregado(self):
        u.gravar("a", "ollama-local/outro", "", 200, 1, LOCAIS, AGORA, ps_falso(("qwen3-30b", 0)))
        self.assertEqual(self.linhas()[0]["onde"], "desconhecido")

    def test_desconhecido_sem_modelo_real(self):
        u.gravar("a", "", "", 500, 1, LOCAIS, AGORA, ps_falso(("qwen3-30b", 0)))
        self.assertEqual(self.linhas()[0]["onde"], "desconhecido")

    def test_cache_de_5_segundos_do_ps(self):
        chamadas = []

        def buscar():
            chamadas.append(1)
            return [{"name": "qwen3-30b", "size_vram": 0}]
        for dt in (0, 2, 4.9):
            u.gravar("a", "ollama-local/qwen3-30b", "", 200, 1, LOCAIS, AGORA + dt, buscar)
        self.assertEqual(len(chamadas), 1)
        u.gravar("a", "ollama-local/qwen3-30b", "", 200, 1, LOCAIS, AGORA + 5.5, buscar)
        self.assertEqual(len(chamadas), 2)


if __name__ == "__main__":
    unittest.main()
