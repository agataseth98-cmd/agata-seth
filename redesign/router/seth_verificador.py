#!/usr/bin/env python3
"""seth_verificador -- canal de VERIFICAÇÃO da Seth (:20141). Read-only.

POR QUE EXISTE (MEMÓRIAS (423)):
Em 10/09/2026 a Seth pediu, com bons argumentos, "um interpretador de código
genérico e sandboxed" com shell arbitrário, git e escrita livre no sistema de
arquivos, para poder auditar o repositório, rodar `perimetro.sh` e verificar o
estado sem depender do Humano. O pedido é legítimo: sem isso ela afirma sobre o
sistema lendo só o que lhe injetam, e a Regra 2 manda medir, não lembrar.

O que ela NÃO pode ganhar é escrita. Hoje o único caminho de escrita da Seth é
o seth_escriba (append-only, verificação pós-escrita), e é isso que faz o P-8,
o P-11 e o sanitizador valerem para ela. Shell aberto dissolve os três de uma
vez: com `sh -c` qualquer um deles se contorna em uma linha.

Este serviço é a resposta: **ela ganha o poder de verificar, não o de mudar.**
Uma lista FECHADA de comandos de verificação, sem shell, sem string do modelo
chegando a um interpretador. Ela consegue quase tudo que pediu; o sistema não
perde nenhuma trava.

DESENHO -- cada trava tem motivo, não é cerimônia:

1. LISTA FECHADA, não comando livre. O corpo traz um NOME de comando; o argv
   real está aqui no código. Nome fora da lista -> 400. Não existe caminho em
   que texto do modelo vire comando.
2. SEM SHELL. `subprocess.run(argv, shell=False)`. Sem `sh -c`, sem `os.system`,
   sem f-string montando linha de comando. Injeção não tem por onde entrar.
3. ARGUMENTO ÚNICO E TIPADO. Só `n` (quantas linhas de log), inteiro, faixa
   fechada. Validado antes de virar argv, e convertido por `int()`, nunca
   interpolado como texto.
4. SAÍDA REDIGIDA pela MESMA régua do P-1 e do sanitizador de egresso
   (`scripts/varredura_segredo.sh`). Motivo concreto: `git diff` da árvore de
   trabalho pode conter um segredo que o Humano colou e ainda não commitou --
   o P-1 só guarda o commit. Sem esta camada, o canal de leitura viraria uma
   porta de vazamento que os outros controles não vigiam.
5. TETO COM TOTAL DECLARADO. Corta a saída, mas diz quantas linhas existiam.
   A própria Seth apontou, no mesmo pedido, que truncamento sem total a força a
   declarar `lacuna: leitura parcial`. Aqui ela recebe o número.
6. TIMEOUT em tudo. Comando pendurado devolve erro, não trava a conversa.
7. BIND em 127.0.0.1. Igual ao resto do sistema.

O QUE ESTE SERVIÇO NÃO FAZ, e não deve passar a fazer sem proposta própria:
escrever, commitar, empurrar, apagar, instalar, reiniciar serviço, ler arquivo
arbitrário, ou aceitar qualquer comando que não esteja na lista abaixo.

Fonte versionada: ~/agata/redesign/router/seth_verificador.py
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

BIND = os.environ.get("SETH_VERIFICADOR_BIND", "127.0.0.1:20141")
REPO = Path(os.environ.get("SETH_REPO") or Path(__file__).resolve().parents[2])   # raiz do checkout (CI e casa)
sys.path.insert(0, str(REPO / "scripts"))
from http_seguro import ServidorConcorrenciaLimitada  # noqa: E402
TETO_CHARS = int(os.environ.get("SETH_VERIFICADOR_TETO", "24000"))
CORPO_MAX = 4096  # pedido é minúsculo; corpo grande é erro ou abuso

# --- a lista fechada ------------------------------------------------------
# nome -> (argv, timeout_s, descrição para a Seth)
# argv NUNCA é montado a partir do corpo do pedido. O único ponto variável é
# `n`, tratado à parte em _argv().
COMANDOS: dict[str, tuple[list[str], int, str]] = {
    "perimetro": (
        ["bash", "scripts/perimetro.sh"], 300,
        "Roda todos os controles do perímetro e devolve o veredito de cada um "
        "(inclui P-10, vault Obsidian × HEAD, e P-22, derivados × HEAD). "
        "É a verificação mais completa que existe no sistema.",
    ),
    "estado": (
        ["bash", "scripts/estado_para_eco.sh"], 60,
        "Fatos da Máquina agora: HEAD, topo de MEMÓRIAS, sync, hora, HASH-ESTADO.",
    ),
    "git_status": (
        ["git", "status", "--porcelain=v1", "-b"], 30,
        "O que está modificado/staged e a relação com o remoto.",
    ),
    "git_log": (
        ["git", "log", "--oneline", "-n"], 30,
        "Últimos commits (use `n` para quantos; 1 a 50).",
    ),
    "git_diff_stat": (
        ["git", "diff", "--stat", "HEAD"], 30,
        "Resumo do que difere de HEAD, por arquivo. Não mostra conteúdo.",
    ),
    "git_sync": (
        ["git", "ls-remote", "origin", "main"], 60,
        "SHA do remoto, para comparar com HEAD local. É o método 1 de "
        "REGRAS, 'Verificação de canônico'.",
    ),
    "selos": (
        ["bash", "scripts/selar.sh", "--check"], 120,
        "Confere o hash de cada chunk frio selado (P-14).",
    ),
    "suite_controles": (
        ["bash", "scripts/testar_perimetro.sh"], 600,
        "Roda a suíte de regressão dos controles (vermelho/verde, clone "
        "descartável). Demora ~30s.",
    ),
    "servicos": (
        ["systemctl", "--user", "--failed", "--no-pager", "--plain"], 30,
        "Unidades de usuário em FALHA (`systemctl --user --failed`). "
        "'0 loaded units listed' = nenhuma falhando = saudável.",
    ),
    "unidade": (
        ["systemctl", "--user", "show", "--no-pager", "-p", "Id,LoadState,ActiveState,SubState,UnitFileState"], 15,
        "Estado de UMA unidade de usuário (ex.: laya-roteador.service): ativa ou não, em que subestado. "
        "Use o parâmetro `consulta` com o nome da unidade. `servicos` só lista as que estão em FALHA.",
    ),
    "laya_treino": (
        ["python3", "scripts/laya_treino.py", "--estado"], 30,
        "Estado MEDIDO do treino do Laya: exemplos reais, novos desde o último treino, o mínimo, quantos faltam, "
        "o último candidato e o último recibo da janela de manutenção. Use para 'o treino rodou/pulou?' e "
        "'quantos faltam?' -- entrada de MEMÓRIAS é história, não estado de hoje (AC-34).",
    ),
    "p8_verificar": (
        ["bash", "scripts/p8_verificar.sh"], 60,
        "Confere se uma proposta P-8 PENDENTE (propostas/<nome>.diff + "
        "APROVADO-<nome>) pode ser aplicada: par presente, hash do .diff bate "
        "com o assinado, assinatura ssh válida contra a raiz de confiança de "
        "HEAD, `git apply --check` limpo. Use o parâmetro `nome` (o nome da "
        "proposta, sem '.diff'). Read-only -- nunca aplica nada.",
    ),
    "busca_semantica": (
        ["python3", "scripts/busca_semantica.py", "-n"], 90,
        "Busca POR SENTIDO em todas as entradas de MEMÓRIAS, nos seus parágrafos e "
        "nos parágrafos dos documentos de extras/ (resultado 'extras/…md ^bK') "
        "(embedding local na iGPU; consulta não atualiza o índice; manutenção no post-commit). Use o "
        "parâmetro `consulta` (frase, até 200 caracteres) e `n` (1 a 20, padrão 8). "
        "Devolve '(N)' e '(N) ^bK' (parágrafo K da entrada N) com a nota; abra com "
        "vault_consultar entradas/0NNN.md e confirme o texto exato com query_canon "
        "antes de citar. Complementar ao grep, não substituto (MEMÓRIAS (327)/(670)).",
    ),
    "busca_texto": (
        ["python3", "scripts/busca_texto.py"], 30,
        "Busca por TEXTO no vault derivado memoria/obsidian/ e no arquivo histórico "
        "extras/ inteiro, lendo o DISCO (sempre em dia). "
        "Sem acento e sem maiúscula, por PALAVRAS. Devolve PRIMEIRO as 5 entradas mais "
        "relevantes por pontuação BM25 (caminho:1:título), depois as linhas que casam "
        "todas as palavras da consulta (ou, se nenhuma tiver, as que têm mais -- e diz). "
        "O nome do arquivo também conta. Use o parâmetro `consulta` (até 200 "
        "caracteres). Devolve caminho:linha:trecho, até 3 por nota.",
    ),
    "cache_conselho": (
        ["python3", "redesign/router/cache_conselho.py", "ler", "--n"], 20,
        "Últimas entradas do cache do Conselho: memória comum de todos os modelos, append-only, NÃO "
        "canônica (MEMÓRIAS (849)). Use `n` para quantas (1 a 50; padrão 20). Confira no canon antes de "
        "citar como fato.",
    ),
    "opiniao_jev": (
        ["python3", "redesign/router/decisor.py", "--opinar"], 45,
        "Segunda opinião do decisor local (modelo Jev, na CPU, sem custo de token): "
        "recomendação (fazer / não fazer / depende), reversibilidade e risco, em "
        "probabilidade. Use em pedido de opinião, decisão ou risco, com o parâmetro "
        "`consulta` (a ação ou a pergunta, até 200 caracteres). Leva ~10-30 s. É "
        "opinião de um modelo, não fato: cite como opinião dele (MEMÓRIAS (705)).",
    ),
    "saude_vault": (
        ["bash", "-c",
         'printf "obsidian-ro-proxy (:27125): "; '
         'curl -sf -m 5 http://127.0.0.1:27125/health && echo " OK" || echo " FALHA"; '
         'printf "openvino-embeddings (:20134): "; '
         'curl -sf -m 5 -X POST http://127.0.0.1:20134/embed '
         '-H "Content-Type: application/json" '
         '-d \'{"input":"teste","model":"x"}\' >/dev/null && echo "OK" || echo "FALHA"; '
         'systemctl --user is-active obsidian-ro-proxy.service openvino-embeddings.service 2>&1'
         ], 15,
        "Saúde do vault (obsidian-ro-proxy :27125) e do servidor de embeddings "
        "(openvino-embeddings :20134). Diz se cada um responde e se a unit está ativa. "
        "Use quando vault_consultar ou busca_semantica falham.",
    ),
}

# `consulta` da busca por sentido (670): o texto da Seth vira DADO de um comando
# fixo -- um único elemento de argv depois de `--`, nunca shell, nunca opção.
_CONSULTA_MAX = 200

# `nome` de proposta: mesma forma usada em toda a árvore de `propostas/` --
# minúsculas, dígitos, ponto, hífen, underscore. `p8_verificar.sh` já recusa
# `/`, `.diff` no fim e ponto sozinho no fim; esta régua é a segunda camada
# (defesa em profundidade, mesmo espírito do resto deste arquivo) ANTES do
# nome virar argv -- barra aqui, nunca deixa a validação inteira pro script
# de baixo.
_RX_NOME_PROPOSTA = re.compile(r"^[a-z0-9][a-z0-9._-]{0,80}$")
# nome de unidade de USUÁRIO: minúsculas, dígitos, `_.@-`, e um sufixo de tipo; nada de caminho, espaço ou metacaractere
_RX_UNIDADE = re.compile(r"^[a-z0-9][a-z0-9_.@-]{0,80}\.(?:service|timer|socket|target)$")


def _argv(nome: str, n: int | None, prop_nome: str | None = None,
          consulta: str | None = None) -> list[str]:
    """argv final. `n` e `prop_nome` são os ÚNICOS pontos variáveis, cada um
    tipado e validado antes de virar elemento de argv -- nunca interpolado
    como texto."""
    base = list(COMANDOS[nome][0])
    if consulta is not None and nome not in ("busca_semantica", "busca_texto", "opiniao_jev", "unidade"):
        raise ValueError(f"'{nome}' não aceita o parâmetro consulta"
                         + (" -- para saber se UMA unidade está ativa use o comando 'unidade' com consulta=<nome da unidade>" if nome == "servicos" else ""))
    if nome == "unidade":
        if n is not None or prop_nome is not None:
            raise ValueError("'unidade' só aceita o parâmetro consulta (o nome da unidade)")
        if not isinstance(consulta, str) or any(c in consulta for c in " \t\r\n\x00") or not _RX_UNIDADE.fullmatch(consulta):
            raise ValueError("'consulta' inválida -- nome de unidade de usuário, ex.: laya-roteador.service")
        return base + ["--", consulta]
    if nome in ("busca_texto", "opiniao_jev"):
        if n is not None or prop_nome is not None:
            raise ValueError(f"'{nome}' só aceita o parâmetro consulta")
        if not isinstance(consulta, str) or not consulta.strip() or len(consulta) > _CONSULTA_MAX \
                or any(c in consulta for c in "\r\n\x00"):
            raise ValueError(f"'consulta' inválida ou ausente -- até {_CONSULTA_MAX} caracteres, uma linha só")
        return base + ["--", consulta.strip()]
    if nome == "busca_semantica":
        if prop_nome is not None:
            raise ValueError("'busca_semantica' não aceita o parâmetro nome -- use 'consulta'")
        if n is None:
            n = 8
        if not isinstance(n, int) or isinstance(n, bool) or not (1 <= n <= 20):
            raise ValueError("n tem de ser inteiro entre 1 e 20")
        if not isinstance(consulta, str) or not consulta.strip():
            raise ValueError("'consulta' ausente -- a frase a buscar por sentido")
        if len(consulta) > _CONSULTA_MAX or any(c in consulta for c in "\r\n\x00"):
            raise ValueError(f"'consulta' inválida -- até {_CONSULTA_MAX} caracteres, uma linha só")
        base += [str(int(n)), "--", consulta.strip()]
        return base
    if nome in ("git_log", "cache_conselho"):
        if prop_nome is not None:
            raise ValueError(f"'{nome}' não aceita o parâmetro nome")
        if n is None:
            n = 10 if nome == "git_log" else 20
        if not isinstance(n, int) or isinstance(n, bool) or not (1 <= n <= 50):
            raise ValueError("n tem de ser inteiro entre 1 e 50")
        base.append(str(int(n)))
    elif nome == "p8_verificar":
        if n is not None:
            raise ValueError("'p8_verificar' não aceita o parâmetro n -- use 'nome'")
        if not isinstance(prop_nome, str) or "/" in prop_nome or ".." in prop_nome \
                or not _RX_NOME_PROPOSTA.match(prop_nome):
            raise ValueError(
                "'nome' inválido ou ausente -- só minúsculas, dígitos, ponto, "
                "hífen e underscore, sem '/' nem '..'"
            )
        base.append(prop_nome)
    else:
        if n is not None:
            raise ValueError(f"'{nome}' não aceita o parâmetro n")
        if prop_nome is not None:
            raise ValueError(f"'{nome}' não aceita o parâmetro nome")
    return base


# --- redação de segredo, pela régua canônica ------------------------------
def _padroes() -> list[str]:
    """Lê PADROES_SEGREDO de scripts/varredura_segredo.sh -- a MESMA régua do
    P-1 e do sanitizar.py. Três consumidores, uma fonte: padrão novo passa a
    valer aqui de graça, e não há régua paralela para apodrecer.

    FALHA FECHADA: sem conseguir ler os padrões, este serviço não responde.
    Devolver saída não-redigida "porque a régua não carregou" seria abrir
    exatamente o vazamento que a redação existe para fechar.
    """
    sh = REPO / "scripts" / "varredura_segredo.sh"
    r = subprocess.run(
        ["bash", "-c", f'source "$1"; printf "%s\\n" "${{PADROES_SEGREDO[@]}}"', "_", str(sh)],
        capture_output=True, text=True, timeout=30,
    )
    linhas = [x for x in r.stdout.splitlines() if x.strip()]
    if r.returncode != 0 or not linhas:
        raise RuntimeError(f"não consegui ler PADROES_SEGREDO de {sh}")
    return linhas


_RX: list[re.Pattern] | None = None


def _redigir(texto: str) -> tuple[str, int]:
    """Troca cada trecho que casa a régua por marcador. Devolve (texto, n)."""
    global _RX
    if _RX is None:
        traduz = {"[[:space:]]": r"\s", "[[:alnum:]]": r"[A-Za-z0-9]",
                  "[[:digit:]]": r"\d", "[[:alpha:]]": r"[A-Za-z]"}
        compilados = []
        for p in _padroes():
            for posix, py in traduz.items():
                p = p.replace(posix, py)
            try:
                compilados.append(re.compile(p))
            except re.error:
                # Padrão que não traduz não pode virar silêncio: falha fechada.
                raise RuntimeError(f"padrão não compilável na régua: {p!r}")
        _RX = compilados
    n = 0
    for rx in _RX:
        texto, k = rx.subn("[SEGREDO REDIGIDO]", texto)
        n += k
    return texto, n


# --- leitura: o SENTIDO da saída, calculado, não deixado pro modelo adivinhar --
# Achado real, MEMÓRIAS (524)/(525): a Seth recebeu "0 loaded units listed" do
# `servicos` e concluiu "falta de unidades ativas" -- o contrário do fato (zero
# unidades em FALHA = saudável). A descrição dizia "Vazio é bom", mas nunca
# viajava junto com a saída. Aqui: só leitura que dá pra CALCULAR da saída (ou
# de um fato fixo da Máquina), nunca opinião. Sem leitura segura -> None, e o
# modelo fica com a saída + a descrição.
def _leitura(nome: str, texto: str, codigo: int, head_local: str | None = None) -> str | None:
    if nome == "busca_texto":
        if codigo == 1:
            return "nenhuma ocorrência (sem acento, por palavras) no vault nem em extras/ -- tente busca_semantica (por sentido)."
        notas = {ln.split(":", 1)[0] for ln in texto.splitlines() if ln.startswith(("memoria/", "extras/"))}
        return f"{len(notas)} nota(s) com a frase; abra com vault_consultar." if codigo == 0 else None
    if nome == "unidade":
        d = dict(l.split("=", 1) for l in texto.splitlines() if "=" in l)
        if d.get("LoadState") == "not-found":
            return f"unidade {d.get('Id', '?')}: NÃO existe (not-found)."
        return f"{d.get('Id', '?')}: {d.get('ActiveState', '?')}/{d.get('SubState', '?')}, arquivo {d.get('UnitFileState', '?')}."
    if nome == "laya_treino":
        d = dict(l.split("=", 1) for l in texto.splitlines() if "=" in l and not l.startswith("janela"))
        if "faltam" not in d:
            return None
        f = d["faltam"]
        if not f.isdigit():
            return "não medido: a leitura dos exemplos foi inconclusiva -- não afirme quantos faltam."
        return ("mínimo atingido: há exemplos novos suficientes para treinar." if f == "0"
                else f"faltam {f} exemplo(s) real(is) novo(s) para o mínimo de {d.get('minimo_para_treinar', '?')}.")
    if nome == "servicos":
        m = re.search(r"(\d+) loaded units? listed", texto)
        if m is None:
            return None
        k = int(m.group(1))
        return ("nenhuma unidade de usuário em falha -- saudável."
                if k == 0 else f"{k} unidade(s) de usuário em FALHA -- listadas abaixo.")
    if nome == "git_status":
        linhas = [x for x in texto.splitlines() if x.strip()]
        ramo = next((x for x in linhas if x.startswith("## ")), None)
        arquivos = [x for x in linhas if not x.startswith("## ")]
        partes = [("árvore limpa (nada modificado nem staged)" if not arquivos
                   else f"{len(arquivos)} arquivo(s) modificado(s)/staged/novo(s)")]
        if ramo:
            ad = re.search(r"ahead (\d+)", ramo); at = re.search(r"behind (\d+)", ramo)
            if ad or at:
                partes.append(f"{ad.group(1) if ad else 0} commit(s) à frente e "
                              f"{at.group(1) if at else 0} atrás do remoto rastreado")
            elif "..." in ramo:
                partes.append("em dia com o remoto rastreado (na última busca local; "
                              "pra medir o remoto AGORA use git_sync)")
        return "; ".join(partes) + "."
    if nome == "git_diff_stat":
        return ("nada difere de HEAD -- a árvore de trabalho é igual ao último commit."
                if not texto.strip() else "há diferença em relação a HEAD -- arquivos listados abaixo.")
    if nome == "git_sync":
        m = re.search(r"\b([0-9a-f]{40})\s+refs/heads/main\b", texto)
        if m is None:
            # Achado na varredura tripla (527): com a rede instável o remoto não
            # respondeu, a saída veio vazia com exit=0 e NENHUMA leitura --
            # silêncio que um modelo pode ler como "tudo certo".
            return (f"o remoto NÃO respondeu com o SHA de main (exit={codigo}) -- "
                    f"sync NÃO verificado. Isto é `lacuna`, não 'sincronizado'.")
        if not head_local:
            return None
        remoto = m.group(1)
        return (f"remoto = HEAD local ({remoto[:7]}) -- sincronizado." if remoto == head_local
                else f"DIFERENTE: HEAD local {head_local[:7]}, remoto {remoto[:7]} -- "
                     f"a cópia local não é o canon publicado.")
    if nome == "perimetro":
        m = re.search(r"^=== RESULTADO GERAL: .*$", texto, re.M)
        return m.group(0).strip("= ").strip() if m else None
    if nome in ("selos", "suite_controles"):
        return ("exit=0 -- passou." if codigo == 0
                else f"exit={codigo} -- FALHOU; o motivo está na saída abaixo.")
    if nome == "p8_verificar":
        if re.search(r"^PODE APLICAR:", texto, re.M):
            return "PODE APLICAR -- as 4 checagens passaram (par presente, hash, assinatura, apply --check)."
        m = re.search(r"^FALHA (\d):", texto, re.M)
        return (f"NÃO PODE APLICAR -- parou na checagem {m.group(1)} de 4; motivo na saída abaixo."
                if m else "NÃO PODE APLICAR -- ver saída abaixo (uso incorreto ou par ausente).")
    return None


def _executar(nome: str, n: int | None, prop_nome: str | None = None,
              consulta: str | None = None) -> str:
    permitidos = {k: k for k in COMANDOS}
    if nome not in permitidos:
        raise ValueError(f"comando fora da lista: {str(nome)[:40]!r}")
    nome = permitidos[nome]  # só chave da lista fechada segue adiante: o executável nunca vem do pedido
    argv = _argv(nome, n, prop_nome, consulta)
    _, timeout, _desc = COMANDOS[nome]
    try:
        r = subprocess.run(argv, cwd=str(REPO), capture_output=True, text=True,
                           timeout=timeout, shell=False)
        bruto = (r.stdout or "") + (("\n[stderr]\n" + r.stderr) if r.stderr.strip() else "")
        codigo = r.returncode
    except subprocess.TimeoutExpired:
        return (f"$ {nome}\n[ERRO] estourou o timeout de {timeout}s -- nada a afirmar "
                f"sobre o resultado. Isto é `lacuna`, não 'passou'.")
    except OSError as e:
        return f"$ {nome}\n[ERRO] não consegui executar: {e}"

    texto, redigidos = _redigir(bruto)
    total_linhas = texto.count("\n") + 1 if texto else 0
    head_local = None
    if nome == "git_sync":
        try:
            head_local = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(REPO),
                                        capture_output=True, text=True, timeout=10,
                                        shell=False).stdout.strip() or None
        except (subprocess.TimeoutExpired, OSError):
            head_local = None
    cabeca = [f"$ {nome}  (exit={codigo})", f"[o que é: {_desc}]"]
    leitura = _leitura(nome, texto, codigo, head_local)
    if leitura:
        cabeca.append(f"[leitura: {leitura}]")
    if redigidos:
        cabeca.append(f"[{redigidos} trecho(s) redigido(s) pela régua de segredo]")
    if len(texto) > TETO_CHARS:
        cortado = texto[:TETO_CHARS]
        linhas_mostradas = cortado.count("\n") + 1
        cabeca.append(
            f"[CORTADO em {TETO_CHARS} chars — mostrando {linhas_mostradas} de "
            f"{total_linhas} linhas. O total está aqui de propósito: com ele "
            f"você SABE o que ficou de fora, e não precisa declarar "
            f"`lacuna: leitura parcial` às cegas.]")
        texto = cortado
    else:
        cabeca.append(f"[{total_linhas} linha(s), completo]")
    return "\n".join(cabeca) + "\n\n" + texto


class _H(BaseHTTPRequestHandler):
    server_version = "seth_verificador/1.0"

    def log_message(self, *a):  # silencioso; o journal do systemd basta
        pass

    def _resp(self, codigo: int, obj: dict):
        corpo = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self):
        if self.path.rstrip("/") in ("", "/comandos"):
            return self._resp(200, {"comandos": {k: v[2] for k, v in COMANDOS.items()}})
        self._resp(404, {"erro": "só GET /comandos e POST /verificar"})

    # Só GET e POST existem. PUT/PATCH/DELETE nem são definidos -> 501 do
    # BaseHTTPRequestHandler. Este canal não escreve, por construção.
    def do_POST(self):
        if self.path.rstrip("/") != "/verificar":
            return self._resp(404, {"erro": "rota desconhecida; use POST /verificar"})
        try:
            tam = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return self._resp(400, {"erro": "Content-Length inválido"})
        if tam > CORPO_MAX:
            return self._resp(413, {"erro": f"corpo acima de {CORPO_MAX} bytes"})
        try:
            pedido = json.loads(self.rfile.read(tam) or b"{}")
        except ValueError:
            return self._resp(400, {"erro": "corpo não é JSON"})
        if not isinstance(pedido, dict):
            return self._resp(400, {"erro": "corpo tem de ser objeto JSON"})

        nome = pedido.get("comando")
        if nome not in COMANDOS:
            return self._resp(400, {
                "erro": f"comando '{nome}' não está na lista fechada",
                "disponiveis": sorted(COMANDOS),
                "nota": "Este canal não executa comando livre, por desenho. "
                        "Se falta uma verificação, ela entra na lista por proposta "
                        "assinada (P-8), não por parâmetro.",
            })
        try:
            texto = _executar(nome, pedido.get("n"), pedido.get("nome"), pedido.get("consulta"))
        except ValueError as e:
            return self._resp(400, {"erro": str(e)})
        except RuntimeError as e:
            return self._resp(503, {"erro": f"falha fechada: {e}"})
        self._resp(200, {"comando": nome, "saida": texto})


def _selftest() -> int:
    casos, ok = [], 0
    # 1. comando fora da lista não vira argv
    try:
        _argv("rm -rf /", None); casos.append(("comando livre recusado", False))
    except KeyError:
        casos.append(("comando livre recusado", True))
    # 2. n fora da faixa
    for mau in (0, 51, "5; rm -rf /", 3.5, True):
        try:
            _argv("git_log", mau); casos.append((f"n={mau!r} recusado", False))
        except (ValueError, TypeError):
            casos.append((f"n={mau!r} recusado", True))
    # 3. n válido entra como inteiro
    casos.append(("git_log n=5 -> argv", _argv("git_log", 5)[-1] == "5"))
    try:
        _argv("servicos", None, consulta="x.service"); casos.append(("servicos com consulta: o erro aponta o comando unidade", False))
    except ValueError as e:
        casos.append(("servicos com consulta: o erro aponta o comando unidade", "unidade" in str(e)))
    casos.append(("unidade válida -> argv termina no nome, depois de --", _argv("unidade", None, consulta="laya-roteador.service")[-2:] == ["--", "laya-roteador.service"]))
    for mau in ("../x.service", "a b.service", "UPPER.service", "x.service;rm", "x", "x.service\n", "/etc/passwd.service", "-x.service"):
        try:
            _argv("unidade", None, consulta=mau); casos.append((f"unidade {mau!r} recusada", False))
        except ValueError:
            casos.append((f"unidade {mau!r} recusada", True))
    try:
        _argv("servicos", None, consulta="x.service"); casos.append(("servicos continua sem consulta", False))
    except ValueError:
        casos.append(("servicos continua sem consulta", True))
    casos.append(("unidade só --user, sem shell", _argv("unidade", None, consulta="a.timer")[:3] == ["systemctl", "--user", "show"]))
    casos.append(("leitura: laya_treino com faltam=5", "faltam 5" in (_leitura("laya_treino", "minimo_para_treinar=20\nfaltam=5\n", 0) or "")))
    casos.append(("leitura: laya_treino com faltam=nao_medido", "não medido" in (_leitura("laya_treino", "faltam=nao_medido\n", 0) or "")))
    casos.append(("leitura: laya_treino com faltam=0", "mínimo atingido" in (_leitura("laya_treino", "faltam=0\n", 0) or "")))
    try:
        _argv("laya_treino", None, consulta="x"); casos.append(("laya_treino não aceita consulta", False))
    except ValueError:
        casos.append(("laya_treino não aceita consulta", True))
    casos.append(("laya_treino: argv fixo", _argv("laya_treino", None) == ["python3", "scripts/laya_treino.py", "--estado"]))
    casos.append(("leitura: unidade ativa", "active/running" in (_leitura("unidade", "Id=a.service\nLoadState=loaded\nActiveState=active\nSubState=running\nUnitFileState=enabled\n", 0) or "")))
    casos.append(("leitura: unidade inexistente", "NÃO existe" in (_leitura("unidade", "Id=b.service\nLoadState=not-found\nActiveState=inactive\n", 0) or "")))
    # 4. comando que não aceita n recusa n
    try:
        _argv("perimetro", 3); casos.append(("perimetro recusa n", False))
    except ValueError:
        casos.append(("perimetro recusa n", True))
    # 5. redação: a régua pega chave montada em pedaços (literal não existe aqui)
    chave = "".join(["sk", "-", "A" * 40])
    red, n = _redigir(f"vazou {chave} aqui")
    casos.append(("segredo redigido", n >= 1 and chave not in red))
    # 6. texto inocente não é tocado
    _, n2 = _redigir("commit dc19621 sha256 8783d29d ok")
    casos.append(("texto limpo intacto", n2 == 0))
    # 6b. (670) busca_semantica: a consulta vira UM elemento de argv depois de `--`
    av = _argv("busca_semantica", None, None, "--reindex; rm -rf ~")
    casos.append(("consulta vira dado depois de --", av[-2:] == ["--", "--reindex; rm -rf ~"] and av[-3] == "8"))
    for mau in ["x" * 201, "linha\noutra", "", None]:
        try:
            _argv("busca_semantica", None, None, mau); casos.append((f"consulta {str(mau)[:8]!r} recusada", False))
        except ValueError:
            casos.append((f"consulta {str(mau)[:8]!r} recusada", True))
    # (705) opiniao_jev: consulta vira DADO depois de "--", n recusado
    aoj = _argv("opiniao_jev", None, None, "apagar os checkpoints antigos")
    casos.append(("opiniao_jev: consulta depois de '--'", aoj[-2:] == ["--", "apagar os checkpoints antigos"]
                  and aoj[:3] == ["python3", "redesign/router/decisor.py", "--opinar"]))
    try:
        _argv("opiniao_jev", 3, None, "x"); casos.append(("opiniao_jev recusa n", False))
    except ValueError:
        casos.append(("opiniao_jev recusa n", True))
    avt = _argv("busca_texto", None, None, "-e x")
    casos.append(("busca_texto: consulta é dado", avt[-2:] == ["--", "-e x"]))
    try:
        _argv("git_status", None, None, "x"); casos.append(("git_status recusa consulta", False))
    except ValueError:
        casos.append(("git_status recusa consulta", True))
    # 7. nenhum argv contém shell
    casos.append(("nenhum argv usa shell",
                  all(a[0] not in ("sh", "-c") and "sh -c" not in " ".join(a)
                      for a, _t, _d in COMANDOS.values())))
    # 8. leitura calculada (MEMÓRIAS (525)) -- o caso real que a Seth leu ao contrário
    vazio = "UNIT LOAD ACTIVE SUB DESCRIPTION\n\n0 loaded units listed.\n"
    casos.append(("servicos 0 -> saudável", "saudável" in (_leitura("servicos", vazio, 0) or "")))
    casos.append(("servicos 2 -> FALHA",
                  "2 unidade(s)" in (_leitura("servicos", "x.service loaded failed failed x\n\n2 loaded units listed.", 0) or "")))
    casos.append(("git_status limpo", "árvore limpa" in (_leitura("git_status", "## main...origin/main\n", 0) or "")))
    casos.append(("git_status sujo+ahead",
                  (lambda r: "1 arquivo" in r and "2 commit(s) à frente" in r)(
                      _leitura("git_status", "## main...origin/main [ahead 2]\n M REGRAS.md\n", 0) or "")))
    casos.append(("git_diff_stat vazio", "nada difere" in (_leitura("git_diff_stat", "", 0) or "")))
    sha = "a" * 40
    casos.append(("git_sync igual", "sincronizado" in (_leitura("git_sync", f"{sha}\trefs/heads/main\n", 0, sha) or "")))
    casos.append(("git_sync diferente", "DIFERENTE" in (_leitura("git_sync", f"{sha}\trefs/heads/main\n", 0, "b" * 40) or "")))
    casos.append(("git_sync sem HEAD local -> sem leitura", _leitura("git_sync", f"{sha}\trefs/heads/main", 0, None) is None))
    casos.append(("git_sync remoto mudo -> lacuna", "NÃO verificado" in (_leitura("git_sync", "", 0, sha) or "")))
    casos.append(("git_sync erro de rede -> lacuna", "exit=128" in (_leitura("git_sync", "fatal: unable to access", 128, sha) or "")))
    casos.append(("perimetro repete RESULTADO",
                  "OK -- 16 OK" in (_leitura("perimetro", "x\n=== RESULTADO GERAL: OK -- 16 OK · 0 FALHA ===\n", 0) or "")))
    casos.append(("selos exit!=0 -> FALHOU", "FALHOU" in (_leitura("selos", "", 1) or "")))
    casos.append(("estado sem leitura inventada", _leitura("estado", "HEAD: x", 0) is None))
    # 9. p8_verificar -- validação de `nome` (defesa em profundidade, ANTES do script de baixo)
    for mau in (None, "", "../etc/passwd", "nome/com/barra", "Maiuscula", "espaço aqui", "a" * 100):
        try:
            _argv("p8_verificar", None, mau)
            casos.append((f"p8_verificar nome={mau!r} recusado", False))
        except ValueError:
            casos.append((f"p8_verificar nome={mau!r} recusado", True))
    casos.append(("p8_verificar nome válido -> argv",
                  _argv("p8_verificar", None, "memorias-frias-fora-da-raiz-2026-09-25")[-1]
                  == "memorias-frias-fora-da-raiz-2026-09-25"))
    try:
        _argv("p8_verificar", 3, "nome-ok"); casos.append(("p8_verificar recusa n", False))
    except ValueError:
        casos.append(("p8_verificar recusa n", True))
    try:
        _argv("git_log", None, "nome-ok"); casos.append(("git_log recusa nome", False))
    except ValueError:
        casos.append(("git_log recusa nome", True))
    # 10. leitura calculada do p8_verificar
    casos.append(("p8_verificar PODE APLICAR -> leitura",
                  "PODE APLICAR" == (_leitura("p8_verificar", "OK 1: par presente\nPODE APLICAR: x\n", 0) or "")[:12]))
    casos.append(("p8_verificar FALHA 2 -> leitura cita a checagem",
                  "checagem 2" in (_leitura("p8_verificar", "OK 1: par presente\nFALHA 2: sha256 não bate\n", 1) or "")))
    for nome, passou in casos:
        print(("PASS  " if passou else "FALHA ") + nome)
        ok += 1 if passou else 0
    print(f"\nSELFTEST {'OK' if ok == len(casos) else 'FALHOU'} -- {ok}/{len(casos)}")
    return 0 if ok == len(casos) else 1


def main() -> int:
    if "--selftest" in sys.argv:
        return _selftest()
    host, porta = BIND.split(":")
    srv = ServidorConcorrenciaLimitada((host, int(porta)), _H)
    print(f"seth_verificador em {BIND} — read-only, {len(COMANDOS)} comandos na lista fechada",
          flush=True)
    srv.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
