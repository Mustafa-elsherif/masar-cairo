"""The page with live answers: which vehicles to take for any trip, today and with the plan.

Standard library only. Files are read once at the start, so no request ever names a path on
disk. The first start settles passengers, which takes a few minutes; until then the page works
and questions are answered with "not yet".
"""

from __future__ import annotations

import json
import mimetypes
import sys
import threading
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import ask
from .work import Work

LONGEST = 80  # letters in a place's name
HEADERS = {
    "Content-Security-Policy": "default-src 'none'; img-src 'self' data:; style-src 'self'; "
    "script-src 'self'; font-src 'self'; connect-src 'self'; base-uri 'none'; "
    "form-action 'none'; frame-ancestors 'none'",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
}
KINDS = {".js": "text/javascript", ".webp": "image/webp", ".woff2": "font/woff2"}


def pages(folder: Path) -> dict[str, tuple[bytes, str]]:
    """Every file of the page, by the path it is asked for."""
    out = {}
    for path in sorted(folder.rglob("*")):
        if path.is_file() and path.suffix not in (".md", ".json"):
            kind = KINDS.get(path.suffix) or mimetypes.guess_type(path.name)[0]
            if kind and (kind.startswith("text/") or "svg" in kind):
                kind += "; charset=utf-8"
            out["/" + path.relative_to(folder).as_posix()] = (path.read_bytes(), kind or "")
    if "/index.html" in out:
        text, kind = out["/index.html"]
        live = text.replace(b'<html lang="ar"', b'<html data-live lang="ar"', 1)
        out["/"] = out["/index.html"] = (live, kind)
    return out


class Answers:
    def __init__(self, work: Work):
        self.work, self.ready, self.failed = work, False, ""
        self.trip = lru_cache(maxsize=2048)(self._trip)
        self.lock = threading.Lock()

    def prepare(self) -> None:
        try:
            self.work.settled("today")
            self.work.settled("plan")
            _ = self.work.census
            self.ready = True
        except Exception as problem:  # shown by /healthz; the page itself still works
            self.failed = f"{type(problem).__name__}: {problem}"
            print("Could not prepare:", self.failed, file=sys.stderr, flush=True)

    def _trip(self, start: str, end: str) -> dict:
        with self.lock:  # one at a time: each uses every core
            return ask.trip(self.work, start, end)

    def reply(self, path: str, query: dict[str, list[str]]) -> tuple[int, dict]:
        if path == "/healthz":
            return (200 if self.ready else 503), {"ready": self.ready, "problem": self.failed}
        if path != "/api/trip":
            return 404, {"error": "There is nothing here."}
        names = [query.get(k, [""])[0].strip() for k in ("from", "to")]
        if not all(names) or max(map(len, names)) > LONGEST:
            return 400, {"error": "Give both places: /api/trip?from=Helwan&to=Maadi"}
        if not self.ready:
            return 503, {"error": "Passengers are still settling. Try again in a few minutes."}
        try:
            return 200, self.trip(*names)
        except ask.Unknown as problem:
            return 404, {"error": str(problem)}


def server(work: Work, folder: Path, host: str, port: int) -> ThreadingHTTPServer:
    files, answers = pages(folder), Answers(work)

    class Handler(BaseHTTPRequestHandler):
        server_version, sys_version = "masar", ""
        timeout = 20

        def _send(self, code: int, body: bytes, kind: str) -> None:
            self.send_response(code)
            for k, v in HEADERS.items():
                self.send_header(k, v)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-cache")
            if code == 503:
                self.send_header("Retry-After", "60")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def do_GET(self) -> None:
            url = urlsplit(self.path)
            if url.path in files:
                self._send(200, *files[url.path])
                return
            code, answer = answers.reply(url.path, parse_qs(url.query, max_num_fields=4))
            body = json.dumps(answer, ensure_ascii=False).encode()
            self._send(code, body, "application/json; charset=utf-8")

        do_HEAD = do_GET

        def log_message(self, *_) -> None:
            pass  # where people travel is nobody's business

    out = ThreadingHTTPServer((host, port), Handler)
    out.daemon_threads = True
    out.answers = answers
    return out


def run(work: Work, folder: Path, host: str, port: int) -> None:
    web = server(work, folder, host, port)
    threading.Thread(target=web.answers.prepare, daemon=True).start()
    print(f"Masar is at http://{host}:{port}/", flush=True)
    try:
        web.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        web.server_close()
