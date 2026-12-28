"""Browser test of the installed web version: it opens without a connection, a bad answer from the site never replaces the stored app,
and a new version is offered and installed.

Run from the source folder after python build_app.py:
    python tests/test_offline.py [folder with index.html and sw.js, web by default]
Uses the browser named in CHROME, or Playwright's own Chromium. Exits with status 1 if any check fails.
"""
import http.server, os, pathlib, re, sys, threading
from playwright.sync_api import sync_playwright

WEB = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parents[1] / "web").resolve()
KIND = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".webmanifest": "application/manifest+json", ".png": "image/png"}
BASE = "/heat-recovery/"
fails = []


class Site(http.server.BaseHTTPRequestHandler):
    """The web folder on an address like the public one, which can also fail in the ways a real site or network does."""
    mode, newer = "up", False

    def do_GET(self):
        path = self.path.split("?")[0]
        if Site.mode == "cut":
            return self.connection.close()
        if Site.mode == "sign-in" and path != "/portal":
            self.send_response(302); self.send_header("location", "/portal"); self.send_header("content-length", "0"); return self.end_headers()
        file = WEB / (path[len(BASE):] or "index.html")
        if path == "/portal":
            kind, data = KIND[".html"], b"<!doctype html><title>Wi-Fi</title><p>Sign in to use this network"
        elif Site.mode == "missing" or not path.startswith(BASE) or not file.is_file():
            return self.send_error(404)
        else:
            kind, data = KIND.get(file.suffix, "application/octet-stream"), file.read_bytes()
            if Site.newer and file.name == "sw.js":
                data = re.sub(rb"heat-recovery-[\w.-]+", b"heat-recovery-9.9.9-test", data, count=1)
        self.send_response(200); self.send_header("content-type", kind); self.send_header("content-length", str(len(data))); self.send_header("cache-control", "max-age=0"); self.end_headers(); self.wfile.write(data)

    def log_message(self, *a):
        pass


def check(ok, what):
    print(("PASS  " if ok else "FAIL  ") + what, flush=True)
    if not ok:
        fails.append(what)


def works(pg):
    """The app is on the screen with the result of S2."""
    return "$8.28M" in pg.evaluate("(document.querySelector('.tb') || document.body || { innerText: '' }).innerText")


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
threading.Thread(target=server.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.environ.get("CHROME") or None, args=["--no-sandbox"])
    pg = b.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    pg.goto(f"http://127.0.0.1:{server.server_port}{BASE}"); pg.evaluate("navigator.serviceWorker.ready.then(() => 1)"); pg.wait_for_timeout(4000)
    check(works(pg), "first visit")
    pg.reload(); pg.wait_for_timeout(3000)
    for mode, what in (("cut", "no connection"), ("missing", "the site answers 404"), ("sign-in", "a Wi-Fi network answers with its sign-in page")):
        Site.mode = mode
        for k in range(2):                                  # the second time shows whether the stored copy was replaced
            try:
                pg.reload(); pg.wait_for_timeout(2500); ok = works(pg)
            except Exception as e:
                ok = False; what += f" ({str(e).splitlines()[0][:80]})"
            check(ok, f"{what}: the app opens" + (" again" if k else ""))
    Site.mode = "up"; pg.reload(); pg.wait_for_timeout(2500)
    check(works(pg), "back online")
    Site.newer = True; pg.reload(); pg.wait_for_timeout(5000)
    offer = "() => [...document.querySelectorAll('button')].find(e => /^update$/i.test(e.textContent.trim()) && e.getClientRects().length)"
    check(pg.evaluate(f"!!({offer})()"), "a new version is offered")
    pg.evaluate(f"(({offer})() || {{ click() {{}} }}).click()"); pg.wait_for_timeout(6000)
    check(pg.evaluate("caches.keys()") == ["heat-recovery-9.9.9-test"] and works(pg), "it replaces the old one")
    check(not errs, f"no script errors {errs[:3]}")
    b.close()
print("\nAll offline checks pass" if not fails else f"\n{len(fails)} failed")
sys.exit(bool(fails))
