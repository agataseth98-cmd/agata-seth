"""Testes do Ollama único (16/12/2026, decisão do Humano): a fonte é o ollama.service do SISTEMA (instalador
oficial, User=ollama, 127.0.0.1:11434, sempre ligado). O desenho sob demanda de 18/11/2026 (ollama-agata.socket,
-proxy.service, ollama-agata.service em :11447) foi arquivado em extras/arquivo-ollama-sob-demanda-20261216/,
porque disputava a porta 11434. Aqui: o manifesto declara só o do sistema, as unidades antigas saíram de config/,
o seth-parar descarrega sem parar o serviço, o P-9 não depende da unidade antiga, e a documentação aponta para
o arquivo. Só lê arquivos.
Rodar: python3 -m pytest -q redesign/router/test_unit_ollama.py
"""
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
CONFIG = RAIZ / "config"
SYSTEMD = RAIZ / "redesign" / "systemd"
ARQUIVO = RAIZ / "extras" / "arquivo-ollama-sob-demanda-20261216"
ANTIGAS = ("ollama-agata.socket", "ollama-agata-proxy.service", "ollama-agata.service")


def _linhas_do_manifesto() -> list[list[str]]:
    saida = []
    for linha in (CONFIG / "servicos-agata.txt").read_text(encoding="utf-8").splitlines():
        if linha.strip() and not linha.lstrip().startswith("#"):
            saida.append([c.strip() for c in linha.split("|")])
    return saida


def test_manifesto_declara_so_o_ollama_do_sistema():
    ollama = [c for c in _linhas_do_manifesto() if c[0].startswith("ollama")]
    assert len(ollama) == 1, ollama
    unidade, escopo, porta, p9, origem = ollama[0]
    assert (unidade, escopo, porta, p9) == ("ollama.service", "sistema", "11434", "sim")
    assert origem.startswith("instalado pelo instalador oficial do Ollama")


def test_portas_tem_o_ollama_em_loopback_e_nao_tem_a_interna_antiga():
    portas = (CONFIG / "portas-agata.txt").read_text(encoding="utf-8").splitlines()
    assert "11434|ollama|127.0.0.1" in portas
    assert not any(l.startswith("11447|") or "ollama-agata" in l for l in portas)


def test_unidades_antigas_sairam_de_config_e_estao_arquivadas():
    for nome in ANTIGAS:
        assert not (CONFIG / nome).exists(), nome
        assert not (CONFIG / "systemd-usuario" / nome).exists(), nome
        assert (ARQUIVO / nome).is_file(), nome
    assert (ARQUIVO / "systemd-usuario-ollama-agata.service").is_file()
    assert (ARQUIVO / "systemd-usuario-ollama-agata-proxy.service").is_file()
    assert not (SYSTEMD / "ollama-agata.service").exists()  # nunca viveu em redesign/systemd


def test_leiame_do_arquivo_diz_o_que_era_por_que_saiu_e_como_voltar():
    texto = (ARQUIVO / "LEIAME.md").read_text(encoding="utf-8")
    for trecho in ("porta 11434", "ollama.service", "16/12/2026", "git mv", "config/"):
        assert trecho in texto, trecho


def test_seth_parar_descarrega_mas_nao_para_o_ollama_do_sistema():
    parar = (SYSTEMD / "seth-parar").read_text(encoding="utf-8")
    assert "ollama-agata" not in parar
    assert "systemctl is-active --quiet ollama;" in parar
    assert "stop ollama.service" not in parar and "stop ollama " not in parar
    # `ollama ps` só roda se o serviço do sistema está ativo: o teste de atividade vem antes
    i_teste, i_ps = parar.index("systemctl is-active --quiet ollama;"), parar.index("ollama ps 2>")
    assert i_teste < i_ps
    assert "ollama stop" in parar


def test_p9_nao_depende_da_unidade_antiga_e_mantem_a_url_de_teste():
    p9 = (RAIZ / "scripts" / "perimetro" / "p09_servicos_declarados.sh").read_text(encoding="utf-8")
    assert "ollama-agata" not in p9
    assert 'P9_OLLAMA_PS_URL:-http://127.0.0.1:11434/api/ps' in p9


def test_documentacao_aponta_para_o_arquivo_e_nao_manda_instalar_o_antigo():
    readme = (SYSTEMD / "README.md").read_text(encoding="utf-8")
    assert "extras/arquivo-ollama-sob-demanda-20261216/" in readme
    assert "ln -sf ~/agata/config/ollama-agata" not in readme
    assert "enable --now ollama-agata.socket" not in readme
    assert "fonte única" in readme


def test_p9_ollama_fora_do_ar_fica_em_silencio_e_sai_zero():
    # entrada inválida: endpoint sem servidor (porta fechada). O P-9 não pode avisar nem falhar por isso.
    import socket
    import subprocess
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        porta = s.getsockname()[1]  # porta livre: ninguém escuta nela depois de fechar
    script = RAIZ / "scripts" / "perimetro" / "p09_servicos_declarados.sh"
    r = subprocess.run(["bash", "-c", f'source "{script}"; _p9_ollama_na_gpu; echo fim=$?'],
                       capture_output=True, text=True, timeout=30,
                       env={"PATH": "/usr/bin:/bin", "P9_OLLAMA_PS_URL": f"http://127.0.0.1:{porta}/api/ps"})
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "fim=0", r.stdout


def test_manifesto_rejeita_linha_com_campo_faltando():
    # caso negativo: linha com quatro campos (falta a origem) não pode entrar como declaração
    linhas = [l for l in (CONFIG / "servicos-agata.txt").read_text(encoding="utf-8").splitlines()
              if l.strip() and not l.lstrip().startswith("#")]
    assert linhas and all(len(l.split("|")) == 5 for l in linhas), [l for l in linhas if len(l.split("|")) != 5]
