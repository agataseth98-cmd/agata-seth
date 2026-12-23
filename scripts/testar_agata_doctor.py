#!/usr/bin/env python3
"""Testes de scripts/agata_doctor.py e scripts/instalar_agata.sh (unittest).

HOME e PATH descartáveis (stubs de systemctl, ollama, nvidia-smi, lspci, tailscale); APIs simuladas por
servidor http.server em porta efêmera; portas "fora do ar" são portas fechadas. Nada do Agata real é tocado,
nenhuma porta real é usada, nada é escrito fora do temporário. Uso: python3 -I -B scripts/testar_agata_doctor.py
"""
import http.server
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCTOR = os.path.join(RAIZ, "scripts", "agata_doctor.py")
INSTALADOR = os.path.join(RAIZ, "scripts", "instalar_agata.sh")
BASICOS = ("bash", "sh", "git", "dirname", "install", "mkdir", "chmod", "cat", "sed", "grep", "id", "basename",
           "env", "uname", "tr", "head")
SEGREDO = "SEGREDO-MARCADOR-7731"

SYSTEMCTL = 'echo "systemctl $*" >> "$LOG"\nexit 0\n'
OLLAMA = "exit 0\n"
TAILSCALE = "exit 0\n"
NVIDIA_OK = 'echo "RTX teste"\nexit 0\n'
NVIDIA_FALHA = "exit 1\n"
LSPCI_NVIDIA = 'echo "01:00.0 VGA compatible controller: NVIDIA Corporation AD107M"\n'
LSPCI_INTEL = 'echo "00:02.0 VGA compatible controller: Intel Corporation"\n'
STUBS_OK = {"systemctl": SYSTEMCTL, "ollama": OLLAMA, "tailscale": TAILSCALE, "nvidia-smi": NVIDIA_OK,
            "lspci": LSPCI_NVIDIA}
ROTAS_OK = {
    "/api/tags": (200, json.dumps({"models": [{"name": "lfm3-audio:2b"}, {"name": "lfm3-vl:2b"},
                                             {"name": "qwen3-30b-a3b-64k:latest"}, {"name": "qwen3.5-9b-64k"},
                                             {"name": "nomic-embed-text:latest"}]})),
    "/api/ps": (200, json.dumps({"models": [{"name": "qwen3.5-9b-64k", "size_vram": 5000}]})),
    "/v1/models": (200, json.dumps({"data": []})),
    "/api/status": (200, json.dumps({"ok": True})),
}


class _Handler(http.server.BaseHTTPRequestHandler):
    rotas = {}

    def do_GET(self):
        st, corpo = self.rotas.get(self.path, (404, "{}"))
        b = corpo.encode("utf-8")
        self.send_response(st)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def log_message(self, *a):
        pass


def servidor(rotas):
    h = type("H", (_Handler,), {"rotas": rotas})
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def porta_fechada():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return f"http://127.0.0.1:{p}"


def ler(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def snap(raiz):
    """Caminhos (com tamanho) de tudo sob raiz: serve para provar que nada foi escrito."""
    out = {}
    for d, dirs, arqs in os.walk(raiz):
        for n in dirs + arqs:
            p = os.path.join(d, n)
            out[os.path.relpath(p, raiz)] = os.path.getsize(p) if os.path.isfile(p) else "dir"
    return out


class _Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="doctor-")
        self.home = os.path.join(self.tmp, "home")
        os.makedirs(self.home)
        self.log = os.path.join(self.tmp, "log.txt")
        self.srv = None

    def tearDown(self):
        if self.srv:
            self.srv[0].shutdown()
            self.srv[0].server_close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def montar_bin(self, stubs):
        d = os.path.join(self.tmp, "bin")
        os.makedirs(d)
        for t in BASICOS:
            w = shutil.which(t)
            if w:
                os.symlink(w, os.path.join(d, t))
        os.symlink(sys.executable, os.path.join(d, "python3"))
        for nome, corpo in stubs.items():
            p = os.path.join(d, nome)
            with open(p, "w", encoding="utf-8") as f:
                f.write("#!/bin/sh\n" + corpo)
            os.chmod(p, 0o755)
        return d

    def criar_env(self, modo=0o600):
        os.makedirs(os.path.join(self.home, ".config", "agata"), exist_ok=True)
        p = os.path.join(self.home, ".config", "agata", ".env")
        with open(p, "w", encoding="utf-8") as f:
            f.write(f"CHAVE_TESTE={SEGREDO}\n")
        os.chmod(p, modo)

    def ambiente(self, stubs=STUBS_OK, rotas=ROTAS_OK, fechados=(), **urls):
        """Ambiente do doctor: API simulada em todas as URLs, exceto as listadas em fechados."""
        if rotas is not None:
            self.srv = servidor(rotas)
            base = self.srv[1]
        else:
            base = porta_fechada()
        env = {"PATH": self.montar_bin(stubs), "HOME": self.home, "LC_ALL": "C.UTF-8", "LOG": self.log,
               "PYTHONDONTWRITEBYTECODE": "1",
               "OLLAMA_URL": base, "SETH_GATEWAY": base, "AGATA_PAINEL_URL": base, "AGATA_PIPER_URL": base}
        for v in fechados:
            env[v] = porta_fechada()
        env.update(urls)
        return env

    def doctor(self, env, args=()):
        p = subprocess.run([sys.executable, "-B", DOCTOR, *args], env=env, capture_output=True, text=True, timeout=60)
        return p.returncode, p.stdout + p.stderr


