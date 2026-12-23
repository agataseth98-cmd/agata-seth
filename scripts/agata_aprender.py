#!/usr/bin/env python3
"""Registra aprendizado mecânico no bloco Aprendizados de uma skill agata-*.

Uso: python3 scripts/agata_aprender.py --skill agata-fluxo --autor "Claude Opus 4.6" "O que aprendeu."
Também anota no cache do Conselho.
"""
import datetime, subprocess, sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

def main():
    args = sys.argv[1:]
    skill = texto = autor = ""
    i = 0
    resto = []
    while i < len(args):
        if args[i] == "--skill" and i + 1 < len(args):
            skill = args[i + 1]; i += 2
        elif args[i] == "--autor" and i + 1 < len(args):
            autor = args[i + 1]; i += 2
        else:
            resto.append(args[i]); i += 1
    texto = " ".join(resto)
    if not skill or not texto:
        print("uso: agata_aprender.py --skill NOME --autor MODELO \"texto\"", file=sys.stderr)
        return 1
    if not autor:
        autor = "desconhecido"
    skill_file = REPO / ".agents" / "skills" / skill / "SKILL.md"
    if not skill_file.exists():
        print(f"erro: skill '{skill}' não encontrada", file=sys.stderr)
        return 1
    conteudo = skill_file.read_text(encoding="utf-8")
    marcador = "### Aprendizados"
    if marcador not in conteudo:
        print(f"erro: skill '{skill}' sem bloco '### Aprendizados'", file=sys.stderr)
        return 1
    data = datetime.datetime.now().astimezone().strftime("%d/%m/%Y")
    titulo = texto.split(".")[0].strip()
    entrada = f"\n\n**{titulo} ({autor}, {data}).** {texto}"
    pos = conteudo.index(marcador) + len(marcador)
    resto_txt = conteudo[pos:]
    if resto_txt.strip().startswith("(vazio"):
        fim = conteudo.index(")", pos) + 1
        conteudo = conteudo[:pos] + entrada + conteudo[fim:]
    else:
        conteudo = conteudo[:pos] + resto_txt.rstrip() + entrada + "\n"
    skill_file.write_text(conteudo, encoding="utf-8")
    subprocess.run([sys.executable, "-I",
                    str(REPO / "redesign/router/cache_conselho.py"),
                    "anotar", "--autor", autor, "--tipo", "fato",
                    "--texto", f"Aprendizado em {skill}: {texto}"],
                   capture_output=True, timeout=10)
    print(f"ok: {skill}/SKILL.md + cache")
    return 0

if __name__ == "__main__":
    sys.exit(main())
