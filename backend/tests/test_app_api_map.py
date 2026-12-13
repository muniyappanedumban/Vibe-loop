"""Every literal API call in the phone app (call('METHOD', '/path')), the admin panel and the web app (api('/path', { method })) has a server route
(vibeloop1's sweep, 30 Nov). A path piece that is a template (${...}) matches any one path segment. Calls whose whole action is a
template (`/messages/${id}/${action}`) need at least one route of that shape. PENDING lists calls whose server half lives on
another lane's unmerged branch: each must say whose, and the list may only shrink (a stale entry fails too).
Not scanned: landing/ (the public site; its contact form posts to its own server) and calls built from a variable path."""
import json, pathlib, re
from app.main import app

ROOT = pathlib.Path(__file__).resolve().parents[2]
PENDING = {
    # vibeloop4's Enterprise: its admin page came before its server (vl4-ent-1, in the next batch). The page says so and opens nothing until then.
    "POST /admin/ent/requests/X", "PUT /admin/ent/templates/X",
    # the Vibe Reach portal's 7 business routes have their server now (vibeloop8 campaign_wizard R114 port): no longer pending
}


def server():
    out = set()
    for p, v in app.openapi()["paths"].items(): out |= {(m.upper(), p) for m in v if m != "parameters"}
    for r in app.routes:
        if hasattr(r, "methods") and hasattr(r, "path"): out |= {(m, r.path) for m in r.methods}
    return [(m, re.compile("^" + re.sub(r"\\\{[^/]+\\\}", "[^/]+", re.escape(p)) + "$")) for m, p in out]


def shaped(meth: str, raw: str, srv) -> bool:
    """The last piece is chosen at run time: is there any route of this method and length whose fixed words are the same?"""
    if raw.count("${") > raw.count("}"): raw = raw[:raw.rfind("${")]
    want = [None if "${" in x else x for x in re.sub(r"\$\{[^}]*\}", "${}", raw).split("?")[0].strip("/").split("/")]
    for m, rx in srv:
        have = rx.pattern[1:-1].replace("[^/]+", "\0").strip("/").split("/")
        if m == meth and len(have) == len(want) and all(w is None or "\0" in h or h.replace("\\", "") == w for h, w in zip(have, want)): return True
    return False


def norm(path: str) -> str | None:
    if path.count("${") > path.count("}"): path = path[:path.rfind("${")]      # a nested template (`${q ? `?q=...` : ''}`) was cut by the scan: keep the part before it
    if re.search(r"/\$\{[^}]*\}\$\{|\$\{[^}]*\}$", path.split("?")[0]) and path.split("?")[0].rstrip("/").endswith("}") and path.split("?")[0].count("${") > 1:
        return None      # the action itself is a template: not readable
    p = re.sub(r"\$\{[^}]*\}", "X", path).split("?")[0]
    if "${" in path.split("?")[0] and re.search(r"[^/]X|X[^/]", p): return None      # a template glued to text (query built inline)
    return p.rstrip("/") or "/"


def calls():
    pat_m = re.compile(r"""\b(?:call|run)(?:<[^>]*>)?\(\s*['"](GET|POST|PUT|PATCH|DELETE)['"]\s*,\s*([`'"])(/[^`'"]*)\2""")
    pat_a = re.compile(r"""\bapi(?:<(?:[^<>]|<[^<>]*>)*>)?\(\s*([`'"])(/[^`'"]*)\1(?:\s*\+\s*was\([^()]*\))?\s*(?:,\s*\{\s*method:\s*['"]([A-Z]+)['"])?""")
    for f in (ROOT / "mobile" / "src").rglob("*.ts*"):
        text = f.read_text(); base = re.search(r"const base = `([^`]*)`", text) if "call(method, base + path" in text else None      # this screen's own run() adds it
        for m in pat_m.finditer(text): yield m.group(1), (base.group(1) if base and m.group(0).startswith("run") else "") + m.group(3), f
    for app_dir in ("admin", "web"):      # the admin panel and the web app share the api('/path', { method }) helper
        for f in (ROOT / app_dir / "src").rglob("*.ts*"):
            for m in pat_a.finditer(f.read_text()): yield (m.group(3) or "GET"), m.group(2), f


def test_every_app_and_admin_call_has_a_route():
    srv, bad, seen = server(), {}, 0
    for meth, raw, f in calls():
        p = norm(raw)
        if p is None or p.endswith("/X/X"):      # action chosen at run time
            if not shaped(meth, raw, srv): bad.setdefault(f"{meth} {raw}", str(f.relative_to(ROOT)))
            continue
        seen += 1
        if not any(m == meth and r.match(p) for m, r in srv): bad.setdefault(f"{meth} {p}", str(f.relative_to(ROOT)))
    assert seen > 500, seen      # the scan still finds the calls
    unknown = {k: v for k, v in bad.items() if k not in PENDING}
    assert not unknown, "calls with no server route:\n" + json.dumps(unknown, indent=1)
    stale = sorted(set(PENDING) - set(bad))
    assert not stale, f"PENDING entries now have a route (or no caller): remove them {stale}"


def test_the_scan_catches_a_missing_route():
    srv = server()
    assert not any(m == "GET" and r.match("/no/such/route") for m, r in srv)
    assert any(m == "GET" and r.match("/me/deletion") for m, r in srv)
    assert shaped("POST", "/admin/campaigns/${id}/${what}", srv) and not shaped("POST", "/no/such/${id}/${what}", srv)
