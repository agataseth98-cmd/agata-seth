#!/usr/bin/env python3
"""pacote_tarefa.py — pacote de contexto minimo para um executor (16/12/2026). So biblioteca padrao.

Um executor recebe o PACOTE, nao o canon nem a conversa: objetivo, arquivos que pode ESCREVER, arquivos que pode so
LER, comando de teste, regras minimas e o hash do canon (para saber se mudou). Fora da lista: parar e pedir.

  pacote_tarefa.py --objetivo TXT --escrita a.py,b.py [--leitura c.py] [--teste CMD] [--id NOME] [--prompt] [--saida F.json]

Sem --prompt imprime o JSON do pacote (entrada de conflito_tarefas.py). Com --prompt imprime o texto para colar no
executor. Recusa caminho fora do repositorio e qualquer coisa de segredo (.env, chaves).
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CANON = ("REGRAS.md", "PROTOCOLOS.md", "FALHAS.md", "PROJETO.md")
SEGREDO = re.compile(r"(^|/)(\.env[^/]*|.*\.(pem|key)|id_[a-z0-9]+|.*secret.*|\.ssh/.*)$", re.I)
REGRAS_MINIMAS = (
    "Trabalhe so nos arquivos de ESCRITA; os de LEITURA sao so consulta. Precisa de outro arquivo: pare e peca.",
    "Nunca abra ~/.config/agata/.env nem imprima segredo. Sem sudo. Nao rode scripts/aprovar.sh.",
    "Nao commite nem aplique: entregue o diff e a saida real do teste. Nao afirme o que nao mediu; diga 'nao medido'.",
    "Resposta curta: resultado, evidencia (saida do teste), o que ficou de fora. Em portugues.",
)


def sha(caminho: Path) -> str:
    return hashlib.sha256(caminho.read_bytes()).hexdigest()


def item(raiz: Path, rel: str) -> dict:
    p = (raiz / rel).resolve()
    if raiz.resolve() not in p.parents or SEGREDO.search(p.relative_to(raiz.resolve()).as_posix()):
        raise SystemExit(f"recusado: {rel} fica fora do repositorio ou parece segredo")
    return {"caminho": p.relative_to(raiz.resolve()).as_posix(),
            "sha256": sha(p) if p.is_file() else None, "existe": p.is_file()}


def montar(objetivo: str, escrita: list[str], leitura: list[str], teste: str | None,
           id_: str | None = None, raiz: Path = RAIZ) -> dict:
    if not objetivo.strip() or not escrita:
        raise SystemExit("recusado: objetivo e ao menos um arquivo de escrita sao obrigatorios")
    canon = {c: sha(raiz / c)[:16] for c in CANON if (raiz / c).is_file()}
    pacote = {"versao": 1, "id": id_ or hashlib.sha256(objetivo.encode()).hexdigest()[:10], "objetivo": objetivo.strip(),
              "escrita": [item(raiz, r) for r in escrita], "leitura": [item(raiz, r) for r in leitura],
              "teste": teste, "canon_sha256_16": canon, "regras": list(REGRAS_MINIMAS)}
    pacote["tokens_estimados"] = len(prompt(pacote)) // 4  # estimativa grosseira: 4 caracteres por token
    return pacote


def prompt(p: dict) -> str:
    esc = "\n".join(f"- {a['caminho']}" + ("" if a["existe"] else " (novo)") for a in p["escrita"])
    lei = "\n".join(f"- {a['caminho']}" for a in p["leitura"]) or "- (nenhum)"
    regras = "\n".join(f"- {r}" for r in p["regras"])
    return (f"TAREFA {p['id']}\nObjetivo: {p['objetivo']}\n\nPode ESCREVER:\n{esc}\nPode so LER:\n{lei}\n\n"
            f"Teste (rode e cole a saida real): {p['teste'] or '(nenhum informado)'}\n\nRegras:\n{regras}\n\n"
            f"Nao leia o canon nem o historico; o canon na hora deste pacote tem hash {json.dumps(p['canon_sha256_16'])}.")


def main(argv: list[str]) -> int:
    a = argparse.ArgumentParser(prog="pacote_tarefa.py")
    a.add_argument("--objetivo", required=True)
    a.add_argument("--escrita", required=True)
    a.add_argument("--leitura", default="")
    a.add_argument("--teste")
    a.add_argument("--id")
    a.add_argument("--prompt", action="store_true")
    a.add_argument("--saida")
    x = a.parse_args(argv)
    lista = lambda s: [i.strip() for i in s.split(",") if i.strip()]
    p = montar(x.objetivo, lista(x.escrita), lista(x.leitura), x.teste, x.id)
    texto = prompt(p) if x.prompt else json.dumps(p, ensure_ascii=False, indent=1)
    if x.saida:
        Path(x.saida).write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf-8")
    print(texto)
    if x.prompt:
        print(f"\n[pacote ~{p['tokens_estimados']} tokens estimados]", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
