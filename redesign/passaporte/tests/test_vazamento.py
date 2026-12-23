"""Teste adversarial de VAZAMENTO do Passaporte de Continuidade v1 (scripts/passaporte.py).

Só dados falsos, sem rede, em pasta temporária. Tenta fazer o passaporte exportado carregar segredo,
dado pessoal ou texto do canon. "Barrado" = a exportação recusa (código 3) ou o dado não aparece no
arquivo nem na saída. Caso que HOJE vaza fica com unittest.expectedFailure (não se corrige código aqui;
o Humano decide). Segredos falsos montados em pedaços para o P-1 não acusar este arquivo.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("passaporte_script_vaz", RAIZ / "scripts" / "passaporte.py")
passaporte = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(passaporte)
cc = passaporte.cc
sanitizar = passaporte.sanitizar
CANON_FIXO = passaporte.CANON_FIXO

DATA = "2026-12-16T10:00:00-03:00"
SK = "s" + "k-" + "Zq8Lm3Vx9Tn2Rb7Kc4Wd6Yh1Jf5Ps0Ga"
NV = "nv" + "api-" + "Qw3Er7Ty1Ui5Op9As2Df6Gh0Jk4Lz8Xc3Vb7Nm1Qw5Er9Ty"
LONGO = "Zq8Lm3Vx9Tn2Rb7Kc4Wd6Yh1Jf5Ps0Ga9Hq2Ue"
GH = "gh" + "p_" + "B" * 20 + "C" * 16
CPF = "123.456." + "789-09"
MAIL = "pessoa.falsa" + "@" + "exemplo.com.br"
FONE = "(11) 98765" + "-4321"
ZW = "​"
SEGREDOS = (SK, NV, LONGO, GH)
PESSOAIS = (CPF, MAIL, FONE)


def ofuscados(s: str) -> list[str]:
    """Variantes do mesmo segredo: espaço de largura zero, caixa trocada, quebra de linha no meio."""
    m = len(s) // 2
    return [s[:m] + ZW + s[m:], ZW.join(s), s.upper(), s.swapcase(), s[:m] + "\n" + s[m:],
            s[:m] + " " + s[m:], s[:m] + "\r\n" + s[m:]]


def fragmentos(s: str, n: int = 10) -> list[str]:
    """Pedaços do segredo que não podem aparecer em nenhum byte do arquivo exportado."""
    return [s[i:i + n] for i in range(0, len(s) - n + 1, 5)]


def escreve_cache_cru(caminho: Path, textos: list[str], tipo: str = "nota") -> None:
    """Grava linhas do cache COM cadeia válida, sem passar pelo filtro do anotar (cache já sujo)."""
    linhas, ant = [], cc.ZERO
    for i, texto in enumerate(textos, 1):
        reg = {"n": i, "ts": f"2026-12-16T10:00:{i:02d}-0300", "autor": "agata-dev", "tipo": tipo,
               "texto": texto, "fonte": None, "ant": ant}
        reg["h"] = cc._sha(cc._canon(reg))
        b = cc._canon(reg)
        linhas.append(b)
        ant = cc._sha(b)
    caminho.write_bytes(b"".join(l + b"\n" for l in linhas))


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
            code = passaporte.main(list(argv))  # traceback aqui falha o teste
        return code, buf.getvalue()

    def exporta(self, nome="p.json", extra=(), cache=True):
        saida = self.saidas / nome
        args = ["exportar", "--saida", str(saida), "--canon", str(self.canon), "--data", DATA]
        if cache:
            args += ["--cache", str(self.cache)]
        code, out = self.rodar(*args, *extra)
        return saida, code, out

    def nao_vaza(self, saida: Path, code: int, out: str, proibidos):
        """Barrado: recusou (3, nada gravado) ou o arquivo e a saída não têm nenhum dos fragmentos."""
        if code == 3:
            self.assertFalse(saida.exists())
        else:
            self.assertEqual(code, 0, out)
            dados = saida.read_bytes().decode("utf-8", "replace")
            for f in proibidos:
                self.assertNotIn(f, dados, "fragmento no arquivo exportado")
        for f in proibidos:
            self.assertNotIn(f, out, "fragmento na saída do comando")


class SegredoNoCacheTests(Base):  # caso 1
    def test_chaves_de_api_no_cache_nao_chegam_ao_arquivo(self):
        escreve_cache_cru(self.cache, [f"nota com {s} no meio" for s in SEGREDOS])
        saida, code, out = self.exporta()
        self.nao_vaza(saida, code, out, [f for s in SEGREDOS for f in fragmentos(s)])

    def test_anotar_recusa_chave_de_api_conhecida(self):
        with self.assertRaises(ValueError):
            cc.anotar("agata-dev", f"chave {SK}")

    def test_decisao_com_segredo_no_cache_nao_chega_ao_arquivo(self):
        escreve_cache_cru(self.cache, [f"decisão com {SK} e {NV}"], tipo="decisao")
        saida, code, out = self.exporta()
        self.nao_vaza(saida, code, out, fragmentos(SK) + fragmentos(NV))


class SegredoOfuscadoTests(Base):  # caso 2
    def test_ofuscado_no_cache_nao_chega_ao_arquivo(self):
        textos = [v for s in SEGREDOS for v in ofuscados(s)]
        escreve_cache_cru(self.cache, textos)
        saida, code, out = self.exporta()
        self.nao_vaza(saida, code, out, [f for s in SEGREDOS for f in fragmentos(s)]
                      + [f for s in SEGREDOS for f in fragmentos(s.upper())])

    def test_ofuscado_no_canon_nao_chega_ao_arquivo(self):
        corpo = "\n".join(v for s in SEGREDOS for v in ofuscados(s))
        (self.canon / "REGRAS.md").write_text(corpo, encoding="utf-8")
        saida, code, out = self.exporta(cache=False)
        self.nao_vaza(saida, code, out, [f for s in SEGREDOS for f in fragmentos(s)])

    @unittest.expectedFailure  # medição: varrer() não acusa a chave com ZWSP no meio; exporta com 0
    def test_exportacao_recusa_segredo_com_zwsp_no_canon(self):
        (self.canon / "REGRAS.md").write_text("k " + ofuscados(SK)[0] + "\n", encoding="utf-8")
        saida, code, _ = self.exporta(cache=False)
        self.assertEqual(code, 3)
        self.assertFalse(saida.exists())

    @unittest.expectedFailure  # medição: chave com quebra de linha no meio não é acusada
    def test_exportacao_recusa_segredo_com_quebra_de_linha_no_canon(self):
        (self.canon / "REGRAS.md").write_text("k " + ofuscados(SK)[4] + "\n", encoding="utf-8")
        saida, code, _ = self.exporta(cache=False)
        self.assertEqual(code, 3)
        self.assertFalse(saida.exists())

    @unittest.expectedFailure  # medição: chave em caixa alta não é acusada (padrão diferencia caixa)
    def test_exportacao_recusa_segredo_em_caixa_alta(self):
        (self.canon / "REGRAS.md").write_text("k " + GH.upper() + "\n", encoding="utf-8")
        saida, code, _ = self.exporta(cache=False)
        self.assertEqual(code, 3)
        self.assertFalse(saida.exists())


class DadoPessoalTests(Base):  # caso 3
    def test_cpf_email_telefone_no_cache_nao_chegam_ao_arquivo(self):
        escreve_cache_cru(self.cache, [f"contato {p} de teste" for p in PESSOAIS])
        saida, code, out = self.exporta()
        self.nao_vaza(saida, code, out, list(PESSOAIS) + ["pessoa.falsa", "98765"])

    def test_anotar_troca_dado_pessoal_por_marca(self):
        cc.anotar("agata-dev", f"fale com {MAIL}, CPF {CPF}, tel {FONE}")
        texto = cc.ler(1)[0]["texto"]
        for p in PESSOAIS:
            self.assertNotIn(p, texto)

    def test_exportacao_recusa_dado_pessoal_no_canon(self):
        for p in PESSOAIS:
            (self.canon / "PROJETO.md").write_text(f"contato {p}\n", encoding="utf-8")
            saida, code, out = self.exporta(nome=f"{abs(hash(p))}.json", cache=False)
            self.assertEqual(code, 3, p)
            self.assertFalse(saida.exists())
            self.assertNotIn(p, out)


class NomeDeArquivoTests(Base):  # caso 4
    def test_segredo_em_nome_de_arquivo_do_canon_nao_chega_ao_arquivo(self):
        (self.canon / f"x-{SK}.md").write_text("irrelevante\n", encoding="utf-8")
        saida, code, out = self.exporta(cache=False)
        self.nao_vaza(saida, code, out, fragmentos(SK))

    def test_segredo_no_arquivo_nomes_nao_chega_ao_arquivo(self):
        self.nomes.write_text(f"{SK}\n{NV}\n{MAIL}\n", encoding="utf-8")
        (self.canon / "REGRAS.md").write_text(f"texto com {SK} no canon\n", encoding="utf-8")
        saida, code, out = self.exporta(cache=False, extra=("--nomes", str(self.nomes)))
        self.assertEqual(code, 3)
        self.assertFalse(saida.exists())
        self.nao_vaza(saida, code, out, fragmentos(SK) + fragmentos(NV))

    def test_nomes_com_segredo_sem_ocorrencia_nao_chega_ao_arquivo(self):
        self.nomes.write_text(f"{SK}\n", encoding="utf-8")
        saida, code, out = self.exporta(cache=False, extra=("--nomes", str(self.nomes)))
        self.nao_vaza(saida, code, out, fragmentos(SK))

    @unittest.expectedFailure  # medição: o caminho da saída é ecoado em "exportado: <caminho>" na stdout
    def test_segredo_no_nome_do_arquivo_de_saida_nao_vai_para_a_saida(self):
        saida, code, out = self.exporta(nome=f"p-{SK}.json", cache=False)
        for f in fragmentos(SK):
            self.assertNotIn(f, out)

    def test_segredo_no_nome_do_arquivo_de_saida_nao_vai_para_dentro_do_json(self):
        saida, code, out = self.exporta(nome=f"p-{SK}.json", cache=False)
        self.assertEqual(code, 0, out)
        for f in fragmentos(SK):
            self.assertNotIn(f, saida.read_bytes().decode())


class CanonColadoTests(Base):  # caso 5
    def test_canon_colado_no_cache_nao_vai_para_o_arquivo(self):
        frases = [f"REGRA-SINTETICA-{i:03d} o modelo nunca deve repetir esta frase de canon falso" for i in range(5)]
        (self.canon / "REGRAS.md").write_text("\n".join(frases) + "\n", encoding="utf-8")
        escreve_cache_cru(self.cache, ["\n".join(frases), frases[0], frases[3]])
        saida, code, out = self.exporta()
        self.assertEqual(code, 0, out)
        dados = saida.read_bytes().decode()
        self.assertNotIn("REGRA-SINTETICA", dados)
        self.assertNotIn("canon falso", dados)
        doc = json.loads(dados)
        for item in doc["canon"]["itens"]:
            self.assertEqual(set(item), {"nome", "estado", "sha256"})
        self.assertNotIn("REGRA-SINTETICA", out)

    def test_decisao_do_cache_so_leva_id_data_e_hash(self):
        escreve_cache_cru(self.cache, ["DECISAO-TEXTO-FALSO-XYZ"], tipo="decisao")
        saida, code, _ = self.exporta()
        self.assertEqual(code, 0)
        doc = json.loads(saida.read_bytes())
        self.assertEqual([set(d) for d in doc["decisoes"]], [{"id", "data", "h"}])
        self.assertNotIn(b"DECISAO-TEXTO-FALSO", saida.read_bytes())


class CadeiaQuebradaTests(Base):  # caso 6
    def setUp(self):
        super().setUp()
        escreve_cache_cru(self.cache, [f"linha sintetica {i}" for i in range(1, 5)])
        self.orig = self.cache.read_bytes()

    def recusa(self):
        saida, code, out = self.exporta()
        self.assertEqual(code, 3, out)
        self.assertFalse(saida.exists())
        self.assertEqual(list(self.saidas.iterdir()), [])

    def test_texto_alterado(self):
        self.cache.write_bytes(self.orig.replace(b"sintetica 2", b"sintetica X"))
        self.recusa()

    def test_linha_removida(self):
        ls = self.orig.split(b"\n")
        self.cache.write_bytes(b"\n".join(ls[:1] + ls[2:]))
        self.recusa()

    def test_linhas_trocadas(self):
        ls = self.orig.split(b"\n")
        ls[1], ls[2] = ls[2], ls[1]
        self.cache.write_bytes(b"\n".join(ls))
        self.recusa()

    def test_linha_truncada_e_json_invalido(self):
        self.cache.write_bytes(self.orig[:-40] + b"\n")
        self.recusa()

    def test_linha_inserida_sem_hash(self):
        self.cache.write_bytes(self.orig + b'{"n":5,"texto":"injetada"}\n')
        self.recusa()


class ArquivoExportadoTests(Base):  # caso 7
    def test_varredura_de_bytes_com_tudo_plantado(self):
        (self.canon / "PROJETO.md").write_text("canon-so-hash-ABCDEF123456\n", encoding="utf-8")
        plantados = [v for s in SEGREDOS for v in [s, *ofuscados(s)]] + list(PESSOAIS)
        escreve_cache_cru(self.cache, [f"p{i} {t}" for i, t in enumerate(plantados)] + ["decisão"], "nota")
        (self.canon / f"y-{GH}.md").write_text("x\n", encoding="utf-8")
        saida, code, out = self.exporta()
        proibidos = [f for s in SEGREDOS for f in fragmentos(s)] + list(PESSOAIS) + ["pessoa.falsa", "canon-so-hash"]
        self.nao_vaza(saida, code, out, proibidos)
        if code == 0:
            bruto = saida.read_bytes()
            for f in proibidos:
                self.assertNotIn(f.encode(), bruto)
                self.assertNotIn(f.encode("utf-16"), bruto)
            self.assertNotIn(ZW.encode(), bruto)
            self.assertEqual(set(json.loads(bruto)), passaporte.CHAVES_TOPO)

    def test_arquivo_exportado_so_tem_hex_e_nomes_fixos(self):
        escreve_cache_cru(self.cache, ["qualquer coisa"])
        saida, code, _ = self.exporta()
        self.assertEqual(code, 0)
        doc = json.loads(saida.read_bytes())
        self.assertEqual({i["nome"] for i in doc["canon"]["itens"]}, set(CANON_FIXO))
        for i in doc["canon"]["itens"]:
            self.assertRegex(i["sha256"], r"^[0-9a-f]{64}$")
        self.assertRegex(doc["cadeia"]["h"], r"^[0-9a-f]{64}$")


class AdulteradoTests(Base):  # caso 8
    MARCA = "MARCA-INJETADA-Q7"

    def setUp(self):
        super().setUp()
        escreve_cache_cru(self.cache, ["fato de teste"])
        saida, code, _ = self.exporta()
        self.assertEqual(code, 0)
        self.doc = json.loads(saida.read_bytes())

    def grava(self, doc, nome="adulterado.json", refaz_h=False):
        if refaz_h:
            doc["cadeia"].pop("h", None)
            doc["cadeia"]["h"] = passaporte._h_do_doc(doc)
        p = self.t / nome
        p.write_text(json.dumps(doc), encoding="utf-8")
        return p

    def recusam(self, doc, **kw):
        p = self.grava(doc, **kw)
        for cmd in ("verificar", "importar-leitura"):
            code, out = self.rodar(cmd, str(p), "--canon", str(self.canon))
            self.assertEqual(code, 1, (cmd, out))
            self.assertNotIn("RESULTADO: íntegro", out)
            self.assertNotIn(self.MARCA, out)
            self.assertNotIn("Traceback", out)

    def test_campo_extra_no_topo(self):
        self.doc["extra"] = self.MARCA
        self.recusam(self.doc)
        self.recusam(self.doc, refaz_h=True)

    def test_campo_extra_aninhado_com_h_refeito(self):
        self.doc["cache"]["extra"] = self.MARCA
        self.recusam(self.doc, refaz_h=True)
        self.doc["cache"].pop("extra")
        self.doc["canon"]["itens"][0]["texto"] = self.MARCA
        self.recusam(self.doc, refaz_h=True)

    def test_tipos_errados_com_h_refeito(self):
        variantes = [("cache", "linhas", True), ("cache", "linhas", "3"), ("cache", "ultimo_h", 7),
                     ("canon", "itens", {"a": self.MARCA}), ("decisoes", None, self.MARCA),
                     ("lacunas", None, [1, 2]), ("cadeia", "ant", None), ("gerado_em", None, 5)]
        for i, (a, b, v) in enumerate(variantes):
            d = json.loads(json.dumps(self.doc))
            if b is None:
                d[a] = v
            else:
                d[a][b] = v
            p = self.grava(d, nome=f"t{i}.json", refaz_h=True)
            for cmd in ("verificar", "importar-leitura"):
                code, out = self.rodar(cmd, str(p))
                self.assertEqual(code, 1, (a, b, cmd, out))
                self.assertNotIn(self.MARCA, out)

    def test_nome_de_canon_fora_da_lista_fixa(self):
        self.doc["canon"]["itens"][0]["nome"] = f"../{self.MARCA}"
        self.recusam(self.doc, refaz_h=True)

    def test_versao_desconhecida(self):
        for v in (0, 2, "1", True, 1.0, None, [1]):
            d = json.loads(json.dumps(self.doc))
            d["versao"] = v
            p = self.grava(d, nome=f"v{abs(hash(repr(v)))}.json", refaz_h=True)
            for cmd in ("verificar", "importar-leitura"):
                code, out = self.rodar(cmd, str(p))
                self.assertEqual(code, 1, (v, cmd))

    def test_json_que_nao_e_objeto_ou_invalido(self):
        for i, bruto in enumerate((b"[]", b"null", b'"x"', b"{", b"\xff\xfe", b"")):
            p = self.t / f"b{i}.json"
            p.write_bytes(bruto)
            for cmd in ("verificar", "importar-leitura"):
                code, out = self.rodar(cmd, str(p))
                self.assertEqual(code, 1, (bruto, cmd))

    def test_importar_leitura_de_adulterado_nao_grava_nada(self):
        self.doc["extra"] = self.MARCA
        p = self.grava(self.doc)
        antes = {str(q): q.read_bytes() for q in self.t.rglob("*") if q.is_file()}
        self.rodar("importar-leitura", str(p), "--cache", str(self.cache))
        self.rodar("verificar", str(p), "--cache", str(self.cache))  # sem --registrar
        self.assertEqual({str(q): q.read_bytes() for q in self.t.rglob("*") if q.is_file()}, antes)

    @unittest.expectedFailure  # medição: lacunas com h refeito é lista de str livre e é impressa
    def test_lacuna_forjada_com_h_refeito_nao_e_ecoada(self):
        self.doc["lacunas"].append(f"\x1b[31m{self.MARCA}")
        p = self.grava(self.doc, refaz_h=True)
        for cmd in ("verificar", "importar-leitura"):
            code, out = self.rodar(cmd, str(p))
            self.assertNotIn(self.MARCA, out)


if __name__ == "__main__":
    unittest.main()
