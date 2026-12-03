#!/usr/bin/env python3
"""Yerel demo sunucusu: arayüzü, klipleri ve /api/route uç noktasını sunar.

    python server.py            # http://localhost:8000
    python server.py --port 9000

Yalnızca web/, clips/ ve catalog.json dışarı açılır (.env asla sunulmaz).
"""

import argparse
import json
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

import router  # noqa: E402

PUBLIC_DIRS = ("web/", "clips/")
PUBLIC_FILES = ("catalog.json",)
MAX_BODY = 4096


def parse_query(raw: bytes) -> str:
    """İstek gövdesinden soruyu çıkarır; bozuk JSON / UTF-8 dışı bayt sunucuyu düşürmez."""
    try:
        data = json.loads(raw.decode("utf-8", errors="replace") or "{}")
        query = data.get("query", "") if isinstance(data, dict) else ""
    except ValueError:
        query = ""
    return str(query)[:500]


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def do_GET(self):
        path = self.path.split("?", 1)[0].lstrip("/")
        if path in ("", "index.html"):
            self.path = "/web/index.html"
        elif not (path.startswith(PUBLIC_DIRS) or path in PUBLIC_FILES) or ".." in path:
            self.send_error(404)
            return
        super().do_GET()

    def do_POST(self):
        if self.path != "/api/route":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", 0))
        if length > MAX_BODY:
            self.send_error(413)
            return
        body = json.dumps(router.route(parse_query(self.rfile.read(length))),
                          ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        # Klip ve statik dosya isteklerini gizle; API çağrılarını ve hataları göster.
        if "/api/route" in self.requestline or fmt.startswith("code "):
            super().log_message(fmt, *args)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()
    router.route("git", use_llm=False)  # yerel model indeksini önceden kur (ilk istek gecikmesin)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Reflog Nöbetçi hazır: http://localhost:{args.port}  (durdurmak için Ctrl+C)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
