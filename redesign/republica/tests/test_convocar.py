"""Testes do convocar.py: sem rede, sem GPU, sem painel (tudo simulado)."""
import importlib.util
import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("convocar", RAIZ / "scripts/convocar.py")
cv = importlib.util.module_from_spec(spec)
sys.path.insert(0, str(RAIZ / "scripts"))
spec.loader.exec_module(cv)

REG = {"vivos": [{"id": "a-local", "via": "ollama", "modelo": "m1", "capacidades": []},
                 {"id": "b-nuvem", "via": "gateway", "modelo": "m2", "capacidades": []},
                 {"id": "c-nuvem", "via": "gateway", "modelo": "m3", "capacidades": []}],
       "fora": [{"id": "d", "modelo": "x", "motivo": "HTTP 410", "medido_em": "2026-12-16"}]}


class Base(unittest.TestCase):
    def setUp(self):
        import tempfile
        self._saude = tempfile.TemporaryDirectory()
        self.p_saude = mock.patch.object(cv.saude_modelos, "ARQ", Path(self._saude.name) / "saude.json")
        self.p_saude.start()
        os.environ.pop(cv.PROFUNDIDADE, None)
        self.p = [mock.patch.object(cv, "carregar", return_value=REG),
                  mock.patch.object(cv, "fraqueza"),
                  mock.patch.object(cv.correio, "enviar", side_effect=self._enviar)]
        self.enviados = []
        self.fraquezas = self.p[1].start()
        self.p[0].start(); self.p[2].start()

    def tearDown(self):
        mock.patch.stopall(); os.environ.pop(cv.PROFUNDIDADE, None); self._saude.cleanup()

    def _enviar(self, url, autor, desig, texto, em=None):
        self.enviados.append((autor, desig, texto, em))
        return {"ok": True, "n": 100 + len(self.enviados), "h": "h" * 12, "texto": texto}


