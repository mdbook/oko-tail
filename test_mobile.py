"""Phone and desktop layout of the live page in headless Chromium: the queued-message card, the copy button on a
tool well, the header and the floating "jump to latest" pill. Skips without playwright.
    python -m pytest test_mobile.py --shots DIR    (also saves a screenshot per viewport into DIR)"""
import http.server
import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time

import pytest

ROOT = Path(__file__).resolve().parent
SID = "20261206_120000_ab12cd"
TITLE = "[DM from worker-bot@chat.example (worker)] please rotate the build cache"
ANSI_OUT = "\x1b[32m12 passed\x1b[0m in 0.41s\r\n\x1b[1;33mwarning\x1b[0m: 1 deprecation\r\n"
REPR_OUT = "b'\\x1b[33mcache stale\\x1b[0m\\r\\nrebuilt 3 layers\\r\\n'"   # a repr'd bytes string, escapes as text
QUEUED = "and after that, check whether the nightly job still pins the old image tag"


def call(name, args):
    return json.dumps([{"function": {"name": name, "arguments": json.dumps(args)}}])


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); n = s.getsockname()[1]; s.close(); return n


@pytest.fixture(scope="module")
def site():
    pytest.importorskip("playwright.sync_api")
    d = tempfile.mkdtemp(); db = os.path.join(d, "s.db")
    con = sqlite3.connect(db)
    con.execute("create table messages (id integer primary key, session_id, role, timestamp, content, tool_calls, tool_name, "
                "reasoning, active default 1, _compressed_summary default 0, display_kind, api_content, platform_message_id)")
    con.execute("create table sessions (id primary key, source, title, started_at, last_activity_at)")
    # a minted id, not the newest session (the default): the header names it by its long title
    con.execute("insert into sessions values (?,'zulip',?,0,50)", (SID, TITLE))
    con.execute("insert into sessions values ('main','cli','default',0,100)")
    t = time.time() - 600
    rows = [("user", t, "run the tests and rebuild the cache", None, None),
            ("assistant", t + 1, "", call("terminal", {"command": "pytest -q tests/"}), None),
            ("tool", t + 3, json.dumps({"output": ANSI_OUT, "exit_code": 0}), None, "terminal"),
            ("assistant", t + 4, "", call("terminal", {"command": "python3 -c 'print(build())'"}), None),
            ("tool", t + 6, json.dumps({"output": REPR_OUT, "exit_code": 0}), None, "terminal"),
            ("assistant", t + 7, "Tests pass and the cache is rebuilt.\n\n```bash\ndocker image prune -f\n```", None, None)]
    con.executemany("insert into messages (session_id, role, timestamp, content, tool_calls, tool_name) values (?,?,?,?,?,?)",
                    [(SID,) + r for r in rows] + [("main", "user", t + 9, "hello", None, None)])
    con.commit(); con.close()

    class Gateway(http.server.BaseHTTPRequestHandler):   # just enough for the page to read the agent as online
        def log_message(self, *a): pass
        def do_GET(self):
            b = json.dumps({"status": "ok", "data": []}).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    gw = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Gateway)
    threading.Thread(target=gw.serve_forever, daemon=True).start()
    port = free_port()
    srv = subprocess.Popen([sys.executable, str(ROOT / "oko-tail.py"), "--serve", str(port), "--db", db, "--session", "main",
                            "--gateway", f"http://127.0.0.1:{gw.server_address[1]}", "--env", os.devnull],
                           stderr=subprocess.DEVNULL, env={**os.environ, "HERMES_HOME": d,
                                                          "OKO_TAIL_APP_URL": "https://hermes.example.com/"})
    url = f"http://127.0.0.1:{port}/?session={SID}"
    for _ in range(50):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.2).close(); break
        except OSError:
            time.sleep(0.1)
    yield url
    srv.terminate(); srv.wait(5); gw.shutdown()


def box(page, sel):
    return page.evaluate("s=>[...document.querySelectorAll(s)].map(e=>{const r=e.getBoundingClientRect();"
                         "return {l:r.left,t:r.top,r:r.right,b:r.bottom}})", sel)


