"""Projeção local da memória comum. O cache do Conselho continua sendo a fonte."""
import fcntl
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "router"))
import cache_conselho


def projetar(con):
    if not cache_conselho.ARQ.is_file():
        raise FileNotFoundError("cache do Conselho indisponível")
    with cache_conselho.ARQ.with_suffix(".lock").open("a") as trava:
        fcntl.flock(trava, fcntl.LOCK_SH)
        ok, total, motivo = cache_conselho.verificar()
        if not ok:
            raise ValueError(motivo)
        registros = cache_conselho.ler(total)
    for r in registros:
        caminho = f"cache-conselho/{r['n']}"
        oid = "alex:" + caminho
        texto = cache_conselho.filtrar(f"{r['ts']} · {r['autor']} · {r['tipo']} · {caminho}\n"
                                       + r["texto"] + "\n" + (r.get("fonte") or ""))
        digest = hashlib.sha256(texto.encode()).hexdigest()
        con.execute("INSERT INTO objects VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (oid, "registro", None, caminho, 1, None, digest, "project", "registrado",
                     "conselho", "cache:" + r["h"], "sha256", "not_checked"))
        row = con.execute("INSERT INTO trechos(object_id,linha,texto) VALUES (?,1,?)", (oid, texto))
        con.execute("INSERT INTO trechos_fts(rowid,texto) VALUES (?,?)", (row.lastrowid, texto))
    return len(registros)