class DoctorTests(_Base):
    def test_tudo_ok_fica_pronto_e_nao_le_o_env(self):
        self.criar_env()
        rc, out = self.doctor(self.ambiente())
        self.assertEqual(rc, 0, out)
        self.assertEqual(out.strip().splitlines()[-1], "PRONTO", out)
        self.assertIn("[OK] ~/.config/agata/.env: existe, modo 0600", out)
        self.assertNotIn(SEGREDO, out)
        self.assertNotIn("Traceback", out)

    def test_json_pronto_e_env_nunca_aparece(self):
        self.criar_env()
        rc, out = self.doctor(self.ambiente(), ["--json"])
        self.assertEqual(rc, 0, out)
        dados = json.loads(out)
        self.assertTrue(dados["pronto"])
        self.assertNotIn(SEGREDO, out)

    def test_gateway_fora_e_falha_com_proximo_passo(self):
        self.criar_env()
        rc, out = self.doctor(self.ambiente(fechados=("SETH_GATEWAY",)))
        self.assertEqual(rc, 1, out)
        self.assertIn("[FALHA] gateway 20126", out)
        self.assertIn("próximo passo", out)
        self.assertTrue(out.strip().splitlines()[-1].startswith("NÃO PRONTO"), out)

    def test_piper_fora_e_so_aviso(self):
        self.criar_env()
        rc, out = self.doctor(self.ambiente(fechados=("AGATA_PIPER_URL",)))
        self.assertEqual(rc, 0, out)
        self.assertIn("[AVISO] piper 8890", out)
        self.assertEqual(out.strip().splitlines()[-1], "PRONTO (com 1 aviso(s))", out)

    def test_driver_nvidia_quebrado_e_falha(self):
        self.criar_env()
        stubs = dict(STUBS_OK, **{"nvidia-smi": NVIDIA_FALHA})
        rc, out = self.doctor(self.ambiente(stubs=stubs))
        self.assertEqual(rc, 1, out)
        self.assertIn("[FALHA] GPU: driver NVIDIA não carregado: dkms install", out)

    def test_sem_placa_nvidia_e_aviso_cpu(self):
        self.criar_env()
        stubs = {k: v for k, v in STUBS_OK.items() if k != "nvidia-smi"}
        stubs["lspci"] = LSPCI_INTEL
        rc, out = self.doctor(self.ambiente(stubs=stubs))
        self.assertEqual(rc, 0, out)
        self.assertIn("[AVISO] GPU: sem placa NVIDIA: roda na CPU, mais lento", out)

    def test_modelo_sem_vram_e_aviso(self):
        self.criar_env()
        rotas = dict(ROTAS_OK, **{"/api/ps": (200, json.dumps({"models": [{"name": "x", "size_vram": 0}]}))})
        rc, out = self.doctor(self.ambiente(rotas=rotas))
        self.assertEqual(rc, 0, out)
        self.assertIn("[AVISO] modelo na VRAM: modelo carregado sem VRAM", out)

    def test_modelo_do_manifesto_faltando_e_aviso(self):
        self.criar_env()
        rotas = dict(ROTAS_OK, **{"/api/tags": (200, json.dumps({"models": [{"name": "nomic-embed-text"}]}))})
        rc, out = self.doctor(self.ambiente(rotas=rotas))
        self.assertIn("[AVISO] modelos do manifesto: faltam: lfm3-audio:2b", out, out)
        self.assertIn("ollama pull lfm3-audio:2b", out)

    def test_env_com_modo_errado_e_aviso_sem_ler(self):
        self.criar_env(modo=0o644)
        rc, out = self.doctor(self.ambiente())
        self.assertEqual(rc, 0, out)
        self.assertIn("[AVISO] ~/.config/agata/.env: existe, modo 644", out)
        self.assertNotIn(SEGREDO, out)

    def test_env_ausente_e_falha(self):
        rc, out = self.doctor(self.ambiente())
        self.assertEqual(rc, 1, out)
        self.assertIn("[FALHA] ~/.config/agata/.env: arquivo não existe", out)

    def test_entrada_invalida_api_sem_json_nao_derruba(self):
        # resposta que não é JSON e JSON com tipo errado: nada de traceback, vira FALHA/AVISO
        self.criar_env()
        rotas = dict(ROTAS_OK, **{"/api/tags": (200, "não é json"), "/api/ps": (200, json.dumps({"models": "x"}))})
        rc, out = self.doctor(self.ambiente(rotas=rotas))
        self.assertEqual(rc, 1, out)
        self.assertIn("[FALHA] ollama API", out)
        self.assertNotIn("Traceback", out)

    def test_argumento_desconhecido_sai_com_2(self):
        rc, out = self.doctor(self.ambiente(), ["--xyz"])
        self.assertEqual(rc, 2, out)

    def test_ollama_sem_binario_e_falha(self):
        self.criar_env()
        stubs = {k: v for k, v in STUBS_OK.items() if k != "ollama"}
        rc, out = self.doctor(self.ambiente(stubs=stubs))
        self.assertEqual(rc, 1, out)
        self.assertIn("[FALHA] ollama binário: binário ollama não encontrado", out)

    def test_prereq_so_checa_pre_requisitos(self):
        rc, out = self.doctor(self.ambiente(rotas=None, fechados=()), ["--prereq"])
        self.assertEqual(rc, 0, out)
        self.assertNotIn("gateway", out)
        self.assertEqual(out.strip().splitlines()[-1], "PRÉ-REQUISITOS OK", out)

    def test_doctor_nao_escreve_nada_no_home(self):
        self.criar_env()
        antes = snap(self.home)
        self.doctor(self.ambiente())
        self.assertEqual(snap(self.home), antes)


