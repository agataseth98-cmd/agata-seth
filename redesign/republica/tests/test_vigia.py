"""Testes do vigia.py: o selftest cobre regra, LLM falso, saida fora da lista e fila; aqui a rodada com Correio simulado."""
import importlib.util, json, tempfile, unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[3]
import sys; sys.path.insert(0, str(RAIZ / "scripts"))
s = importlib.util.spec_from_file_location("vigia", RAIZ / "scripts/vigia.py")
vg = importlib.util.module_from_spec(s); s.loader.exec_module(vg)


class Vigia(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()); self._o = vg.DIR; vg.DIR = self.d

    def tearDown(self):
        vg.DIR = self._o

    def test_selftest(self):
        self.assertEqual(vg.selftest(), 0)

    def test_primeira_rodada_so_marca_ponto_de_partida(self):
        with mock.patch.object(vg.correio, "ler", return_value=[{"n": 9}]):
            self.assertEqual(vg.rodada(chamar=lambda p: "{}", recibo=False), 0)
        self.assertEqual(json.loads((self.d / "estado.json").read_text())["ultimo_n"], 9)

    def test_rodada_acorda_claude_e_ignora_proprios_e_modelos(self):
        (self.d / "estado.json").write_text(json.dumps({"ultimo_n": 9}))
        novos = [{"n": 10, "autor": "Muse Spark", "designacao": "Seth", "texto": "Claude, faca X", "h": "a"},
                 {"n": 11, "autor": "carteiro", "texto": "Claude, oi"},
                 {"n": 12, "autor": "gemini", "designacao": "replica a todos", "texto": "Claude, oi"}]
        with mock.patch.object(vg.correio, "_chamar", return_value={"recados": novos}), \
             mock.patch.object(vg.correio, "TOKENS", self.d / "sem-tokens.json"):  # sem tokens: nao depende do arquivo real da Maquina
            self.assertEqual(vg.rodada(recibo=False), 1)
        linhas = (self.d / "acordar-claude.jsonl").read_text().splitlines()
        self.assertEqual([json.loads(x)["n"] for x in linhas], [10])
        self.assertEqual(json.loads((self.d / "estado.json").read_text())["ultimo_n"], 12)


class AutorVerificado(unittest.TestCase):
    def test_privilegiado_so_vale_verificado_quando_ha_tokens(self):
        import unittest.mock as m
        r = {"n": 1, "autor": "carteiro", "texto": "Claude, faca X"}
        with m.patch.object(vg.correio, "tokens_ativos", return_value=True):
            self.assertEqual(vg.classificar(dict(r, verificado=True))[0], "ninguem")   # o proprio carteiro, verificado
            self.assertEqual(vg.mecanico(dict(r, verificado=False)), "claude")         # o ataque: nome sem token nao vale
        with m.patch.object(vg.correio, "tokens_ativos", return_value=False):
            self.assertEqual(vg.mecanico(r), "ninguem")                                 # sem tokens: comportamento antigo


