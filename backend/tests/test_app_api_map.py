"""Every literal API call in the phone app (call('METHOD', '/path')), the admin panel and the web app (api('/path', { method })) has a server route
(vibeloop1's sweep, 30 Nov). A path piece that is a template (${...}) matches any one path segment. Calls whose whole action is a
template (`/messages/${id}/${action}`) can't be read statically and are skipped. PENDING lists calls whose server half lives on
another lane's unmerged branch: each must say whose, and the list may only shrink (a stale entry fails too).
Not scanned: landing/ (the public site; its contact form posts to its own server) and calls built from a variable path."""
import json, pathlib, re
from app.main import app

ROOT = pathlib.Path(__file__).resolve().parents[2]
SKIP_MAX = 38      # calls whose last piece is chosen at run time: the blind spot may not grow quietly (vibeloop5); 37 on bc6cc51e,
                   # +1 on purpose: DELETE /admin/prices/{code}/rules/{rid} (admin PriceParts.tsx; the route exists, two ids end the path)
PENDING = {
    "GET /posts/X/web-views": "site341 web/app view split (mobile Insights.tsx, failure is silent)",
    "POST /me/deactivate": "dendo-01 take-a-break (mobile shows it only when capabilities.deactivate is true)",
    "GET /admin/prices": "item 40 price book (WorkPricing.tsx)", "GET /admin/prices/versions": "item 40 price book",
    "PUT /admin/prices/X": "item 40 price book", "DELETE /admin/prices/X/draft": "item 40 price book",
    "POST /admin/prices/publish": "item 40 price book", "POST /admin/prices/rollback": "item 40 price book",
    **{k: "Vibe Reach ads portal (web/src), server half on the ads lane; NO_ADS in the first release" for k in (
        "GET /business/audiences", "POST /business/audiences", "DELETE /business/audiences/X", "GET /business/campaigns/templates",
        "GET /business/campaigns/X/versions", "GET /business/creatives", "POST /business/creatives/X/copy")},
}


def server():
    out = set()
    for p, v in app.openapi()["paths"].items(): out |= {(m.upper(), p) for m in v if m != "parameters"}
    for r in app.routes:
        if hasattr(r, "methods") and hasattr(r, "path"): out |= {(m, r.path) for m in r.methods}
    return [(m, re.compile("^" + re.sub(r"\\\{[^/]+\\\}", "[^/]+", re.escape(p)) + "$")) for m, p in out]


def norm(path: str) -> str | None:
    if path.count("${") > path.count("}"): path = path[:path.rfind("${")]      # a nested template (`${q ? `?q=...` : ''}`) was cut by the scan: keep the part before it
    if re.search(r"/\$\{[^}]*\}\$\{|\$\{[^}]*\}$", path.split("?")[0]) and path.split("?")[0].rstrip("/").endswith("}") and path.count("${") > 1:
        return None      # the action itself is a template: not readable
    p = re.sub(r"\$\{[^}]*\}", "X", path).split("?")[0]
    if "${" in path.split("?")[0] and re.search(r"[^/]X|X[^/]", p): return None      # a template glued to text (query built inline)
    return p.rstrip("/") or "/"


def calls():
    pat_m = re.compile(r"""\bcall(?:<[^>]*>)?\(\s*['"](GET|POST|PUT|PATCH|DELETE)['"]\s*,\s*([`'"])(/[^`'"]*)\2""")
    pat_a = re.compile(r"""\bapi(?:<(?:[^<>]|<[^<>]*>)*>)?\(\s*([`'"])(/[^`'"]*)\1\s*(?:,\s*\{\s*method:\s*['"]([A-Z]+)['"])?""")
    for f in (ROOT / "mobile" / "src").rglob("*.ts*"):
        for m in pat_m.finditer(f.read_text()): yield m.group(1), m.group(3), f
    for app_dir in ("admin", "web"):      # the admin panel and the web app share the api('/path', { method }) helper
        for f in (ROOT / app_dir / "src").rglob("*.ts*"):
            for m in pat_a.finditer(f.read_text()): yield (m.group(3) or "GET"), m.group(2), f


def test_every_app_and_admin_call_has_a_route():
    srv, bad, seen, skipped = server(), {}, 0, 0
    for meth, raw, f in calls():
        p = norm(raw)
        if p is None or p.endswith("/X/X"): skipped += 1; continue      # action chosen at run time
        seen += 1
        if not any(m == meth and r.match(p) for m, r in srv): bad.setdefault(f"{meth} {p}", str(f.relative_to(ROOT)))
    assert seen > 500, seen      # the scan still finds the calls
    assert skipped <= SKIP_MAX, f"{skipped} calls can't be read statically (limit {SKIP_MAX}): name the new one's routes, or raise the limit on purpose"
    unknown = {k: v for k, v in bad.items() if k not in PENDING}
    assert not unknown, "calls with no server route:\n" + json.dumps(unknown, indent=1)
    stale = sorted(set(PENDING) - set(bad))
    assert not stale, f"PENDING entries now have a route (or no caller): remove them {stale}"


def test_the_scan_catches_a_missing_route():
    srv = server()
    assert not any(m == "GET" and r.match("/no/such/route") for m, r in srv)
    assert any(m == "GET" and r.match("/me/deletion") for m, r in srv)