class InstaladorTests(_Base):
    def setUp(self):
        super().setUp()
        self.repo = os.path.join(self.tmp, "repo")
        for sub in ("scripts", "config"):
            os.makedirs(os.path.join(self.repo, sub))
        for nome in ("agata_doctor.py", "instalar_agata.sh", "replicar_sistema.py", "memoria_vazia.py"):
            shutil.copy(os.path.join(RAIZ, "scripts", nome), os.path.join(self.repo, "scripts", nome))
        shutil.copy(os.path.join(RAIZ, "config", "replicacao-manifesto.json"),
                    os.path.join(self.repo, "config", "replicacao-manifesto.json"))
        shutil.copy(os.path.join(RAIZ, "CHAVES.env.exemplo"), os.path.join(self.repo, "CHAVES.env.exemplo"))
        for f in ("REGRAS.md", "PROTOCOLOS.md", "FALHAS.md", "PROJETO.md"):
            with open(os.path.join(self.repo, f), "w", encoding="utf-8") as fh:
                fh.write("canon de teste\n")

    def instalar(self, args, env):
        p = subprocess.run(["bash", os.path.join(self.repo, "scripts", "instalar_agata.sh"), *args], env=env,
                           cwd=self.tmp, capture_output=True, text=True, timeout=120)
        return p.returncode, p.stdout + p.stderr

    def test_dry_run_nao_escreve_nada(self):
        env = self.ambiente(stubs=STUBS_OK, rotas=None)  # APIs fora do ar: o doctor do fim acusa FALHA
        antes_repo, antes_home = snap(self.repo), snap(self.home)
        rc, out = self.instalar([], env)
        self.assertEqual(rc, 1, out)
        self.assertIn("dry-run: nada foi escrito", out)
        self.assertIn("(dry-run) install -m 600", out)
        self.assertIn("ollama pull lfm3-audio:2b", out)
        self.assertEqual(snap(self.repo), antes_repo)
        self.assertEqual(snap(self.home), antes_home)
        log = ler(self.log) if os.path.exists(self.log) else ""
        self.assertNotIn("enable", log)
        self.assertNotIn("daemon-reload", log)

    def test_argumento_invalido_sai_com_2(self):
        rc, out = self.instalar(["--xyz"], self.ambiente(stubs=STUBS_OK, rotas=None))
        self.assertEqual(rc, 2, out)

    def test_executar_cria_env_0600_e_e_idempotente(self):
        env = self.ambiente(stubs=STUBS_OK, rotas=None)
        rc, out = self.instalar(["--executar"], env)
        self.assertEqual(rc, 1, out)  # APIs fora do ar: o doctor final acusa FALHA
        cfg = os.path.join(self.home, ".config", "agata")
        ambiente_env = os.path.join(cfg, ".env")
        self.assertEqual(os.stat(cfg).st_mode & 0o777, 0o700)
        self.assertEqual(os.stat(ambiente_env).st_mode & 0o777, 0o600)
        self.assertEqual(ler(ambiente_env), ler(os.path.join(RAIZ, "CHAVES.env.exemplo")))
        log = ler(self.log)
        self.assertIn("systemctl --user enable agata-monitor.service", log)
        self.assertIn("systemctl --user daemon-reload", log)
        # o humano preenche o .env; a segunda rodada não pode sobrescrever
        with open(ambiente_env, "a", encoding="utf-8") as f:
            f.write(f"{SEGREDO}\n")
        rc2, out2 = self.instalar(["--executar"], env)
        self.assertEqual(rc2, 1, out2)
        self.assertIn(SEGREDO, ler(ambiente_env))
        self.assertNotIn(SEGREDO, out2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