def overlaps(a, b):
    return a["l"] < b["r"] - 1 and b["l"] < a["r"] - 1 and a["t"] < b["b"] - 1 and b["t"] < a["b"] - 1


@pytest.mark.parametrize("width,height", [(390, 844), (1440, 900)])
def test_app_link(site, request, width, height):
    from playwright.sync_api import sync_playwright
    shots = request.config.getoption("--shots")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": height})
        page.goto(site)
        page.wait_for_selector("#sessname")
        if width < 700:
            assert page.is_hidden("#app")
            page.click("#overflow")
        link = page.get_by_role("link", name="Open in Hermes", exact=True)
        assert link.is_visible()
        assert link.get_attribute("href") == "https://hermes.example.com/"
        assert link.get_attribute("target") == "_blank"
        assert link.get_attribute("rel") == "noopener noreferrer"
        assert page.locator("#stats + #app + #browse").count() == 1
        icons = box(page, "#app,#browse,#share,#find,#theme")
        assert len(icons) == 5
        assert abs(icons[0]["t"] - icons[1]["t"]) < 1, icons
        if width < 700:
            stats = box(page, "#stats")[0]
            assert all(rect["t"] >= stats["b"] for rect in icons), icons
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        for rect in box(page, "#actions a,#actions button"):
            assert 0 <= rect["l"] < rect["r"] <= width
        if shots:
            os.makedirs(shots, exist_ok=True)
            page.screenshot(path=os.path.join(shots, f"build-app-{width}x{height}.png"), animations="disabled")
        # The same view with unset config must not build a link at all.
        page.evaluate("""async()=>{
            const {mount}=await import('./view.js');
            const cfg=JSON.parse(document.getElementById('cfg').textContent);
            delete cfg.app_url;
            window.appLinkView=mount(document.body.appendChild(document.createElement('div')),{cfg});
        }""")
        assert page.evaluate("!document.body.lastElementChild.shadowRoot.getElementById('app')")
        page.evaluate("appLinkView.destroy()")
        browser.close()


