"""Open the page on a phone and a desktop size, in both languages, served and from disk, and
use every control on it."""

import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def fits(page):
    return page.evaluate("document.documentElement.scrollWidth - innerWidth") <= 1


def picture(page):
    """The map's pixels, summed up, to see whether it was redrawn."""
    return page.evaluate(
        """() => { const c = document.getElementById('canvas');
        const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
        let a = 0; for (let i = 0; i < d.length; i += 41) a = (a * 31 + d[i]) % 1000000007;
        return a; }"""
    )


def exercise(page, url, served):
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.goto(url)
    expect(page.locator("h1")).to_contain_text("نفس الأتوبيسات")
    assert page.get_attribute("html", "dir") == "rtl" and fits(page)
    page.click("#lang")
    expect(page.locator("h1")).to_contain_text("The same buses")
    assert page.get_attribute("html", "dir") == "ltr" and fits(page)
    expect(page.locator("#facts .fact")).to_have_count(4)
    expect(page.locator("#plates li")).to_have_count(7)

    page.wait_for_timeout(900)  # the layers load
    if served:  # a page opened from disk may not read its canvas back
        seen = {picture(page)}
        for view in ("today", "change", "plan"):
            page.click(f"[data-view={view}]")
            assert page.get_attribute(f"[data-view={view}]", "aria-pressed") == "true"
            page.wait_for_timeout(600)
            seen.add(picture(page))
        assert len(seen) >= 3, "each view should look different"
        before = picture(page)
        page.click("[data-zoom='1.6']")
        page.wait_for_timeout(400)
        assert picture(page) != before
        page.click("[data-zoom='0']")

    was = page.inner_text("#answer")
    page.select_option("#from-district", label="Helwan")
    expect(page.locator("#answer")).not_to_have_text(was)
    page.select_option("#to-district", index=3)
    assert page.locator("#to-centre option").count() >= 1
    assert "min" in page.inner_text("#answer") or "cannot get there" in page.inner_text("#answer")

    shown = page.locator(".ticket").count()
    if page.is_visible("#more"):
        page.click("#more")
        assert page.locator(".ticket").count() > shown
    first = page.locator(".ticket").first
    first.click()
    expect(page.locator(".ticket").first).to_have_attribute("aria-pressed", "true")
    expect(page.locator("#legend")).to_contain_text("→")
    page.locator("#canvas").focus()
    page.keyboard.press("Escape")
    expect(page.locator(".ticket").first).to_have_attribute("aria-pressed", "false")

    for chart in ("steps", "fifths", "wrong"):
        page.locator(f"#{chart} summary").click()
        assert page.locator(f"#{chart} table tbody tr").count() >= 5
    assert fits(page), "tables should not widen the page"
    for image in page.locator("img").all():
        image.scroll_into_view_if_needed()
        page.wait_for_timeout(60)
        assert image.evaluate("i => i.complete && i.naturalWidth > 0"), image.get_attribute("src")
    page.reload()
    assert page.get_attribute("html", "lang") == "en", "the chosen language should be remembered"
    page.click("#lang")
    assert not errors, errors


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=DOCS))
    Thread(target=server.serve_forever, daemon=True).start()
    served = f"http://127.0.0.1:{server.server_port}/"
    with sync_playwright() as p:
        browser = p.chromium.launch(channel=os.environ.get("BROWSER_CHANNEL"))
        for width, height in ((390, 844), (1440, 900)):
            for url in (served, (DOCS / "index.html").as_uri()):
                context = browser.new_context(viewport={"width": width, "height": height})
                exercise(context.new_page(), url, url == served)
                context.close()
                print(f"ok at {width} wide, {url.split(':')[0]}")
        browser.close()


if __name__ == "__main__":
    main()
