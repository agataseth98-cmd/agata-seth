#!/usr/bin/env python3
"""agata_doctor.py — confere se esta Máquina consegue rodar o Agata. Só leitura: não escreve nada.

Uso: python3 scripts/agata_doctor.py [--json] [--prereq]
  --json    saída em JSON (pronto + itens)
  --prereq  só Python, git e systemd de usuário (usado pelo instalar_agata.sh antes de escrever)
Código de saída: 0 se zero FALHA; 1 se houver FALHA. Nunca lê o conteúdo de ~/.config/agata/.env.
URLs podem ser trocadas por variáveis (testes): OLLAMA_URL, SETH_GATEWAY, AGATA_PAINEL_URL, AGATA_PIPER_URL.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import stat
import subprocess
import sys
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
MANIFESTO = RAIZ / "config" / "replicacao-manifesto.json"
CANON = ("REGRAS.md", "PROTOCOLOS.md", "FALHAS.md", "PROJETO.md")
OK, AVISO, FALHA = "OK", "AVISO", "FALHA"
TIMEOUT = 2  # segundos, por chamada


def _url(var: str, padrao: str) -> str:
    return os.environ.get(var, padrao).rstrip("/")


def _get(url: str) -> str:
    """Corpo da resposta HTTP 200; qualquer outro caso levanta exceção (tratada pelo chamador)."""
    with urllib.request.urlopen(url, timeout=TIMEOUT) as r:
        if r.status != 200:
            raise OSError(f"HTTP {r.status}")
        return r.read(1 << 20).decode("utf-8", "replace")


def _json(url: str):
    return json.loads(_get(url))


def _rodar(*cmd: str):
    """(código, saída) ou (None, '') se o comando não existe ou não responde a tempo."""
    try:
        p = subprocess.run(list(cmd), capture_output=True, text=True, timeout=TIMEOUT)
        return p.returncode, p.stdout
    except (OSError, subprocess.TimeoutExpired):
        return None, ""


# Cada checagem devolve uma lista de itens: (nome, status, detalhe, próximo passo).

def checar_python():
    v = sys.version_info
    if v >= (3, 11):
        return [("Python", OK, f"Python {v.major}.{v.minor}", "")]
    return [("Python", FALHA, f"Python {v.major}.{v.minor} é antigo (precisa de 3.11 ou mais novo)",
             "instale Python 3.11+ e rode o doctor com ele: python3.11 scripts/agata_doctor.py")]


def checar_git():
    if shutil.which("git"):
        return [("git", OK, "instalado", "")]
    return [("git", FALHA, "git não encontrado",
             "instale pelo gerenciador de pacotes: sudo pacman -S git (Arch) ou sudo apt install git (Debian/Ubuntu); rode você")]


def checar_systemd():
    if not shutil.which("systemctl"):
        return [("systemctl --user", FALHA, "systemctl não encontrado", "o Agata precisa de systemd nesta Máquina")]
    rc, _ = _rodar("systemctl", "--user", "show-environment")
    if rc == 0:
        return [("systemctl --user", OK, "systemd de usuário ativo", "")]
    return [("systemctl --user", FALHA, "systemd de usuário indisponível",
             "entre numa sessão de usuário (login gráfico ou SSH) e rode de novo; se persistir: loginctl enable-linger $USER (pode pedir sudo; rode você)")]


def checar_ollama(base: str):
    """Devolve (itens, nomes dos modelos baixados ou None se a API não respondeu)."""
    itens = []
    if not shutil.which("ollama"):
        itens.append(("ollama binário", FALHA, "binário ollama não encontrado",
                      "instale: curl -fsSL https://ollama.com/install.sh | sh (pede sudo; rode você)"))
    try:
        dados = _json(base + "/api/tags")
        nomes = [m["name"] for m in dados.get("models", []) if isinstance(m, dict) and isinstance(m.get("name"), str)]
    except Exception:
        itens.append(("ollama API", FALHA, f"não responde em {base}/api/tags",
                      "inicie o Ollama: ollama serve (ou sudo systemctl start ollama; rode você)"))
        return itens, None
    itens.append(("ollama API", OK, f"{len(nomes)} modelo(s) baixado(s)", ""))
    return itens, nomes


def _com_tag(nome: str) -> str:
    return nome if ":" in nome else nome + ":latest"


def checar_modelos(nomes):
    try:
        esperados = json.loads(MANIFESTO.read_text(encoding="utf-8")).get("modelos_ollama", [])
        esperados = [m for m in esperados if isinstance(m, str)]
    except Exception:
        return [("modelos do manifesto", AVISO, "config/replicacao-manifesto.json não lido", "veja se o arquivo existe e é JSON válido")]
    if nomes is None:
        return [("modelos do manifesto", AVISO, "não dá para conferir: Ollama fora do ar", "suba o Ollama (item acima) e rode de novo")]
    have = {_com_tag(n) for n in nomes}
    falta = [m for m in esperados if _com_tag(m) not in have]
    if not falta:
        return [("modelos do manifesto", OK, f"todos os {len(esperados)} baixados", "")]
    return [("modelos do manifesto", AVISO, "faltam: " + ", ".join(falta),
             "; ".join(f"ollama pull {m}" for m in falta) + " (rode você; pode demorar)")]


def checar_gpu():
    nome = None
    if shutil.which("nvidia-smi"):
        rc, out = _rodar("nvidia-smi", "--query-gpu=name", "--format=csv,noheader")
        if rc == 0 and out.strip():
            nome = out.strip().splitlines()[0]
    if nome:
        return [("GPU", OK, nome, "")]
    rc, lp = _rodar("lspci")
    if rc == 0 and "nvidia" in lp.lower():
        return [("GPU", FALHA, "driver NVIDIA não carregado: dkms install",
                 "sudo dkms autoinstall e reinicie a Máquina (rode você)")]
    return [("GPU", AVISO, "sem placa NVIDIA: roda na CPU, mais lento", "nenhum (opcional)")]


def checar_carregado(base: str):
    try:
        modelos = [m for m in _json(base + "/api/ps").get("models", []) if isinstance(m, dict)]
    except Exception:
        return [("modelo na VRAM", AVISO, "não consegui ler /api/ps", "confira o Ollama (item acima)")]
    if not modelos:
        return [("modelo na VRAM", AVISO, "nenhum modelo carregado agora", "nenhum: carrega sozinho no primeiro uso")]
    if any(isinstance(m.get("size_vram"), (int, float)) and m["size_vram"] > 0 for m in modelos):
        return [("modelo na VRAM", OK, "modelo carregado na GPU", "")]
    return [("modelo na VRAM", AVISO, "modelo carregado sem VRAM: roda na CPU",
             "confira o driver NVIDIA (item GPU) ou aceite a CPU")]


def checar_http(nome: str, url: str, grave: bool, passo: str):
    try:
        json.loads(_get(url))
        return [(nome, OK, f"responde em {url}", "")]
    except Exception:
        return [(nome, FALHA if grave else AVISO, f"não responde em {url}", passo)]


def checar_tailscale():
    if shutil.which("tailscale"):
        return [("tailscale", OK, "instalado", "")]
    return [("tailscale", AVISO, "ausente (opcional; sem ele não há acesso de outra Máquina)",
             "só se quiser acesso remoto: instale em https://tailscale.com/download (rode você)")]


def checar_env():
    # Só existência e modo. Nunca abre o arquivo.
    try:
        st = os.stat(Path.home() / ".config" / "agata" / ".env")
    except FileNotFoundError:
        return [("~/.config/agata/.env", FALHA, "arquivo não existe",
                 "rode scripts/instalar_agata.sh --executar (copia o modelo) e preencha as chaves à mão")]
    except OSError:
        return [("~/.config/agata/.env", FALHA, "não consegui ver o arquivo", "confira a permissão de ~/.config/agata")]
    modo = stat.S_IMODE(st.st_mode)
    if modo == 0o600:
        return [("~/.config/agata/.env", OK, "existe, modo 0600", "")]
    return [("~/.config/agata/.env", AVISO, f"existe, modo {oct(modo)[2:]} (deveria ser 0600)",
             "chmod 600 ~/.config/agata/.env")]


def checar_canon():
    falta = [f for f in CANON if not (RAIZ / f).is_file()]
    if not falta:
        return [("canon-fonte", OK, "REGRAS, PROTOCOLOS, FALHAS e PROJETO presentes", "")]
    return [("canon-fonte", FALHA, "faltam: " + ", ".join(falta), "rode de dentro do clone do Agata (git pull)")]


def coletar(so_prereq: bool):
    itens = []

    def executar(fn):
        try:
            itens.extend(fn())
        except Exception:  # nunca deixa o doctor cair
            itens.append((fn.__name__, FALHA, "erro interno ao checar este item", "rode de novo; se persistir, registre o relato"))

    executar(checar_python)
    executar(checar_git)
    executar(checar_systemd)
    if so_prereq:
        return itens
    base = _url("OLLAMA_URL", "http://127.0.0.1:11434")
    nomes = [None]

    def ollama():
        it, n = checar_ollama(base)
        nomes[0] = n
        return it

    executar(ollama)
    executar(lambda: checar_modelos(nomes[0]))
    executar(checar_gpu)
    executar(lambda: checar_carregado(base))
    executar(lambda: checar_http("gateway 20126", _url("SETH_GATEWAY", "http://127.0.0.1:20126") + "/v1/models", True,
                                 "suba o gateway (atalho seth) e rode de novo"))
    executar(lambda: checar_http("painel 20146", _url("AGATA_PAINEL_URL", "http://127.0.0.1:20146") + "/api/status", True,
                                 "suba o painel (atalho seth) e rode de novo"))
    executar(lambda: checar_http("piper 8890", _url("AGATA_PIPER_URL", "http://127.0.0.1:8890") + "/v1/models", False,
                                 "voz é opcional: suba o piper na porta 8890 se quiser falar"))
    executar(checar_tailscale)
    executar(checar_env)
    executar(checar_canon)
    return itens


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Confere se esta Máquina roda o Agata (só leitura).")
    ap.add_argument("--json", action="store_true", help="saída em JSON")
    ap.add_argument("--prereq", action="store_true", help="só Python, git e systemd")
    a = ap.parse_args(argv)
    itens = coletar(a.prereq)
    falhas = sum(1 for it in itens if it[1] == FALHA)
    avisos = sum(1 for it in itens if it[1] == AVISO)
    if a.json:
        print(json.dumps({"pronto": falhas == 0, "falhas": falhas, "avisos": avisos,
                          "itens": [{"item": n, "status": s, "detalhe": d, "proximo": p} for n, s, d, p in itens]},
                         ensure_ascii=False, indent=1))
    else:
        for nome, status, detalhe, passo in itens:
            linha = f"[{status}] {nome}: {detalhe}"
            if status != OK and passo:
                linha += f" -> próximo passo: {passo}"
            print(linha)
        if a.prereq:
            print("PRÉ-REQUISITOS OK" if falhas == 0 else f"PRÉ-REQUISITOS FALTANDO: {falhas} falha(s)")
        elif falhas == 0:
            print("PRONTO" + (f" (com {avisos} aviso(s))" if avisos else ""))
        else:
            print(f"NÃO PRONTO: {falhas} falha(s); corrija pelos próximos passos acima")
    return 1 if falhas else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        print("[FALHA] doctor: erro interno inesperado -> próximo passo: rode de novo; se persistir, registre o relato")
        sys.exit(1)