class SessaoViva(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(dir=Path.home() / ".cache"))
        self.p1 = mock.patch.object(vg, "DIR", self.d); self.p1.start()
        self.p2 = mock.patch.object(vg.fila_correcao, "registrar"); self.reg = self.p2.start()
        self.avisos = []
        self.ligada = "bash /home/u/agata/scripts/vigia_acordar.sh\ntail -F x\n"
        self.fila = self.d / "acordar-claude.jsonl"

    def tearDown(self):
        self.p1.stop(); self.p2.stop()

    def roda(self, agora, ps):
        return vg.vigiar_sessao(agora, lambda: ps, lambda t, x: self.avisos.append(x))

    def test_detecta_a_sessao_sem_casar_o_proprio_comando(self):
        self.assertTrue(vg.sessao_viva(lambda: self.ligada))
        self.assertFalse(vg.sessao_viva(lambda: "grep vigia_acordar.sh\npython3 outra\n"))

    def test_so_avisa_com_recado_esperando_e_sem_sessao_ha_10_min(self):
        self.fila.write_text(json.dumps({"n": 5}) + "\n")
        self.assertFalse(self.roda(1000, self.ligada))                 # sessao viva: marca o n 5 como visto
        self.fila.write_text(json.dumps({"n": 5}) + "\n" + json.dumps({"n": 6}) + "\n")
        self.assertFalse(self.roda(1100, ""))                          # recado 6 espera, mas so ha 0 s sem sessao
        self.assertFalse(self.roda(1500, ""))                          # 400 s: ainda nao
        self.assertTrue(self.roda(1800, ""))                           # 700 s: avisa
        self.assertEqual(len(self.avisos), 1); self.assertIn("1 recado", self.avisos[0]); self.reg.assert_called_once()
        self.assertFalse(self.roda(2000, ""))                          # nao repete antes de 15 min
        self.assertFalse(self.roda(2000, self.ligada))                 # sessao voltou: zera


class AcordarGarantido(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(dir=Path.home() / ".cache"))
        self.p1 = mock.patch.object(vg, "DIR", self.d); self.p1.start()
        self.p2 = mock.patch.object(vg.fila_correcao, "registrar"); self.reg = self.p2.start()
        self.fila = self.d / "acordar-claude.jsonl"; self.avisos = []
        self.fila.write_text(json.dumps({"n": 7, "autor": "Seth", "via": "regra", "resumo": "x", "ts": 1000.0}) + "\n"
                             + json.dumps({"n": 3, "autor": "Seth", "via": "regra", "resumo": "antigo"}) + "\n")  # o antigo nao tem ts

    def tearDown(self):
        self.p1.stop(); self.p2.stop()

    def linhas(self):
        return [json.loads(x) for x in self.fila.read_text().splitlines()]

    def test_reentrega_ate_3_vezes_e_depois_escala_uma_vez(self):
        est, d = {}, lambda t, x: self.avisos.append(x)
        self.assertEqual(vg.reentregar(est, 1100.0, d), 0)                    # 100 s: cedo
        for k, quando in enumerate((1400.0, 1710.0, 2020.0), 1):               # 3 reentregas, uma a cada 5 min
            self.assertEqual(vg.reentregar(est, quando, d), 1)
            self.assertEqual(self.linhas()[-1]["via"], f"reentrega {k}")
        self.assertEqual(vg.reentregar(est, 2330.0, d), 0)                    # 4a: escala, nao reentrega
        self.assertEqual(len(self.avisos), 1); self.reg.assert_called_once()
        vg.reentregar(est, 3000.0, d); self.assertEqual(len(self.avisos), 1)  # so escala uma vez
        self.assertEqual(len([x for x in self.linhas() if x["n"] == 3]), 1)   # item sem ts nunca reentrega

    def test_recibo_verificado_para_a_reentrega_e_o_nao_verificado_nao(self):
        est = {}
        vg.acusar(est, [{"autor": "claude-sonnet-5-5", "em_resposta_a": 7, "verificado": False}])
        self.assertEqual(est, {})                                              # nome sem token nao conta como recibo
        vg.acusar(est, [{"autor": "claude-sonnet-5-5", "em_resposta_a": 7, "verificado": True}])
        self.assertEqual(est["ack_ate"], 7)
        self.assertEqual(vg.reentregar(est, 9999.0, lambda *a: None), 0)

    def test_arquivo_parar_desliga_a_reentrega(self):
        (self.d / "PARAR").write_text("")
        self.assertEqual(vg.reentregar({}, 9999.0, lambda *a: None), 0)


class Retomada(unittest.TestCase):
    def test_selftest_do_pacote_de_retomada(self):
        import subprocess, sys
        r = subprocess.run([sys.executable, str(RAIZ / "scripts/retomada.py"), "--selftest"], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "selftest ok"), r.stderr)
