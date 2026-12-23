"""Testes do Passaporte de Continuidade v1 (spec: redesign/passaporte/spec/spec.md).

Nomes de teste e classes são os de spec/acceptance.json. Canon e cache são sintéticos, em diretório
temporário; o canon e a memória reais nunca são lidos. As fixtures de segredo são montadas em
pedaços para o próprio P-1 não acusar este arquivo.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[3]
SCRIPT = RAIZ / "scripts" / "passaporte.py"
_spec = importlib.util.spec_from_file_location("passaporte_script", SCRIPT)
passaporte = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(passaporte)
cc = passaporte.cc
sanitizar = passaporte.sanitizar
CANON_FIXO = passaporte.CANON_FIXO

DATA = "2026-12-16T10:00:00-03:00"
TOKEN = "gh" + "p_" + "A" * 36  # padrão github-token, montado em pedaços
WRAP = r"""
import sys, json, runpy
abertos = []
def gancho(ev, args):
    if ev == "open" and args and args[0] is not None:
        abertos.append(str(args[0]))
sys.addaudithook(gancho)
sys.argv = sys.argv[1:]
try:
    runpy.run_path(sys.argv[0], run_name="__main__")
except SystemExit:
    pass
print(json.dumps(abertos))
"""


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.t = Path(tmp.name)
        self.canon = self.t / "canon"
        self.canon.mkdir()
        for nome in CANON_FIXO:
            (self.canon / nome).write_text(f"conteúdo sintético de {nome}\n", encoding="utf-8")
        self.cache = self.t / "cache.jsonl"
        self.nomes = self.t / "nomes.txt"
        self.nomes.write_text("", encoding="utf-8")
        self.saidas = self.t / "saidas"
        self.saidas.mkdir()
        for obj, attr, valor in ((cc, "ARQ", self.cache), (cc, "LISTA_P20", self.t / "p20.txt"),
                                 (sanitizar, "NOMES_PROJETO_PATH", str(self.nomes))):
            p = mock.patch.object(obj, attr, valor)
            p.start()
            self.addCleanup(p.stop)

    def rodar(self, *argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = passaporte.main(list(argv))
        return code, buf.getvalue()

    def anota(self, *textos):
        for texto in textos:
            cc.anotar("agata-dev", texto)

    def exporta(self, nome="p.json", extra=()):
        saida = self.saidas / nome
        code, out = self.rodar("exportar", "--saida", str(saida), "--canon", str(self.canon),
                               "--cache", str(self.cache), "--data", DATA, *extra)
        return saida, code, out

    def arvore(self):
        return {str(p.relative_to(self.t)): p.read_bytes() for p in self.t.rglob("*") if p.is_file()}


class SegurancaTests(Base):
    def test_exportar_recusa_segredo_sem_gravar(self):
        (self.canon / "REGRAS.md").write_text("chave de teste " + TOKEN + "\n", encoding="utf-8")
        saida, code, out = self.exporta()
        self.assertEqual(code, 3)
        self.assertFalse(saida.exists())
        self.assertEqual([p for p in self.saidas.iterdir()], [])

    def test_exportar_recusa_dado_pessoal(self):
        self.nomes.write_text("NomeDeTesteZeta\n", encoding="utf-8")
        (self.canon / "PROJETO.md").write_text("contato NomeDeTesteZeta\n", encoding="utf-8")
        saida, code, out = self.exporta()
        self.assertEqual(code, 3)
        self.assertFalse(saida.exists())
        self.assertIn("pessoal-nome-projeto", out)

    def test_sanitizador_indisponivel_fecha_exportacao(self):
        with mock.patch.object(passaporte.sanitizar, "compilar", side_effect=RuntimeError("sem padrões")):
            saida, code, out = self.exporta()
        self.assertEqual(code, 3)
        self.assertFalse(saida.exists())
        self.assertIn("sanitizador indisponível", out)

    def test_relatorio_de_recusa_nao_ecoa_segredo(self):
        (self.canon / "REGRAS.md").write_text("linha de teste " + TOKEN + "\n", encoding="utf-8")
        _, code, out = self.exporta()
        self.assertEqual(code, 3)
        self.assertNotIn("A" * 36, out)
        self.assertNotIn(TOKEN, out)
        self.assertIn("github-token", out)
        self.assertIn("linha 1", out)

    def test_nunca_abre_env(self):
        home = self.t / "home"
        (home / ".config" / "agata").mkdir(parents=True)
        (home / ".config" / "agata" / ".env").write_text("MARCADOR=nao-ler\n", encoding="utf-8")
        env = {**os.environ, "HOME": str(home)}
        cmd = [sys.executable, "-c", WRAP, str(SCRIPT), "exportar", "--saida", str(self.saidas),
               "--canon", str(self.canon), "--cache", str(self.cache), "--data", DATA]
        proc = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=120)
        abertos = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertTrue(any(p.endswith("REGRAS.md") for p in abertos), "gancho de auditoria não viu o canon")
        self.assertFalse(any(Path(p).name == ".env" for p in abertos), abertos)


class ExportarTests(Base):
    def test_exportar_so_hash_sem_texto_de_canon_nem_cache(self):
        (self.canon / "REGRAS.md").write_text("MARCADOR-CANON-7f3a91\n", encoding="utf-8")
        self.anota("MARCADOR-CACHE-9b2c44 texto de teste")
        saida, code, _ = self.exporta()
        self.assertEqual(code, 0)
        dados = saida.read_bytes()
        self.assertNotIn(b"MARCADOR-CANON", dados)
        self.assertNotIn(b"MARCADOR-CACHE", dados)

    def test_manifesto_sha256_confere_com_arquivo(self):
        import hashlib
        saida, code, _ = self.exporta()
        self.assertEqual(code, 0)
        doc = json.loads(saida.read_bytes())
        for item in doc["canon"]["itens"]:
            self.assertEqual(item["estado"], "presente")
            real = hashlib.sha256((self.canon / item["nome"]).read_bytes()).hexdigest()
            self.assertEqual(item["sha256"], real)

    def test_arquivo_ausente_vira_lacuna_declarada(self):
        (self.canon / "FALHAS.md").unlink()
        saida, code, _ = self.exporta()
        self.assertEqual(code, 0)
        doc = json.loads(saida.read_bytes())
        item = next(i for i in doc["canon"]["itens"] if i["nome"] == "FALHAS.md")
        self.assertEqual((item["estado"], item["sha256"]), ("ausente", None))
        self.assertTrue(any("FALHAS.md" in lac and "ausente" in lac for lac in doc["lacunas"]))
        self.assertTrue(any("MEMÓRIAS.md" in lac and "Q2" in lac for lac in doc["lacunas"]))

    def test_exportacao_deterministica(self):
        self.anota("fato um")
        a, _, _ = self.exporta("a.json")
        b, _, _ = self.exporta("b.json")
        self.assertEqual(a.read_bytes(), b.read_bytes())

    def test_cadeia_quebrada_no_cache_reprova_exportacao(self):
        self.anota("primeira linha de teste", "segunda linha de teste")
        self.cache.write_bytes(self.cache.read_bytes().replace(b"segunda linha", b"segundx linha"))
        saida, code, out = self.exporta()
        self.assertEqual(code, 3)
        self.assertFalse(saida.exists())
        self.assertIn("linha 2", out)


class VerificarTests(Base):
    def exportado(self):
        self.anota("fato de verificação")
        saida, code, _ = self.exporta()
        self.assertEqual(code, 0)
        return saida

    def test_alteracao_de_um_byte_reprova_verificacao(self):
        saida = self.exportado()
        dados = bytearray(saida.read_bytes())
        i = dados.index(b'"sha256":"') + len(b'"sha256":"')
        dados[i] = ord("0") if dados[i] != ord("0") else ord("1")
        alterado = self.t / "alterado.json"
        alterado.write_bytes(bytes(dados))
        code, out = self.rodar("verificar", str(alterado))
        self.assertEqual(code, 1)
        self.assertIn("h não bate", out)

    def test_canon_divergente_aparece_no_relatorio(self):
        saida = self.exportado()
        outro = self.t / "canon_outro"
        outro.mkdir()
        for nome in CANON_FIXO:
            (outro / nome).write_text(f"conteúdo sintético de {nome}\n", encoding="utf-8")
        (outro / "REGRAS.md").write_text("regra alterada\n", encoding="utf-8")
        code, out = self.rodar("verificar", str(saida), "--canon", str(outro))
        self.assertEqual(code, 0)
        self.assertIn("canon REGRAS.md: divergente", out)
        self.assertIn("RESULTADO: íntegro", out)

    def test_versao_desconhecida_e_recusada(self):
        saida = self.exportado()
        doc = json.loads(saida.read_bytes())
        for versao in (2, "1", True):
            doc["versao"] = versao
            alvo = self.t / f"versao_{type(versao).__name__}_{versao}.json"
            alvo.write_text(json.dumps(doc), encoding="utf-8")
            code, out = self.rodar("verificar", str(alvo))
            self.assertEqual(code, 1, versao)
            self.assertIn("versão desconhecida", out)

    def test_campo_extra_e_tipo_errado_sao_recusados(self):
        saida = self.exportado()
        doc = json.loads(saida.read_bytes())
        doc["admin"] = True
        alvo = self.t / "extra.json"
        alvo.write_text(json.dumps(doc), encoding="utf-8")
        code, out = self.rodar("verificar", str(alvo))
        self.assertEqual(code, 1)
        self.assertIn("estrutura inesperada", out)


class RegistroTests(Base):
    def test_importar_nao_altera_canon_nem_repo(self):
        self.anota("fato de importação")
        saida, _, _ = self.exporta()
        outro = self.t / "canon_outro"
        outro.mkdir()
        (outro / "REGRAS.md").write_text("divergente\n", encoding="utf-8")
        antes = self.arvore()
        code, out = self.rodar("importar-leitura", str(saida), "--canon", str(outro), "--cache", str(self.cache))
        self.assertEqual(code, 0)
        self.assertEqual(self.arvore(), antes)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            passaporte.main(["importar-leitura", str(saida), "--registrar"])

    def test_registrar_recibo_e_idempotente(self):
        self.anota("fato para recibo")
        saida, _, _ = self.exporta()
        h16 = json.loads(saida.read_bytes())["cadeia"]["h"][:16]
        code1, out1 = self.rodar("verificar", str(saida), "--cache", str(self.cache), "--registrar")
        code2, out2 = self.rodar("verificar", str(saida), "--cache", str(self.cache), "--registrar")
        self.assertEqual((code1, code2), (0, 0))
        self.assertIn("já existia", out2)
        recibos = [json.loads(l) for l in self.cache.read_bytes().split(b"\n")
                   if l.strip() and json.loads(l).get("idempotency_key") == f"passaporte-{h16}"]
        self.assertEqual(len(recibos), 1)

    def test_reversao_apagar_arquivo_nao_altera_nada(self):
        self.anota("fato de reversão")
        antes = {k: v for k, v in self.arvore().items() if k.startswith(("canon", "cache"))}
        saida, code, _ = self.exporta()
        self.assertEqual(code, 0)
        saida.unlink()
        depois = {k: v for k, v in self.arvore().items() if k.startswith(("canon", "cache"))}
        self.assertEqual(antes, depois)


if __name__ == "__main__":
    unittest.main()