@pytest.mark.parametrize("width,height", [(390, 844), (1440, 900)])
def test_layout(site, request, width, height):
    from playwright.sync_api import sync_playwright
    shots = request.config.getoption("--shots")
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": width, "height": height})
        errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))

        def inject(route):   # the view is a module: expose an evaluator inside mount() to drive its state
            body = route.fetch().text()
            route.fulfill(body=body.replace("\nreturn {seek,", "\nglobalThis.__oko=c=>eval(c);\nreturn {seek,"),
                          content_type="text/javascript")
        pg.route("**/view.js", inject)
        pg.goto(site); pg.wait_for_selector(".term .out"); pg.wait_for_timeout(600)
        ev = lambda js: pg.evaluate("c=>__oko(c)", js)
        # a turn running a tool, with one message queued behind it (the "next" card and its actions)
        ev("handle({rows:[],gateway:true,waiting:true,phase:'tool:terminal',since_ts:Date.now()/1000-75,since:'12:00',"
           "live:{run_id:'r',status:'running',started:Date.now()/1000-75,stage:'tool',tool:'terminal',stage_ts:Date.now()/1000-75,"
           "text:'',tools:1}})")
        ev(f"queue=[{{text:{json.dumps(QUEUED)}}}];renderQ()")
        ev("scrollToY(0);showJump()"); pg.wait_for_timeout(500)
        if shots:
            os.makedirs(shots, exist_ok=True)
            pg.screenshot(path=os.path.join(shots, f"{width}x{height}.png"), animations="disabled")
            ev("scrollToY(SC.scrollHeight)"); pg.wait_for_timeout(300)
            pg.screenshot(path=os.path.join(shots, f"{width}x{height}-end.png"), animations="disabled")
            pg.click("#sess"); pg.wait_for_timeout(300)                                   # the session picker open
            pg.screenshot(path=os.path.join(shots, f"{width}x{height}-sessions.png"), animations="disabled")
            pg.keyboard.press("Escape")
            if pg.is_visible("#overflow"):                                                # the phone's action menu open
                pg.click("#overflow"); pg.wait_for_timeout(300)
                pg.screenshot(path=os.path.join(shots, f"{width}x{height}-menu.png"), animations="disabled")
                pg.click("#overflow")
        ev("scrollToY(0)"); pg.wait_for_timeout(200)

        # nothing scrolls sideways
        assert pg.evaluate("document.documentElement.scrollWidth") <= width, "horizontal overflow"
        # the queued card: every action on one row, and the card no taller than that row plus its padding
        card = box(pg, "#queue .qi")[0]; btns = box(pg, "#queue .qi .qb")
        assert len(btns) == 4, btns
        assert max(x["t"] for x in btns) - min(x["t"] for x in btns) < 2, ("actions wrap", btns)
        rows = 1 if width > 700 else 2   # a phone puts the preview on its own line above the actions
        assert card["b"] - card["t"] <= rows * 48 + 16, ("card taller than its content", card)
        assert all(x["r"] <= card["r"] + 0.5 for x in btns)
        # the copy button sits in the well's corner, clear of the command, the divider and the output
        for i in range(len(box(pg, ".term"))):
            term = box(pg, ".term")[i]
            cp = pg.evaluate("i=>{const t=document.querySelectorAll('.term')[i],c=t.querySelector(':scope>.cp');"
                             "if(!c)return null;const r=c.getBoundingClientRect();return {l:r.left,t:r.top,r:r.right,b:r.bottom}}", i)
            if not cp:
                continue
            assert cp["r"] <= term["r"] + 0.5 and cp["t"] >= term["t"] - 0.5, (cp, term)
            texts = pg.evaluate("i=>{const t=document.querySelectorAll('.term')[i],o=[];"
                                "for(const n of t.querySelectorAll('pre,.out')){const r=n.getBoundingClientRect();"
                                "if(n.matches('.out'))o.push({l:r.left,t:r.top-1,r:r.right,b:r.top+1});"   # the divider line
                                "else{const g=document.createRange();g.selectNodeContents(n);"
                                "for(const x of g.getClientRects())o.push({l:x.left,t:x.top,r:x.right,b:x.bottom})}}return o}", i)
            hits = [x for x in texts if overlaps(cp, x)]
            assert not hits, ("copy button overlaps text or the divider", i, cp, hits)
        # tool output never shows escape codes, real or escaped
        out = pg.evaluate("[...document.querySelectorAll('.term .out')].map(e=>e.textContent).join('\\n')")
        assert "12 passed" in out and "rebuilt 3 layers" in out
        for bad in ("\x1b", "[32m", "[0m", "\\x1b", "\\r\\n"):
            assert bad not in out, (bad, out)
        # the header: the status reads in full, and the bar holds one row
        st = pg.evaluate("(()=>{const s=document.getElementById('state');return [s.scrollWidth,s.clientWidth,s.textContent]})()")
        assert st[2].startswith("running terminal") and st[0] <= st[1] + 1, st
        assert pg.evaluate("document.querySelector('header').scrollWidth") <= width
        assert pg.evaluate("document.getElementById('sessname').textContent") == TITLE
        pg.click("#sess"); pg.wait_for_timeout(300)                        # the open picker leaves the status readable
        assert box(pg, "#sesslist")[0]["t"] >= box(pg, "#state")[0]["b"] - 1
        pg.keyboard.press("Escape")
        # the "jump to latest" pill clears the queued card and the composer
        jump = box(pg, "#jump")[0]
        for sel in ("#queue .qi", "#compose .box"):
            for x in box(pg, sel):
                assert not overlaps(jump, x), ("jump pill overlaps", sel, jump, x)
        assert not errs, errs
        b.close()


