#!/usr/bin/env python3
"""Passaporte de Continuidade v1: prova, por hash, qual canon e qual cadeia de cache uma Agata tinha.

Spec: redesign/passaporte/spec/spec.md. Subcomandos:
  exportar --saida CAMINHO [--canon DIR] [--cache ARQ] [--anterior ARQ] [--data ISO] [--nomes ARQ]
  verificar ARQ [--canon DIR] [--cache ARQ] [--anterior ARQ] [--registrar]
  importar-leitura ARQ [--canon DIR] [--cache ARQ] [--anterior ARQ]
  --selftest

Não restaura nada: o arquivo prova o canon e não contém o canon. Só biblioteca padrão.
Códigos: 0 ok (divergência de canon é relatório, não falha); 1 integridade quebrada ou versão
desconhecida; 2 uso (caminho ou data inválidos); 3 exportação recusada (segredo, dado pessoal,
sanitizador indisponível, cadeia do cache quebrada).
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import hashlib
import io
import json
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "redesign" / "router"))
import cache_conselho as cc  # noqa: E402  (define SETH_REPO antes do sanitizador)
import sanitizar  # noqa: E402

VERSAO = 1
ZERO = "0" * 64
CANON_FIXO = ("REGRAS.md", "PROTOCOLOS.md", "FALHAS.md", "PROJETO.md", "PROJETO_REFERENCIA.md", "ONDE_ESTAMOS.md")
# Q2 (16/12/2026): fora do passaporte. Nunca se abrem; entram só como lacuna declarada.
EXCLUIDOS_Q2 = ("MEMÓRIAS.md", "MEMORIAS-MORNO.md")
CHAVES_TOPO = frozenset({"versao", "gerado_em", "canon", "cache", "decisoes", "lacunas", "cadeia"})
NOME_RECIBO = "passaporte-verificador"


class Parar(Exception):
    def __init__(self, msg: str, codigo: int):
        super().__init__(msg)
        self.msg = msg
        self.codigo = codigo


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _canon(doc: dict) -> bytes:
    return json.dumps(doc, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _h_do_doc(doc: dict) -> str:
    """SHA-256 do JSON canônico sem cadeia.h (o próprio h não entra no hash)."""
    d = copy.deepcopy(doc)
    d["cadeia"].pop("h", None)
    return _sha(_canon(d))


@contextlib.contextmanager
def _cache_em(caminho: Path):
    """verificar() e anotar() do cache_conselho leem o caminho global; aponta e restaura."""
    anterior = cc.ARQ
    cc.ARQ = Path(caminho)
    try:
        yield
    finally:
        cc.ARQ = anterior


def _regs(caminho: Path) -> list[dict]:
    return [json.loads(l) for l in caminho.read_bytes().split(b"\n") if l.strip()]


def _posicao(texto: str, pos: int) -> str:
    linha = texto.count("\n", 0, pos) + 1
    coluna = pos - (texto.rfind("\n", 0, pos) + 1) + 1
    return f"linha {linha}, coluna {coluna}"


def _varre(texto: str, nomes: list[str]) -> list[str]:
    """Segredo e dado pessoal. Devolve rótulo e posição; o trecho achado nunca sai daqui."""
    try:
        achados = sanitizar.varrer(texto) + sanitizar.varrer_pessoal(texto, nomes)
    except Exception as exc:  # falha fechada: varredura que não roda não libera nada
        raise Parar("sanitizador indisponível: a varredura não rodou; nada foi gravado", 3) from exc
    return [f"{a['padrao_rotulo']}, {_posicao(texto, a['pos'])}" for a in achados]


def _sanitizador_ok() -> None:
    try:
        if not sanitizar.compilar():
            raise RuntimeError("padrões vazios")
    except Exception as exc:
        raise Parar("sanitizador indisponível: padrões de segredo não carregaram; nada foi gravado", 3) from exc


def _nomes(caminho: str | None) -> list[str]:
    if caminho is None:
        return sanitizar._nomes_projeto()
    p = Path(caminho)
    if not p.is_file():
        raise Parar("lista privada informada não existe; nada foi gravado", 2)
    return sanitizar._nomes_projeto(str(p))


def _estrutura_ok(doc) -> bool:
    if not isinstance(doc, dict) or set(doc) != CHAVES_TOPO:
        return False
    canon, cache, cad = doc["canon"], doc["cache"], doc["cadeia"]
    return (isinstance(doc["gerado_em"], str)
            and isinstance(canon, dict) and set(canon) == {"itens"} and isinstance(canon["itens"], list)
            and all(isinstance(i, dict) and set(i) == {"nome", "estado", "sha256"}
                    and i["nome"] in CANON_FIXO and isinstance(i["estado"], str)
                    and (i["sha256"] is None or isinstance(i["sha256"], str))
                    for i in canon["itens"])
            and isinstance(cache, dict) and set(cache) == {"resultado", "linhas", "ultimo_h"}
            and type(cache["linhas"]) is int and isinstance(cache["ultimo_h"], str)
            and isinstance(doc["decisoes"], list) and all(isinstance(x, dict) for x in doc["decisoes"])
            and isinstance(doc["lacunas"], list) and all(isinstance(x, str) for x in doc["lacunas"])
            and isinstance(cad, dict) and set(cad) == {"ant", "h"}
            and all(isinstance(cad[k], str) for k in ("ant", "h")))


def _ler_passaporte(caminho: Path, codigo: int = 1) -> dict:
    """Lê e confere versão, estrutura e h. Qualquer falha vira Parar; nunca traceback."""
    try:
        doc = json.loads(caminho.read_bytes())
    except (OSError, ValueError) as exc:
        raise Parar(f"{caminho.name}: não é JSON legível", codigo) from exc
    if isinstance(doc, dict):
        v = doc.get("versao")
        if type(v) is not int or v != VERSAO:
            raise Parar(f"{caminho.name}: versão desconhecida; esta ferramenta só verifica a versão {VERSAO}", codigo)
    if not _estrutura_ok(doc):
        raise Parar(f"{caminho.name}: estrutura inesperada (campos do topo)", codigo)
    if _h_do_doc(doc) != doc["cadeia"]["h"]:
        raise Parar(f"{caminho.name}: h não bate; o arquivo foi alterado", codigo)
    return doc


def _canon_itens(canon_dir: Path, nomes: list[str]) -> tuple[list[dict], list[str], list[str]]:
    itens, lacunas, achados = [], [], []
    for nome in CANON_FIXO:
        arq = canon_dir / nome
        if not arq.is_file():
            itens.append({"nome": nome, "estado": "ausente", "sha256": None})
            lacunas.append(f"canon {nome}: ausente nesta exportação")
            continue
        b = arq.read_bytes()
        achados += [f"canon {nome}: {x}" for x in _varre(b.decode("utf-8", "replace"), nomes)]
        itens.append({"nome": nome, "estado": "presente", "sha256": _sha(b)})
    lacunas += [f"canon {nome}: excluído por decisão do Humano (Q2, 16/12/2026); lacuna declarada"
                for nome in EXCLUIDOS_Q2]
    return itens, lacunas, achados


def _ler_cache(caminho: Path) -> tuple[dict, list[dict], list[str]]:
    if not caminho.is_file():
        return {"resultado": "ausente", "linhas": 0, "ultimo_h": ""}, [], ["cache: arquivo ausente nesta exportação"]
    with _cache_em(caminho):
        ok, _, msg = cc.verificar()
    if not ok:
        raise Parar(f"cadeia do cache quebrada: {msg}", 3)
    regs = _regs(caminho)
    cache = {"resultado": "integra", "linhas": len(regs), "ultimo_h": regs[-1]["h"][:12] if regs else ""}
    decisoes = [{"id": r["n"], "data": r["ts"][:10], "h": r["h"]} for r in regs if r.get("tipo") == "decisao"]
    return cache, decisoes, []


def _data(texto: str | None) -> str:
    if texto is None:
        return datetime.now().astimezone().isoformat(timespec="seconds")
    try:
        d = datetime.fromisoformat(texto)
    except ValueError as exc:
        raise Parar("--data não é ISO 8601", 2) from exc
    if d.tzinfo is None:
        raise Parar("--data sem fuso horário", 2)
    return d.isoformat(timespec="seconds")


def _destino(saida: str) -> Path:
    p = Path(saida).expanduser()
    if p.is_dir():
        p = p / ".passaporte.json"
    if not p.parent.is_dir():
        raise Parar("pasta de saída não existe; nada foi gravado", 2)
    if p.exists():
        raise Parar("arquivo de saída já existe; escolha outro caminho", 2)
    return p


def _gravar(destino: Path, conteudo: bytes, h: str) -> None:
    fd, tmp = tempfile.mkstemp(dir=str(destino.parent), prefix=".passaporte-", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(conteudo)
            f.flush()
            os.fsync(f.fileno())
        if destino.exists():
            raise Parar("arquivo de saída apareceu durante a exportação; nada foi gravado", 2)
        os.replace(tmp, destino)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(tmp)
        raise
    if _ler_passaporte(destino)["cadeia"]["h"] != h:
        raise Parar("conferência pós-gravação falhou", 1)


def exportar(a: argparse.Namespace) -> int:
    destino = _destino(a.saida)
    data = _data(a.data)
    canon_dir = Path(a.canon) if a.canon else RAIZ
    nomes = _nomes(a.nomes)
    _sanitizador_ok()
    itens, lacunas, achados = _canon_itens(canon_dir, nomes)
    cache, decisoes, lac_cache = _ler_cache(Path(a.cache) if a.cache else Path(cc.ARQ))
    ant = ZERO
    if a.anterior:
        try:
            ant = _ler_passaporte(Path(a.anterior), codigo=3)["cadeia"]["h"]
        except Parar as exc:
            raise Parar(exc.msg, 3) from exc
    doc = {"versao": VERSAO, "gerado_em": data, "canon": {"itens": itens}, "cache": cache,
           "decisoes": decisoes, "lacunas": lacunas + lac_cache, "cadeia": {"ant": ant}}
    doc["cadeia"]["h"] = _h_do_doc(doc)
    final = _canon(doc) + b"\n"
    achados += [f"passaporte: {x}" for x in _varre(final.decode("utf-8"), nomes)]
    if achados:
        linhas = [f"RECUSADO: {len(achados)} achado(s) de segredo ou dado pessoal; nada foi gravado."]
        linhas += [f"  {x}" for x in achados]
        raise Parar("\n".join(linhas), 3)
    _gravar(destino, final, doc["cadeia"]["h"])
    presentes = sum(1 for i in itens if i["estado"] == "presente")
    print(f"exportado: {destino}")
    print(f"canon: {presentes} presente(s), {len(itens) - presentes} ausente(s); só sha256 por arquivo")
    print(f"cache: {cache['resultado']}, {cache['linhas']} linha(s), último h {cache['ultimo_h'] or '-'}")
    print(f"decisões: {len(decisoes)} (id, data e hash da linha; sem texto)")
    for lac in doc["lacunas"]:
        print(f"lacuna: {lac}")
    print(f"cadeia h: {doc['cadeia']['h'][:12]}")
    return 0


def _comparar_cache(cache_doc: dict, caminho: Path) -> list[str]:
    if not caminho.is_file():
        return ["cache local: ausente"]
    with _cache_em(caminho):
        ok, _, msg = cc.verificar()
    if not ok:
        return [f"cache local: quebrado: {msg}"]
    if cache_doc["resultado"] == "ausente":
        return ["cache: passaporte sem cache; não comparado"]
    regs = _regs(caminho)
    k = cache_doc["linhas"]
    if k > len(regs):
        return [f"cache: divergente (local tem {len(regs)} linha(s), passaporte {k})"]
    if k and regs[k - 1]["h"][:12] != cache_doc["ultimo_h"]:
        return [f"cache: divergente (linha {k} não bate)"]
    if len(regs) == k:
        return [f"cache: igual ({k} linha(s))"]
    return [f"cache: local tem {len(regs)} linha(s); as {k} do passaporte batem"]


def _registrar(h: str, cache: str | None) -> int:
    texto = f"recibo de verificação do passaporte {h[:16]} (versão {VERSAO}); a comparação com o canon local não é gravada"
    try:
        with (_cache_em(Path(cache)) if cache else contextlib.nullcontext()):
            r = cc.anotar(NOME_RECIBO, texto, tipo="nota", idempotency_key=f"passaporte-{h[:16]}")
    except ValueError as exc:
        raise Parar(f"recibo não gravado: {exc}", 1) from exc
    print("recibo: já existia (idempotente)" if r.get("duplicate") else f"recibo: gravado no cache, n={r['n']}")
    return 0


def _comparar(a: argparse.Namespace, registrar: bool) -> int:
    doc = _ler_passaporte(Path(a.arquivo))
    h = doc["cadeia"]["h"]
    print(f"documento: íntegro, versão {VERSAO}, h {h[:12]}")
    if a.anterior:
        ant = _ler_passaporte(Path(a.anterior))
        if doc["cadeia"]["ant"] != ant["cadeia"]["h"]:
            raise Parar("cadeia: ant não bate com o passaporte anterior", 1)
        print("cadeia: conferida com o passaporte anterior")
    else:
        print("cadeia: não conferida (sem --anterior)")
    if a.canon:
        for item in doc["canon"]["itens"]:
            arq = Path(a.canon) / item["nome"]
            local = _sha(arq.read_bytes()) if arq.is_file() else None
            if local is None:
                estado = "ausente-local" if item["estado"] == "presente" else "ausente"
            elif item["estado"] == "presente" and local == item["sha256"]:
                estado = "igual"
            else:
                estado = "divergente"
            print(f"canon {item['nome']}: {estado}")
    else:
        print("canon: não comparado (sem --canon)")
    for lac in doc["lacunas"]:
        print(f"lacuna: {lac}")
    if a.cache:
        for linha in _comparar_cache(doc["cache"], Path(a.cache)):
            print(linha)
    else:
        print("cache: não comparado (sem --cache)")
    if registrar:
        _registrar(h, a.cache)
    print("RESULTADO: íntegro")
    return 0


def verificar(a: argparse.Namespace) -> int:
    return _comparar(a, registrar=a.registrar)


def importar_leitura(a: argparse.Namespace) -> int:
    return _comparar(a, registrar=False)


def _selftest() -> int:
    testes: list[tuple[str, bool]] = []
    with tempfile.TemporaryDirectory() as tmp, \
            mock.patch.object(cc, "ARQ", Path(tmp) / "cache.jsonl"), \
            mock.patch.object(cc, "LISTA_P20", Path(tmp) / "p20.txt"), \
            mock.patch.object(sanitizar, "NOMES_PROJETO_PATH", str(Path(tmp) / "nomes.txt")):
        t = Path(tmp)
        canon = t / "canon"
        canon.mkdir()
        for nome in CANON_FIXO:
            (canon / nome).write_text(f"texto de {nome}\n", encoding="utf-8")
        cc.anotar("agata-dev", "primeiro fato do selftest")
        cc.anotar("agata-dev", "decisão do selftest", tipo="decisao")
        base = ["--canon", str(canon), "--cache", str(cc.ARQ), "--data", "2026-12-16T10:00:00-03:00"]

        def rodar(*argv: str) -> tuple[int, str]:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = main(list(argv))
            return code, buf.getvalue()

        c1, _ = rodar("exportar", "--saida", str(t / "a.json"), *base)
        c2, _ = rodar("exportar", "--saida", str(t / "b.json"), *base)
        testes.append(("exportação limpa sai com 0", c1 == 0))
        testes.append(("mesma entrada e mesma data geram bytes idênticos",
                       c1 == 0 and c2 == 0 and (t / "a.json").read_bytes() == (t / "b.json").read_bytes()))
        testes.append(("verificação do próprio arquivo passa", rodar("verificar", str(t / "a.json"))[0] == 0))
        dados = bytearray((t / "a.json").read_bytes())
        dados[dados.index(b'"sha256":"') + 9] ^= 0x01
        (t / "c.json").write_bytes(bytes(dados))
        testes.append(("um byte alterado reprova", rodar("verificar", str(t / "c.json"))[0] == 1))
        (canon / "PROJETO.md").write_text("segredo plantado: " + "gh" + "p_" + "A" * 36 + "\n", encoding="utf-8")
        c3, out3 = rodar("exportar", "--saida", str(t / "d.json"), *base)
        testes.append(("segredo no canon recusa com 3 e não grava", c3 == 3 and not (t / "d.json").exists()))
        testes.append(("relatório de recusa não ecoa o segredo", "A" * 36 not in out3 and "github-token" in out3))

    for nome, ok in testes:
        print(("OK    " if ok else "FALHA ") + "selftest: " + nome)
    falhas = sum(1 for _, ok in testes if not ok)
    print(f"SELFTEST PASSAPORTE: {len(testes) - falhas}/{len(testes)} OK")
    return 1 if falhas else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Passaporte de Continuidade v1 (prova por hash, não restaura)")
    ap.add_argument("--selftest", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    e = sub.add_parser("exportar", help="gera o arquivo .passaporte (recusa segredo ou dado pessoal)")
    e.add_argument("--saida", required=True)
    e.add_argument("--canon", default=None)
    e.add_argument("--cache", default=None)
    e.add_argument("--anterior", default=None)
    e.add_argument("--data", default=None)
    e.add_argument("--nomes", default=None, help="lista privada de nomes, uma por linha")
    v = sub.add_parser("verificar", help="confere o arquivo; com --registrar anota recibo no cache")
    v.add_argument("arquivo")
    v.add_argument("--canon", default=None)
    v.add_argument("--cache", default=None)
    v.add_argument("--anterior", default=None)
    v.add_argument("--registrar", action="store_true")
    i = sub.add_parser("importar-leitura", help="compara com o canon local; só lê, nunca grava")
    i.add_argument("arquivo")
    i.add_argument("--canon", default=None)
    i.add_argument("--cache", default=None)
    i.add_argument("--anterior", default=None)
    a = ap.parse_args(argv)
    if a.selftest:
        return _selftest()
    if a.cmd is None:
        ap.print_help()
        return 2
    comandos = {"exportar": exportar, "verificar": verificar, "importar-leitura": importar_leitura}
    try:
        return comandos[a.cmd](a)
    except Parar as exc:
        print(exc.msg)
        return exc.codigo


if __name__ == "__main__":
    raise SystemExit(main())
