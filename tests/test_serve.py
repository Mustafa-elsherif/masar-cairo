import json
import threading
import urllib.error
import urllib.request

import numpy as np
import pytest

from masar import serve, work
from masar.network import Census


def ask(url):
    try:
        with urllib.request.urlopen(url, timeout=20) as reply:
            return reply.status, reply.headers, reply.read()
    except urllib.error.HTTPError as problem:
        return problem.code, problem.headers, problem.read()


@pytest.fixture
def web(folder, monkeypatch):
    page = folder / "page"
    (page / "map").mkdir(parents=True)
    (page / "index.html").write_text('<!doctype html><html lang="ar" dir="rtl">hello')
    (page / "map" / "a.webp").write_bytes(b"picture")
    (page / "results.json").write_text("{}")
    n = np.array(["حلوان"]), np.array(["Helwan"]), np.array(["قسم حلوان"]), np.array(["Cairo"])
    one = np.ones(1)
    monkeypatch.setattr(work.Work, "census", Census(*n, one * 900, one, one, one, []))
    w = work.Work(folder, lambda *_: None)
    out = serve.server(w, page, "127.0.0.1", 0)
    threading.Thread(target=out.serve_forever, daemon=True).start()
    yield out, f"http://127.0.0.1:{out.server_port}"
    out.shutdown()
    out.server_close()


def test_the_page_is_marked_live_and_locked_down(web):
    _, base = web
    code, headers, body = ask(base + "/")
    assert code == 200 and b"data-live" in body
    assert "default-src 'none'" in headers["Content-Security-Policy"]
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert "Python" not in headers["Server"]
    assert ask(base + "/map/a.webp")[1]["Content-Type"] == "image/webp"


@pytest.mark.parametrize("path", ["/../plan.json", "/%2e%2e/plan.json", "/results.json", "/x"])
def test_only_the_page_is_served(web, path):
    assert ask(web[1] + path)[0] == 404


def test_questions_wait_until_passengers_settle(web):
    out, base = web
    code, headers, _ = ask(base + "/api/trip?from=Helwan&to=Helwan")
    assert code == 503 and headers["Retry-After"]
    assert ask(base + "/healthz")[0] == 503
    out.answers.prepare()
    assert ask(base + "/healthz")[0] == 200
    code, _, body = ask(base + "/api/trip?from=Helwan&to=%D8%AD%D9%84%D9%88%D8%A7%D9%86")
    told = json.loads(body)
    assert code == 200 and told["from"]["en"] == "Helwan, Helwan"
    assert told["plan"]["minutes"] > 0 and told["plan"]["legs"][-1]["to"] == "work"


def test_bad_questions_are_refused(web):
    out, base = web
    out.answers.prepare()
    assert ask(base + "/api/trip?from=Helwan")[0] == 400
    assert ask(base + "/api/trip?from=Helwan&to=" + "x" * 200)[0] == 400
    assert ask(base + "/api/trip?from=Helwan&to=Atlantis")[0] == 404


def test_a_failure_to_prepare_is_told_not_hidden(web, monkeypatch):
    out, base = web

    def broken(*_):
        raise OSError("no network")

    monkeypatch.setattr(out.answers.work, "settled", broken)
    out.answers.prepare()
    code, _, body = ask(base + "/healthz")
    assert code == 503 and "no network" in json.loads(body)["problem"]
