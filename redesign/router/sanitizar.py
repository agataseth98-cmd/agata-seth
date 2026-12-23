#!/usr/bin/env python3
"""sanitizar.py — scrub de segredo ANTES de uma chamada sair pelo OmniRoute (P1-02).

Uma régua só: os padrões vêm de `codigo/scripts/varredura_segredo.sh` (`PADROES_SEGREDO`),
extraídos via `bash -c 'source ...; printf ...'` — sem re-digitar, sem segunda cópia.
A única tradução ERE→Python é `[[:space:]]` → conjunto explícito; qualquer outra classe
POSIX faz o módulo falhar alto (não adivinha).

Falha FECHADA: padrão casado ⇒ `sanitizar_payload` levanta `SegredoNoPayload`. Não
mascara e envia — bloqueia. Quem chama devolve erro ao caller sem ecoar o segredo.

Uso:
    python3 redesign/router/sanitizar.py --padroes
        # imprime os 7 padrões (auditoria da régua única)

    python3 redesign/router/sanitizar.py --autoteste
        # fixtures offline: cada padrão casa o que deve, casos limpos passam. exit 0 = OK

    python3 redesign/router/sanitizar.py --selftest < entrada
        # entrada = JSON de payload (dict) OU texto cru. Imprime {bloqueado, achados}.
        # exit 0 = limpo · 3 = bloqueado · 2 = uso errado
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys

# SETH_REPO -- mesma env var que seth_gateway.py/seth_escriba.py já respeitam
# (achado 04/09/2026: este módulo era o único hardcoded em ~/agata, quebra em
# qualquer checkout fora do $HOME real de quem roda o processo).
REPO = os.environ.get("SETH_REPO") or str(Path(__file__).resolve().parents[2])   # raiz do checkout (CI e casa)
SH_PADROES = os.path.join(REPO, "codigo", "scripts", "varredura_segredo.sh")
if not os.path.isfile(SH_PADROES):
    SH_PADROES = os.path.join(REPO, "scripts", "varredura_segredo.sh")

# ERE POSIX -> Python. `[[:space:]]` em locale C = [ \t\n\r\f\v]. Só esta.
_POSIX_CLASSES = {"[[:space:]]": r"[ \t\n\r\f\v]"}
_POSIX_SOBRANDO = re.compile(r"\[\[:[a-z]+:\]\]")

_ROTULOS = [
    "aws-access-key-id",
    "google-api-key",
    "github-token",
    "openai-style-key",
    "slack-token",
    "pem-private-key",
    "heuristica-KEY/TOKEN/SECRET/PASSWORD",
    # Acrescentados 09/09/2026 junto com os padrões correspondentes em
    # scripts/varredura_segredo.sh. ESTA LISTA É PAREADA POR POSIÇÃO com o
    # array PADROES_SEGREDO daquele arquivo (compilar(), logo abaixo, casa
    # os dois por índice e só usa estes nomes se os COMPRIMENTOS baterem --
    # senão cai pra "padrao-N" e o autoteste reprova). Acrescentar padrão lá
    # sem acrescentar rótulo aqui quebra os dois de uma vez: medido nesta
    # data, o autoteste caiu com 6 FALHA de rótulo antes desta linha existir.
    "anthropic-openrouter-openai-project-key",
    "groq-key",
    "huggingface-token",
    "github-fine-grained-pat",
    "zhipu-glm-key",
]


class PadraoNaoTraduzivel(RuntimeError):
    pass


class SegredoNoPayload(Exception):
    def __init__(self, achados: list[dict]):
        self.achados = achados
        nomes = ", ".join(sorted({a["padrao_rotulo"] for a in achados}))
        super().__init__(f"payload bloqueado — casou: {nomes}")


def _extrair_padroes(sh_path: str = SH_PADROES) -> list[str]:
    """Fonte da verdade: o array PADROES_SEGREDO do .sh, como o bash o vê."""
    r = subprocess.run(
        ["bash", "-c", f'source "$1"; printf "%s\\n" "${{PADROES_SEGREDO[@]}}"', "_", sh_path],
        capture_output=True,
        text=True,
    )
    if r.returncode != 0:
        raise RuntimeError(f"não consegui ler PADROES_SEGREDO de {sh_path}: {r.stderr.strip()}")
    linhas = [ln for ln in r.stdout.splitlines() if ln.strip()]
    if not linhas:
        raise RuntimeError(f"PADROES_SEGREDO vazio em {sh_path}")
    return linhas


def _ere_para_python(p: str) -> str:
    for posix, repl in _POSIX_CLASSES.items():
        p = p.replace(posix, repl)
    sobra = _POSIX_SOBRANDO.search(p)
    if sobra:
        raise PadraoNaoTraduzivel(
            f"classe POSIX não traduzida: {sobra.group(0)} em {p!r} — "
            f"adicione a tradução explícita em _POSIX_CLASSES, não adivinhe"
        )
    return p


def compilar(sh_path: str = SH_PADROES) -> list[tuple[str, str, re.Pattern]]:
    brutos = _extrair_padroes(sh_path)
    rotulos = _ROTULOS if len(brutos) == len(_ROTULOS) else [f"padrao-{i}" for i in range(len(brutos))]
    out = []
    for rotulo, bruto in zip(rotulos, brutos):
        out.append((rotulo, bruto, re.compile(_ere_para_python(bruto))))
    return out


_COMPILADOS: list[tuple[str, str, re.Pattern]] | None = None


def _regras() -> list[tuple[str, str, re.Pattern]]:
    global _COMPILADOS
    if _COMPILADOS is None:
        _COMPILADOS = compilar()
    return _COMPILADOS


def _redigir(trecho: str) -> str:
    n = len(trecho)
    cabeca = trecho[:4]
    return f"{cabeca}…[{n} chars]"


# (22/10/2026, P-8 sanitizador-cascata) Dados pessoais e nomes de projeto, só para saída a
# provedor EXTERNO (proxy: pessoal=True quando o modelo não é local). Régua SEPARADA da de
# segredo: e-mail no código quebraria o pré-commit (varredura_segredo.sh).
PADROES_PESSOAIS = [
    ("pessoal-email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("pessoal-cpf", re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b")),
    ("pessoal-cnpj", re.compile(r"\b\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}\b")),
    ("pessoal-telefone", re.compile(r"\(\d{2}\)\s?9?\d{4}-?\d{4}\b|\b9\d{4}-\d{4}\b")),
]
# Lista PRIVADA de nomes de projeto: uma por linha, fora do repositório. Ausente ou vazia ⇒ só a
# régua de padrões (e-mail, CPF, CNPJ, telefone) vale. (22/10/2026: freio removido por decisão do Humano.)
NOMES_PROJETO_PATH = os.path.expanduser("~/.config/agata/nomes-projeto.txt")


def _nomes_projeto(caminho: str | None = None) -> list[str]:
    caminho = caminho or NOMES_PROJETO_PATH
    if not os.path.exists(caminho):
        return []
    with open(caminho, encoding="utf-8") as f:
        return [l.strip() for l in f if l.strip() and not l.lstrip().startswith("#")]


def varrer_pessoal(texto: str, nomes: list[str]) -> list[dict]:
    """Como varrer(), para dados pessoais e nomes de projeto. Nome de projeto não aparece no achado."""
    achados = []
    for rotulo, rx in PADROES_PESSOAIS:
        for m in rx.finditer(texto):
            achados.append({"padrao_rotulo": rotulo, "padrao": rx.pattern,
                            "trecho_redigido": _redigir(m.group(0)), "pos": m.start()})
    for nome in nomes:
        rx = re.compile(r"(?<!\w)" + re.escape(nome) + r"(?!\w)", re.IGNORECASE)
        for m in rx.finditer(texto):
            achados.append({"padrao_rotulo": "pessoal-nome-projeto", "padrao": "(lista privada)",
                            "trecho_redigido": f"[nome de projeto, {len(m.group(0))} chars]", "pos": m.start()})
    return achados


def varrer(texto: str) -> list[dict]:
    """Lista de {padrao_rotulo, padrao, trecho_redigido, pos}. Nunca devolve o segredo."""
    achados = []
    for rotulo, bruto, rx in _regras():
        for m in rx.finditer(texto):
            achados.append(
                {
                    "padrao_rotulo": rotulo,
                    "padrao": bruto,
                    "trecho_redigido": _redigir(m.group(0)),
                    "pos": m.start(),
                }
            )
    return achados


# (17/11/2026, P-8 teto-sanitizador-17-11) era 12. Medido: o schema da tool
# `question` do OpenCode TUI chega a 13 (tools[4]...options.items.properties.label.type)
# e era barrado com 422 na rota seth-livre. 32 cobre schemas JSON reais com
# folga e continua travando recursão patológica; acima do teto segue FECHADO.
_PROFUNDIDADE_MAX = 32
_NOS_MAX = 20000         # trava contra payload absurdamente grande (nº de chaves/itens visitados)


class _TetoDeVarreduraExcedido(Exception):
    """Interno: payload profundo/largo demais pra garantir varredura completa —
    ver achado de (04/09/2026, segunda auditoria) logo abaixo."""


def _campos_texto(payload):
    """Rende TODA string em qualquer profundidade do payload (dict/list aninhado).

    Achado real (auditoria 04/09/2026, Camada C): a versão anterior só olhava
    campos fixos (system/prompt/messages[].content/input) — um segredo em
    `tools[].function.description`, `metadata`, ou qualquer campo custom
    passava ileso. `sanitizar_payload` promete "falha FECHADA" (docstring do
    módulo); a lista fixa era falha ABERTA pra tudo que não citou. Recursivo,
    sem lista de campo — nenhum campo novo do formato OpenAI-compat (ou de um
    provedor) pode reabrir esta lacuna por omissão.

    Achado 2, segunda auditoria (04/09/2026, Camada C — parecer externo
    verificado e reproduzido antes de aceitar, não só lido): a versão anterior
    desta função, ao bater o teto de profundidade/nós, fazia `return` em vez
    de sinalizar — a varredura simplesmente PARAVA ali, sem avisar quem chama,
    e tudo que ficava além do teto (não visitado) passava como se estivesse
    limpo. Reproduzido de verdade: segredo no nível 13 (teto=12) e segredo
    depois do nó 20.001 (teto=20.000) **passavam sem bloquear** — o mesmo
    payload OpenAI-compat real nunca bate esse teto (comentário abaixo), mas
    um payload construído de propósito bate, e o teto virava a própria porta
    de saída do segredo. Corrigido: bater o teto agora LEVANTA
    `_TetoDeVarreduraExcedido`, que `sanitizar_payload` trata como bloqueio —
    "não consigo garantir que está limpo" fecha, não abre.
    """
    contador = [0]

    def _anda(no, caminho, profundidade):
        contador[0] += 1
        if contador[0] > _NOS_MAX or profundidade > _PROFUNDIDADE_MAX:
            raise _TetoDeVarreduraExcedido(
                f"teto de varredura excedido em '{caminho}' "
                f"(nós={contador[0]}, profundidade={profundidade}) — "
                f"payload OpenAI-compat real não deveria chegar aqui"
            )
        if isinstance(no, str):
            yield caminho, no
        elif isinstance(no, dict):
            for k, v in no.items():
                # A CHAVE também é texto que sai na requisição. Antes só o
                # VALOR era varrido, e `{"sk-...": 1}` é JSON perfeitamente
                # válido -- o segredo ia inteiro pro provedor. Medido em
                # 09/09/2026. Custo: um yield a mais por chave; o teto de nós
                # não muda (a chave não é um nó novo, anda junto do valor).
                if isinstance(k, str):
                    yield (f"{caminho}.<chave>" if caminho else "<chave>"), k
                yield from _anda(v, f"{caminho}.{k}" if caminho else str(k), profundidade + 1)
        elif isinstance(no, (list, tuple)):
            # tuple junto de list: não sai de json.loads, mas sanitizar_payload
            # é biblioteca pública (redesign/mcp/discord/servidor.py importa
            # `varrer`) e um chamador Python legítimo passa tupla sem pensar.
            for i, v in enumerate(no):
                yield from _anda(v, f"{caminho}[{i}]", profundidade + 1)
        elif isinstance(no, (bytes, bytearray)):
            # idem: corpo binário que carrega texto. `errors="replace"` nunca
            # levanta -- varrer é melhor que pular por não decodificar.
            yield caminho, bytes(no).decode("utf-8", errors="replace")
        # números/bool/None/etc: nada a varrer

    yield from _anda(payload, "", 0)


def sanitizar_payload(payload: dict, pessoal: bool = False, nomes: list[str] | None = None) -> dict:
    """Falha FECHADA: casou um padrão OU excedeu o teto de varredura ⇒ levanta
    SegredoNoPayload. Senão, devolve igual. Ver _TetoDeVarreduraExcedido acima
    — bater o teto vira bloqueio, nunca passagem silenciosa."""
    achados = []
    if pessoal and nomes is None:
        nomes = _nomes_projeto()
    try:
        for campo, texto in _campos_texto(payload):
            for a in varrer(texto):
                achados.append({**a, "campo": campo or "(raiz)"})
            if pessoal:
                for a in varrer_pessoal(texto, nomes):
                    achados.append({**a, "campo": campo or "(raiz)"})
    except _TetoDeVarreduraExcedido as e:
        achados.append({
            "padrao_rotulo": "teto-de-varredura-excedido",
            "padrao": f"profundidade>{_PROFUNDIDADE_MAX} ou nós>{_NOS_MAX}",
            "trecho_redigido": "(payload não varrido por inteiro — bloqueado por precaução)",
            "pos": -1,
            "campo": str(e),
        })
    if achados:
        raise SegredoNoPayload(achados)
    return payload


# --------------------------------------------------------------------------- #
# CLI                                                                          #
# --------------------------------------------------------------------------- #
# Fixtures montadas de fragmentos: nenhuma linha-fonte deste arquivo pode casar
# um dos 7 padrões (senão o P-1 do perímetro barra o commit, e está certo em
# barrar). Os valores só se formam em runtime, ao juntar os pedaços.
def _fx(*partes: str) -> str:
    return "".join(partes)


_FIXTURES_CASA = [
    ("aws-access-key-id", _fx("AK", "IA", "A" * 16)),
    ("google-api-key", _fx("AI", "za", "b" * 35)),
    ("github-token", _fx("gh", "p", "_", "c" * 36)),
    ("openai-style-key", _fx("sk", "-", "d" * 20)),
    ("slack-token", _fx("xo", "xb", "-", "1234567890")),
    ("pem-private-key", _fx("---", "--BEGIN ", "RSA ", "PRIVATE ", "KEY", "---", "--")),
    ("heuristica-KEY/TOKEN/SECRET/PASSWORD", _fx("API", "_KEY", " = ", '"', "abcdef0123456789ABCD", '"')),
    # Os 5 padrões acrescentados em (419) também precisam de fixture, senão o
    # autoteste passa sem exercitá-los -- cobertura que não cobre é o mesmo
    # tipo de cerimônia que o P-7 morto era. Montados por _fx pelo motivo de
    # sempre: literal inteiro no arquivo faria o próprio P-1 barrar o commit.
    ("anthropic-openrouter-openai-project-key", _fx("sk", "-", "ant", "-api03-", "e" * 30)),
    ("groq-key", _fx("gs", "k", "_", "f" * 44)),
    ("huggingface-token", _fx("h", "f", "_", "g" * 34)),
    ("github-fine-grained-pat", _fx("git", "hub", "_pat_", "h" * 55)),
    ("zhipu-glm-key", _fx("0" * 32, ".", "i" * 16)),
]
_FIXTURES_LIMPO = [
    "responda só: ok",
    _fx("o padrão sk", "-[A-Za-z0-9]{20,} casa chave OpenAI"),  # menção, não valor
    _fx("aki de manhã cedo, sem AK", "IA aqui"),
    "meu token de metrô",
]


def _payload_fundo(n: int, folha) -> dict:
    d = {"valor": folha}
    for _ in range(n):
        d = {"nivel": d}
    return d


def _autoteste() -> int:
    falhas = 0
    for esperado, texto in _FIXTURES_CASA:
        achados = varrer(texto)
        rotulos = {a["padrao_rotulo"] for a in achados}
        # o texto pode casar mais de um padrão; basta o esperado estar entre eles
        ok = esperado in rotulos or (esperado.startswith("heuristica") and achados)
        print(f"{'PASS' if ok else 'FALHA'}  casa[{esperado}]  -> {sorted(rotulos) or '(nada)'}")
        falhas += 0 if ok else 1
    for texto in _FIXTURES_LIMPO:
        achados = varrer(texto)
        ok = not achados
        print(f"{'PASS' if ok else 'FALHA'}  limpo  {texto!r:50}  -> {[a['padrao_rotulo'] for a in achados] or 'ok'}")
        falhas += 0 if ok else 1

    # Regressão do achado de auditoria externa (04/09/2026, verificado e
    # reproduzido antes de aceitar): segredo além do teto de profundidade/nós
    # tinha que continuar bloqueado, não passar em silêncio porque a
    # varredura simplesmente parou de olhar.
    segredo = _fx("AK", "IA", "A" * 16)
    for nome, payload in [
        (f"profundidade > teto ({_PROFUNDIDADE_MAX + 1} > {_PROFUNDIDADE_MAX})",
         _payload_fundo(_PROFUNDIDADE_MAX + 1, segredo)),
        # dentro do teto o segredo é varrido de verdade (não passa por estar fundo)
        ("segredo no nível 13, dentro do teto", _payload_fundo(13, segredo)),
        ("nós > teto (20001 itens)", {"itens": (["x"] * 20001) + [segredo]}),
    ]:
        bloqueou = False
        try:
            sanitizar_payload(payload)
        except SegredoNoPayload:
            bloqueou = True
        print(f"{'PASS' if bloqueou else 'FALHA'}  teto-excedido[{nome}]  -> "
              f"{'bloqueado' if bloqueou else 'PASSOU SEM BLOQUEAR'}")
        falhas += 0 if bloqueou else 1
    # controle (17/11/2026): forma da tool `question` do OpenCode, profundidade 13
    question = {"model": "seth-livre", "messages": [{"role": "user", "content": "oi"}],
                "tools": [{"type": "function", "function": {"name": "question", "parameters": {
                    "type": "object", "properties": {"questions": {"type": "array", "items": {
                        "type": "object", "properties": {"options": {"type": "array", "items": {
                            "type": "object", "properties": {"label": {"type": "string"}}}}}}}}}}}]}
    try:
        ok = sanitizar_payload(question) == question
    except SegredoNoPayload:
        ok = False
    print(f"{'PASS' if ok else 'FALHA'}  teto-excedido[controle: schema da tool question (13) não bloqueia]  -> "
          f"{'ok' if ok else 'bloqueou à toa'}")
    falhas += 0 if ok else 1
    # controle: payload normal, bem dentro do teto, não pode ser afetado
    normal = {"model": "auto/chat", "messages": [{"role": "user", "content": "oi"}]}
    ok = sanitizar_payload(normal) == normal
    print(f"{'PASS' if ok else 'FALHA'}  teto-excedido[controle: payload normal não bloqueia]  -> "
          f"{'ok' if ok else 'bloqueou à toa'}")
    falhas += 0 if ok else 1

    # (22/10/2026) dados pessoais e nomes de projeto: só na saída externa
    nomes_fake = ["ProjetoZeta"]  # nome FICTÍCIO de teste; a lista real fica fora do repositório
    for esperado, texto in [
        ("pessoal-email", "escreva para fulano@exemplo.com.br amanhã"),
        ("pessoal-cpf", "CPF 123.456.789-09 do cliente"),
        ("pessoal-cnpj", "CNPJ 12.345.678/0001-95 da empresa"),
        ("pessoal-telefone", "ligue para (11) 98765-4321 depois"),
        ("pessoal-nome-projeto", "o ProjetoZeta está parado"),
    ]:
        rotulos = {a["padrao_rotulo"] for a in varrer_pessoal(texto, nomes_fake)}
        ok = esperado in rotulos
        print(f"{'PASS' if ok else 'FALHA'}  pessoal[{esperado}]  -> {sorted(rotulos) or '(nada)'}")
        falhas += 0 if ok else 1
    limpo = "a Seth lê a memória e responde em português"
    ok = not varrer_pessoal(limpo, nomes_fake)
    print(f"{'PASS' if ok else 'FALHA'}  pessoal[limpo]  -> {'ok' if ok else 'casou à toa'}")
    falhas += 0 if ok else 1
    ok = _nomes_projeto("/caminho/que/nao/existe/nomes.txt") == []
    print(f"{'PASS' if ok else 'FALHA'}  pessoal[lista ausente: só a régua de padrões segue]")
    falhas += 0 if ok else 1
    # local não muda: com pessoal=False, e-mail passa
    ok = sanitizar_payload({"messages": [{"role": "user", "content": "fulano@exemplo.com.br"}]}) is not None
    print(f"{'PASS' if ok else 'FALHA'}  pessoal[local/desligado não bloqueia]")
    falhas += 0 if ok else 1

    print(f"\n{'AUTOTESTE OK' if not falhas else f'AUTOTESTE FALHOU ({falhas})'}")
    return 0 if not falhas else 1


def _selftest(raw: str) -> int:
    raw = raw.strip()
    payload = None
    try:
        obj = json.loads(raw)
        if isinstance(obj, dict):
            payload = obj
    except (ValueError, TypeError):
        pass
    if payload is not None:
        try:
            sanitizar_payload(payload)
        except SegredoNoPayload as e:
            print(json.dumps({"bloqueado": True, "achados": e.achados}, ensure_ascii=False, indent=2))
            return 3
        print(json.dumps({"bloqueado": False, "achados": []}, ensure_ascii=False, indent=2))
        return 0
    achados = varrer(raw)
    print(json.dumps({"bloqueado": bool(achados), "achados": achados}, ensure_ascii=False, indent=2))
    return 3 if achados else 0


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    if arg == "--padroes":
        for rotulo, bruto, _ in _regras():
            print(f"{rotulo}\t{bruto}")
        raise SystemExit(0)
    if arg == "--autoteste":
        raise SystemExit(_autoteste())
    if arg == "--selftest":
        raise SystemExit(_selftest(sys.stdin.read()))
    print(__doc__)
    raise SystemExit(2)
