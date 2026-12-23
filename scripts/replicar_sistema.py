#!/usr/bin/env python3
"""replicar_sistema.py — exporta e reinstala o que faz o Agata rodar numa Máquina (15/12/2026).

  exportar   copia as unidades systemd de usuário (e os drop-ins) para config/systemd-usuario/ e grava
             config/replicacao-manifesto.json (unidades ligadas, modelos do Ollama). Recusa o que parece segredo.
  instalar   copia config/systemd-usuario/ para ~/.config/systemd/user/, SEM sobrescrever o que já existe (--forcar
             sobrescreve), faz daemon-reload e liga o que o manifesto lista (--ligar). Mostra os modelos a baixar.
  --selftest

Não copia ~/.config/agata/.env (segredos) nem a bandeira da política de memória: ela é decisão do Humano por Máquina
(`touch ~/.config/agata/memorias-somente-locais`)."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DEST = RAIZ / "config" / "systemd-usuario"
MANIFESTO = RAIZ / "config" / "replicacao-manifesto.json"
USUARIO = Path.home() / ".config" / "systemd" / "user"
SEGREDO = re.compile(r"(?i)(key|token|secret|password|passwd)\s*=\s*[^\s%$]{8,}")
IGNORAR = ("app-", "plasma", "xdg")   # unidades de sessão gráfica, não do Agata


def _arquivos(base: Path):
    for p in sorted(base.rglob("*")):
        if p.is_file() and not any(x.endswith(".wants") for x in p.parts) and p.suffix in (".service", ".timer", ".socket", ".conf", ".path") \
                and not p.name.startswith(IGNORAR):
            yield p


def _sh(*cmd) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def exportar() -> int:
    recusados, n = [], 0
    DEST.mkdir(parents=True, exist_ok=True)
    for p in _arquivos(USUARIO):
        if SEGREDO.search(p.read_text(encoding="utf-8", errors="ignore")):
            recusados.append(p.name)
            continue
        alvo = DEST / p.relative_to(USUARIO)
        alvo.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, alvo)
        n += 1
    ligadas = [l.split()[0] for l in _sh("systemctl", "--user", "list-unit-files", "--state=enabled", "--no-legend").splitlines()
               if l.split() and not l.startswith(IGNORAR)]
    modelos = [l.split()[0] for l in _sh("ollama", "list").splitlines()[1:] if l.split() and "-teste" not in l.split()[0]]  # modelos de teste não replicam
    MANIFESTO.write_text(json.dumps({"ligadas": ligadas, "modelos_ollama": modelos,
                                     "bandeiras": ["~/.config/agata/memorias-somente-locais (decisão do Humano, por Máquina)"],
                                     "segredos": "~/.config/agata/.env — copiar à mão, nunca versionar"},
                                    ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"exportadas {n} unidades; recusadas por parecer segredo: {recusados or 'nenhuma'}; manifesto: {MANIFESTO}")
    return 0


def instalar(forcar: bool, ligar: bool) -> int:
    n = 0
    for p in _arquivos(DEST):
        alvo = USUARIO / p.relative_to(DEST)
        if alvo.exists() and not forcar:
            continue
        alvo.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, alvo)
        n += 1
    _sh("systemctl", "--user", "daemon-reload")
    man = json.loads(MANIFESTO.read_text(encoding="utf-8")) if MANIFESTO.exists() else {}
    if ligar:
        for u in man.get("ligadas", []):
            _sh("systemctl", "--user", "enable", u)
    sys.path.insert(0, str(Path(__file__).resolve().parent)); import memoria_vazia
    memoria_vazia.criar(Path(__file__).resolve().parent.parent)  # memória nova começa vazia; a real é só local
    print(f"instaladas {n} unidades. Baixar no Ollama: {', '.join(man.get('modelos_ollama', [])) or '-'}")
    return 0


def main(argv: list[str]) -> int:
    if argv[:1] == ["--selftest"]:
        ok = [bool(SEGREDO.search("Environment=API_KEY=abcdefgh12345")), not SEGREDO.search("Environment=PORT=20126"),
              not SEGREDO.search("EnvironmentFile=%h/.config/agata/x.env")]
        for i, o in enumerate(ok, 1):
            print("PASS" if o else "FALHA", i)
        return 0 if all(ok) else 1
    if argv[:1] == ["exportar"]:
        return exportar()
    if argv[:1] == ["instalar"]:
        return instalar("--forcar" in argv, "--ligar" in argv)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