@pytest.mark.parametrize("width,height", [(390, 844), (1440, 900)])
def test_login_expired(site, request, width, height):
    """A login proxy whose session lapsed answers Stop with a bare 401: one banner with Reload, not "HTTP 401"."""
    from playwright.sync_api import sync_playwright
    shots = request.config.getoption("--shots")
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": width, "height": height})
        errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))

        def inject(route):
            body = route.fetch().text()
            route.fulfill(body=body.replace("\nreturn {seek,", "\nglobalThis.__oko=c=>eval(c);\nreturn {seek,"),
                          content_type="text/javascript")
        pg.route("**/view.js", inject)
        for path in ("**/stop", "**/cmd"):   # the proxy in front: 401, empty body, whatever was asked
            pg.route(path, lambda route: route.fulfill(status=401, body=""))
        pg.goto(site); pg.wait_for_selector(".term .out"); pg.wait_for_timeout(600)
        ev = lambda js: pg.evaluate("c=>__oko(c)", js)
        ev("handle({rows:[],gateway:true,waiting:true,phase:'tool:terminal',since_ts:Date.now()/1000-75,since:'12:00',"
           "live:{run_id:'r',status:'running',started:Date.now()/1000-75,stage:'tool',tool:'terminal',stage_ts:Date.now()/1000-75,"
           "text:'',tools:1}})")
        assert pg.is_hidden("#gone")
        ev("tryStop()"); pg.wait_for_selector("#gone", state="visible"); pg.wait_for_timeout(400)
        assert pg.inner_text("#gone .qk") == "Your login expired. Reload to sign in again."
        assert pg.is_visible("#reload") and "401" not in pg.inner_text("#cnotes")
        assert pg.evaluate("document.documentElement.scrollWidth") <= width, "horizontal overflow"
        gone, box_ = box(pg, "#gone")[0], box(pg, "#compose .box")[0]
        assert gone["b"] <= box_["t"] + 0.5 and gone["r"] <= width, (gone, box_)
        if shots:
            os.makedirs(shots, exist_ok=True)
            ev("scrollToY(SC.scrollHeight)"); pg.wait_for_timeout(300)
            pg.screenshot(path=os.path.join(shots, f"{width}x{height}-login-expired.png"), animations="disabled")
        assert not errs, errs
        b.close()


@pytest.fixture(scope="module")
def login_elsewhere():
    """A sign-in page on another origin that sends no CORS headers, as an SSO login usually is."""
    class Login(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_GET(self):
            b = b"<!doctype html><title>Sign in</title><form>sign in</form>"
            self.send_response(200); self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Login)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/login"
    srv.shutdown()


@pytest.mark.parametrize("width,height", [(390, 844), (1440, 900)])
@pytest.mark.parametrize("session", ["*", SID])
def test_login_redirect_elsewhere(site, login_elsewhere, request, session, width, height):
    """The login lapses and redirects the stream and every read to its own origin (no CORS): the banner shows,
    in the all-sessions view too, without the composer appearing there."""
    from playwright.sync_api import sync_playwright
    shots = request.config.getoption("--shots")
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": width, "height": height})
        errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        hits = []

        def away(route):   # a real 302 to the other origin; the browser follows it (or not) itself
            hits.append(route.request.url)
            route.fulfill(status=302, headers={"Location": login_elsewhere}, body="")
        for path in ("**/events?*", "**/rows?*", "**/queue?*"):
            pg.route(path, away)
        # the page itself still loads (cached, or the proxy lets static files through); its stream and reads don't
        pg.goto(site.replace(SID, session))
        pg.wait_for_selector("#gone", state="visible", timeout=15000); pg.wait_for_timeout(400)
        assert hits, "no request reached the redirect"
        assert pg.inner_text("#gone .qk") == "Your login expired. Reload to sign in again."
        assert pg.is_visible("#reload"), "Reload button hidden"
        g = box(pg, "#gone")[0]
        assert 0 <= g["l"] and g["r"] <= width and g["b"] <= height and g["t"] >= 0, g
        assert pg.evaluate("document.documentElement.scrollWidth") <= width, "horizontal overflow"
        if session == "*":
            assert pg.is_hidden("#compose"), "the composer showed up for every session"
        else:
            assert g["b"] <= box(pg, "#compose .box")[0]["t"] + 0.5
        if shots:
            os.makedirs(shots, exist_ok=True)
            name = "all-sessions" if session == "*" else "session"
            pg.screenshot(path=os.path.join(shots, f"{width}x{height}-login-expired-{name}.png"), animations="disabled")
        assert not errs, errs
        b.close()