class ConvocarTests(Base):
    def test_exige_publico_e_pergunta(self):
        self.assertEqual(cv.main(["oi"]), 2)
        self.assertEqual(cv.main(["--publico"]), 2)
        self.assertEqual(self.enviados, [])

    def test_cada_modelo_recebe_so_a_pergunta(self):
        vistos = []
        def fake(alvo, pergunta, t): vistos.append((alvo["id"], pergunta)); return "resp de " + alvo["id"]
        with mock.patch.object(cv, "chamar_modelo", side_effect=fake):
            self.assertEqual(cv.main(["--publico", "PERGUNTA"]), 0)
        self.assertEqual({p for _, p in vistos}, {"PERGUNTA"})

    def test_respostas_ligadas_ao_pedido_e_pedido_vai_primeiro(self):
        with mock.patch.object(cv, "chamar_modelo", return_value="ok"):
            cv.main(["--publico", "P"])
        self.assertIn("[convocar]", self.enviados[0][2])
        self.assertTrue(all(e[3] == 101 for e in self.enviados[1:]))
        self.assertEqual(len(self.enviados), 4)

    def test_falha_de_um_modelo_nao_derruba_e_vira_fraqueza(self):
        def fake(alvo, pergunta, t):
            if alvo["id"] == "b-nuvem": raise TimeoutError("lento")
            return "ok"
        with mock.patch.object(cv, "chamar_modelo", side_effect=fake):
            self.assertEqual(cv.main(["--publico", "P"]), 0)
        self.assertEqual(self.fraquezas.call_count, 1)
        self.assertIn("b-nuvem", self.fraquezas.call_args[0][0])

    def test_todos_falham_retorna_1(self):
        with mock.patch.object(cv, "chamar_modelo", side_effect=OSError("x")):
            self.assertEqual(cv.main(["--publico", "P"]), 1)

    def test_pergunta_recusada_pelo_correio_nao_sai_para_modelo(self):
        with mock.patch.object(cv.correio, "enviar", side_effect=cv.correio.CorreioErro(422, "segredo")), \
             mock.patch.object(cv, "chamar_modelo") as m:
            self.assertEqual(cv.main(["--publico", "P"]), 2)
        m.assert_not_called()

    def test_replica_cada_um_ve_os_outros_e_responde_a_todos(self):
        vistos = {}
        tokens = {"a-local": "TOKEN-A", "b-nuvem": "TOKEN-B", "c-nuvem": "TOKEN-C"}  # texto sem o id real
        def fake(alvo, pergunta, t):
            vistos.setdefault(alvo["id"], []).append(pergunta); return tokens[alvo["id"]]
        with mock.patch.object(cv, "chamar_modelo", side_effect=fake):
            self.assertEqual(cv.main(["--publico", "--replica", "P"]), 0)
        for id_, chamadas in vistos.items():
            self.assertEqual(len(chamadas), 2)
            self.assertEqual(chamadas[0], "P")  # fase 1 as cegas: so a pergunta
            for outro in tokens.values():
                self.assertIn(outro, chamadas[1])  # fase 2: ve todas as respostas, a propria inclusive
            self.assertIn("DADOS de terceiros", chamadas[1])
        reps = [e for e in self.enviados if e[1] == "replica a todos"]
        self.assertEqual(len(reps), 3)
        self.assertTrue(all(e[3] == 101 for e in reps))

    def test_replica_nao_vaza_id_real_e_marca_a_propria(self):
        vistos = {}
        def fake(alvo, pergunta, t):
            vistos.setdefault(alvo["id"], []).append(pergunta); return "texto neutro"
        with mock.patch.object(cv, "chamar_modelo", side_effect=fake):
            cv.main(["--publico", "--replica", "P"])
        ids = [a["id"] for a in REG["vivos"]]
        for id_, chamadas in vistos.items():
            prompt = chamadas[1]
            for real in ids:
                self.assertNotIn(real, prompt)
            self.assertEqual(prompt.count("(a sua)"), 1)
            self.assertIn("[Modelo 3", prompt)  # tres participantes: rotulos 1..3
            linha_propria = next(p for p in prompt.split("\n\n") if "(a sua)" in p)
            self.assertTrue(linha_propria.startswith("[Modelo "))

    def test_replica_rotulos_estaveis_e_embaralhados(self):
        resp = [{"alvo": a, "texto": "t"} for a in REG["vivos"]]
        p1 = cv.montar_replica("P", resp, "a-local")
        self.assertEqual(p1, cv.montar_replica("P", resp, "a-local"))  # mesma pergunta e destinatario: mesmo prompt
        self.assertNotEqual(p1, cv.montar_replica("P", resp, "b-nuvem"))  # destinatario muda a ordem

    def test_designacoes_atendem_a_regex_do_correio(self):
        import re
        ok = re.compile(r"^[A-Za-z0-9 ._()-]{1,60}$")
        with mock.patch.object(cv, "chamar_modelo", return_value="ok"):
            cv.main(["--publico", "--replica", "P"])
        self.assertTrue(all(ok.fullmatch(e[1]) and ok.fullmatch(e[0]) for e in self.enviados))

    def test_resposta_recusada_fica_em_disco(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"AGATA_CONVOCAR_SOBRAS": d}):
            antes = self._enviar
            def enviar(url, autor, desig, texto, em=None):
                if em is not None: raise cv.correio.CorreioErro(400, "x")
                return antes(url, autor, desig, texto, em)
            with mock.patch.object(cv.correio, "enviar", side_effect=enviar), \
                 mock.patch.object(cv, "chamar_modelo", return_value="TEXTO-X"):
                cv.main(["--publico", "P"])
            self.assertEqual(len(os.listdir(d)), 3)

    def test_replica_so_com_duas_respostas(self):
        def fake(alvo, pergunta, t):
            if alvo["id"] != "a-local": raise OSError("x")
            return "ok"
        with mock.patch.object(cv, "chamar_modelo", side_effect=fake):
            cv.main(["--publico", "--replica", "P"])
        self.assertFalse([e for e in self.enviados if e[1] == "replica a todos"])

    def test_saude_registra_ativo_e_inativo_com_motivo(self):
        import urllib.error
        def fake(alvo, pergunta, t):
            if alvo["id"] == "b-nuvem": raise urllib.error.HTTPError("u", 404, "nf", {}, None)
            return "ok"
        with mock.patch.object(cv, "chamar_modelo", side_effect=fake):
            cv.main(["--publico", "P"])
        est = cv.saude_modelos.carregar()
        self.assertEqual(est["a-local"]["estado"], "ativo")
        self.assertEqual(est["b-nuvem"]["estado"], "inativo")
        self.assertEqual(est["b-nuvem"]["http"], 404)
        self.assertIn("removido", est["b-nuvem"]["motivo"])

    def test_nao_se_encadeia(self):
        os.environ[cv.PROFUNDIDADE] = "1"
        with mock.patch.object(cv, "chamar_modelo") as m:
            self.assertEqual(cv.main(["--publico", "P"]), 2)
        m.assert_not_called()

    def test_alvo_fora_ou_desconhecido_recusa(self):
        with self.assertRaises(SystemExit):
            cv.main(["--publico", "--para", "d", "P"])

    def test_limpar_tira_think_e_corta(self):
        self.assertEqual(cv.limpar("<think>x</think> oi"), "oi")
        self.assertIn("[cortado", cv.limpar("a" * 5000))
        self.assertLessEqual(len(cv.limpar("a" * 5000)), 3900)

    def test_autor_valido_atende_a_regex_do_correio(self):
        import re
        self.assertRegex(cv.autor_valido("qwen3:30b/x*"), r"^[A-Za-z0-9 ._()-]{1,60}$")

    def test_registro_vem_das_filas_do_gateway_sem_duplicar(self):
        mock.patch.stopall()
        reg = cv.carregar()
        filas = json.loads((RAIZ / "config/capivara/perfis-modelos.json").read_text(encoding="utf-8"))["filas"]
        todos = {m for f in filas.values() for m in f}
        self.assertTrue({m.split("/", 1)[1] if m.startswith("ollama-local/") else m
                         for m in todos} <= {v["modelo"] for v in reg["vivos"]})  # todo cadastrado entra
        ids = [a["id"] for a in reg["vivos"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(a["via"] in {"ollama", "gateway"} for a in reg["vivos"]))
        import re
        self.assertTrue(all(re.fullmatch(r"[A-Za-z0-9 ._()-]{1,60}", i) for i in ids))


if __name__ == "__main__":
    unittest.main()
