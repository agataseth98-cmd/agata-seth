#!/usr/bin/env python3
"""seth_paralelo.py — tarefas paralelas da Seth (15/12/2026): subtarefas independentes em simultâneo, local primeiro.

  seth_paralelo.py rodar ARQ.json [--url URL] [--nuvem N] [--corrida K]
  seth_paralelo.py --selftest

ARQ.json = [{"id": "a", "prompt": "...", "fila": "seth-livre", "privado": false}, ...]
- privado=true (ou fila "local"): só modelo local, uma de cada vez (a GPU é uma) — nada sai da Máquina.
- público: até N (padrão 3) em paralelo pelo gateway, que já põe o local primeiro e a nuvem por capacidade.
- --corrida K (só público, K>=2): a MESMA tarefa vai aos K primeiros modelos de NUVEM da fila (registro de capacidade); vale a
  1ª resposta com texto, o resto é abandonado. Gasta cota de K modelos: só para tarefa curta e importante.
Saída: um JSON por tarefa em stdout {id, ok, modelo, s, texto|erro}. Nunca derruba o lote por uma tarefa."""
import json
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

URL = "http://127.0.0.1:20126/v1/chat/completions"
LOCAL_UNICO = threading.Semaphore(1)   # shortcut: 1 modelo local por vez; trocar por fila por GPU quando houver mais de uma
RAIZ = Path(__file__).resolve().parents[1]


def _chamar(url: str, modelo: str, prompt: str, tmo: float = 150.0) -> tuple[str, str]:
    corpo = json.dumps({"model": modelo, "messages": [{"role": "user", "content": prompt}], "max_tokens": 1500}).encode()
    req = urllib.request.Request(url, corpo, {"Content-Type": "application/json"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=tmo) as r:
        d = json.load(r)
    texto = ((d.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
    if not texto.strip():
        raise ValueError("resposta sem texto")
    return d.get("model") or modelo, texto


def _nuvem_da_fila(fila: str, k: int) -> list[str]:
    sys.path.insert(0, str(RAIZ / "redesign" / "router"))
    import sombra_capacidade as sc
    f = (sc.carregar_registro().get("filas") or {}).get(fila) or []
    return [m for m in f if not m.startswith("ollama-local/")][:k]


def uma(t: dict, url: str, corrida: int) -> dict:
    t0 = time.monotonic()
    try:
        if t.get("privado") or t.get("fila") == "local":
            with LOCAL_UNICO:
                modelo, texto = _chamar(url, "ollama-local/qwen3-30b-a3b-64k:latest",
                                        t["prompt"])
        elif corrida >= 2:
            cands = _nuvem_da_fila(t.get("fila", "seth-livre"), corrida)
            if len(cands) < 2:
                modelo, texto = _chamar(url, t.get("fila", "seth-livre"), t["prompt"])
            else:
                with ThreadPoolExecutor(len(cands)) as ex:
                    fs = [ex.submit(_chamar, url, m, t["prompt"]) for m in cands]
                    erro = None
                    for f in as_completed(fs):
                        try:
                            modelo, texto = f.result()
                            break
                        except Exception as e:  # noqa: BLE001 -- uma perdedora caída não derruba a corrida
                            erro = e
                    else:
                        raise erro or ValueError("corrida sem vencedora")
                    for f in fs:
                        f.cancel()
        else:
            modelo, texto = _chamar(url, t.get("fila", "seth-livre"), t["prompt"])
        return {"id": t["id"], "ok": True, "modelo": modelo, "s": round(time.monotonic() - t0, 1), "texto": texto}
    except Exception as e:  # noqa: BLE001
        return {"id": t.get("id"), "ok": False, "s": round(time.monotonic() - t0, 1), "erro": f"{type(e).__name__}: {e}"}


def rodar(tarefas: list[dict], url: str = URL, nuvem: int = 3, corrida: int = 0) -> list[dict]:
    with ThreadPoolExecutor(max(1, nuvem)) as ex:
        return list(ex.map(lambda t: uma(t, url, corrida), tarefas))


def _selftest() -> int:
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    vistos = []

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            c = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            vistos.append(c["model"])
            time.sleep(0.4)
            txt = "" if c["messages"][0]["content"] == "vazio" else "ok " + c["messages"][0]["content"]
            b = json.dumps({"model": c["model"], "choices": [{"message": {"content": txt}}]}).encode()
            self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

        def log_message(self, *a):
            pass
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}/v1/chat/completions"
    t0 = time.monotonic()
    r = rodar([{"id": str(i), "prompt": f"p{i}"} for i in range(3)], url)
    par = time.monotonic() - t0
    vistos.clear()
    t0 = time.monotonic()
    rp = rodar([{"id": str(i), "prompt": f"p{i}", "privado": True} for i in range(2)], url)
    ser = time.monotonic() - t0
    privados = list(vistos)
    rv = rodar([{"id": "v", "prompt": "vazio"}], url)
    ok = [all(x["ok"] for x in r) and par < 1.0,                       # 3 públicas em paralelo (3 x 0,4 s < 1 s)
          all(x["ok"] for x in rp) and ser >= 0.75,                    # privadas em série (2 x 0,4 s)
          privados and all(m.startswith("ollama-local/") for m in privados),          # privada só a modelo local
          rv[0]["ok"] is False and "sem texto" in rv[0]["erro"]]       # resposta vazia é falha, não sucesso
    for i, o in enumerate(ok, 1):
        print("PASS" if o else "FALHA", i)
    return 0 if all(ok) else 1


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--selftest"]:
        sys.exit(_selftest())
    if a[:1] == ["rodar"] and len(a) >= 2:
        def opt(n, d):
            return type(d)(a[a.index(n) + 1]) if n in a else d
        saida = rodar(json.loads(Path(a[1]).read_text(encoding="utf-8")), opt("--url", URL), opt("--nuvem", 3), opt("--corrida", 0))
        for x in saida:
            print(json.dumps(x, ensure_ascii=False))
        sys.exit(0 if all(x["ok"] for x in saida) else 1)
    print(__doc__)
    sys.exit(2)
