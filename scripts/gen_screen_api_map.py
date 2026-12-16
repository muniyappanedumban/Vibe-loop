#!/usr/bin/env python3
"""Generate docs/SCREEN_API_DB_MAPPING.csv from the code (vlq #196): every app/admin screen file → the API calls it makes →
the backend route that answers → the tables that route touches. Re-run after changes:  python3 scripts/gen_screen_api_map.py

How: (1) scan mobile/src and admin/src for call('METHOD', '/path'), api('/path', {method}), useApi('/path') — template
`${x}` parts become {param}; (2) load the FastAPI app, match each call to a route by method + path pattern; (3) for each
route handler, the tables are the SQLAlchemy models referenced as M.<Model> in its source (plus helpers it calls in the same
module are NOT followed — so "tables" is a lower bound, marked as such). Unmatched calls are reported (likely dead calls or
dynamic paths). Read-only; needs the backend venv (imports the app; no DB connection is made)."""
import csv, inspect, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CALL = re.compile(r"""call(?:<[^>]*>)?\(\s*['"](GET|POST|PUT|PATCH|DELETE)['"]\s*,\s*([`'"])(.+?)\2""")
API = re.compile(r"""\bapi(?:<[^>]*>)?\(\s*([`'"])(.+?)\1(?:\s*\+\s*[^,;]{1,60}?)?\s*(?:,\s*\{([^}]*)\})?""")
USEAPI = re.compile(r"""useApi(?:<[^>]*>)?\(\s*([`'"])(.+?)\1""")
# Any string/template literal that looks like an API path (wrappers such as useLoad('/me/x'), ternaries, helper args).
# Kept only if it matches a real route — navigation names and asset paths don't — and reported with method "ANY".
LITERAL = re.compile(r"""([`'"])(/(?:[a-z0-9_-]+|\$\{[^}`]*\})(?:/(?:[A-Za-z0-9_.-]+|\$\{[^}`]*\}))*)(?:\?[^`'"]*)?\1""")
METHOD_IN = re.compile(r"""method:\s*['"](GET|POST|PUT|PATCH|DELETE)['"]""")


def _untemplate(path: str) -> str:
    """Replace each ${...} (braces may nest) with {p}."""
    out, i = [], 0
    while i < len(path):
        if path.startswith("${", i):
            depth, j = 1, i + 2
            while j < len(path) and depth:
                depth += {"{": 1, "}": -1}.get(path[j], 0); j += 1
            out.append("{p}"); i = j
        else: out.append(path[i]); i += 1
    return "".join(out)


def norm(path: str) -> str:
    p = _untemplate(path).split("?")[0]
    if p.endswith("{p}") and not p.endswith("/{p}"): p = p[:-3]   # "/list${qs}" = a query string, not a path part
    p = re.sub(r"\{p\}[^/]*", "{p}", p)
    return p.rstrip("/") or "/"


def scan():
    out = []
    for app, base in (("mobile", "mobile/src"), ("admin", "admin/src")):
        for dp, _, fs in os.walk(os.path.join(ROOT, base)):
            for f in fs:
                if not f.endswith((".ts", ".tsx")) or ".test." in f: continue
                rel = os.path.relpath(os.path.join(dp, f), ROOT); src = open(os.path.join(dp, f), encoding="utf-8").read()
                for m in CALL.finditer(src): out.append((app, rel, m.group(1), norm(m.group(3))))
                for m in API.finditer(src):
                    mm = METHOD_IN.search(m.group(3) or ""); out.append((app, rel, mm.group(1) if mm else "GET", norm(m.group(2))))
                for m in USEAPI.finditer(src): out.append((app, rel, "GET", norm(m.group(2))))
                for m in LITERAL.finditer(src): out.append((app, rel, "ANY", norm(m.group(2))))   # paths handed to wrappers (useLoad, helpers, ternaries)
    direct = {(a, f, p) for a, f, mth, p in out if mth != "ANY"}
    return sorted(set(c for c in out if c[3].startswith("/") and not (c[2] == "ANY" and (c[0], c[1], c[3]) in direct)))


def routes():
    sys.path.insert(0, os.path.join(ROOT, "backend")); os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://localhost/none")
    from app.main import app
    from fastapi.routing import APIRoute
    rs, flat = [], []
    def expand(items):   # FastAPI ≥0.16x keeps included routers lazily (and nested): expand to effective routes
        for r in items:
            if isinstance(r, APIRoute) or (getattr(r, "endpoint", None) and getattr(r, "methods", None) and getattr(r, "path", None) is not None): flat.append(r)
            elif hasattr(r, "effective_candidates"): expand(r.effective_candidates())
    expand(app.routes)
    for r in flat:
        rx = re.compile("^" + re.sub(r"\{[^}]+\}", "[^/]+", r.path.rstrip("/") or "/") + "$")
        try: src = inspect.getsource(r.endpoint)
        except (OSError, TypeError): src = ""
        tables = sorted(set(re.findall(r"\bM\.([A-Z]\w+)", src)))
        who = " ".join(sorted({d.strip() for d in re.findall(r"Depends\(([\w.]+(?:\([^()]*\))?)\)", src)} - {"get_db"}))
        for meth in r.methods: rs.append((meth, r.path, rx, tables, f"{r.endpoint.__module__}.{r.endpoint.__name__}", who))
    return rs


def screens() -> tuple[dict, dict]:
    """(file → the screens it holds, screen → its switches). A screen is a registered route name the file exports."""
    rd = lambda p: open(os.path.join(ROOT, p), encoding="utf-8").read()
    names = {r["route"] for r in csv.DictReader(open(os.path.join(ROOT, "docs", "registers", "NAVIGATION_REGISTRY.csv"), encoding="utf-8"))}
    held = {}
    for dp, _, fs in os.walk(os.path.join(ROOT, "mobile", "src")):
        for f in fs:
            if f.endswith(".tsx"):
                p = os.path.relpath(os.path.join(dp, f), ROOT); held[p] = sorted(set(re.findall(r"export (?:default )?(?:function|const) ([A-Z]\w+)", rd(p))) & names)
    sw = {}
    for k, v in re.findall(r"\b([A-Z]\w+): ('[^']+'|\[[^\]]*\])", rd("mobile/src/lib/sectionSwitches.ts")): sw.setdefault(k, set()).update(re.findall(r"'([^']+)'", v))
    return held, sw


def tested(rs) -> dict:
    """route → backend test files that name its path (a lead, not a proof of every case)."""
    by, out = {}, {}
    for p in {r[1] for r in rs}: by.setdefault(p.split("/")[1] if p.count("/") else "", []).append((p, re.compile("^" + re.sub(r"\\{[^}]+\\}", "[^/]+", re.escape(p.rstrip("/") or "/")) + "$")))
    base = os.path.join(ROOT, "backend", "tests")
    for f in sorted(os.listdir(base)):
        if not (f.startswith("test_") and f.endswith(".py")): continue
        for u in set(re.findall(r"""["'](/[A-Za-z0-9][^"'\s]*)""", open(os.path.join(base, f), encoding="utf-8").read())):
            u = re.sub(r"\{[^{}]*\}?", "x", u.split("?")[0]).rstrip("/")
            for p, rx in by.get(u.split("/")[1] if u.count("/") else "", []):
                if rx.match(u): out.setdefault(p, set()).add(f)
    return out


def choices(rs, meth, path) -> list:
    """The last part is chosen at run time (`/meetings/${id}/${what}`): what the server offers there."""
    seg = path.split("/"); out = set()
    for r in rs:
        q = r[1].rstrip("/").split("/")
        if r[0] == meth and len(q) == len(seg) and all(a == b or "{p}" in a or b.startswith("{") for a, b in zip(seg, q)): out.add(r[1])
    return sorted(out)


def main():
    calls, rs = scan(), routes(); held, switch = screens(); tests = tested(rs)
    from app import models as Mm
    tbl = {n: getattr(getattr(Mm, n), "__tablename__", n) for n in dir(Mm) if hasattr(getattr(Mm, n), "__tablename__")}
    rows, missing = [], 0
    for app, f, meth, path in calls:
        probe = path.replace("{p}", "x")
        hit = next((r for r in rs if (r[0] == meth or (meth == "ANY" and r[0] == "GET")) and r[2].match(probe)), None) \
            or (next((r for r in rs if r[2].match(probe)), None) if meth == "ANY" else None)
        if meth == "ANY" and not hit: continue   # a literal that isn't an API path (screen name, asset, URL fragment)
        many = [] if hit or "{p}" not in path else choices(rs, meth, path)
        if not hit and not many: missing += 1
        here = held.get(f, [])
        rows.append({"app": app, "screen_file": f, "method": hit[0] if meth == "ANY" and hit else meth, "found_by": "literal" if meth == "ANY" else "call", "client_path": path, "route": hit[1] if hit else "one of: " + " ".join(many) if many else "UNMATCHED",
                     "handler": hit[4] if hit else "", "tables_lower_bound": " ".join(tbl.get(t, t) for t in hit[3]) if hit else "",
                     "screens": " ".join(here), "switches": " ".join(sorted({x for n in here for x in switch.get(n, ())})), "permission": hit[5] if hit else "",
                     "backend_tests": " ".join(sorted(set().union(*[tests.get(p, set()) for p in ([hit[1]] if hit else many)]))[:4]) if hit or many else ""})
    out = os.path.join(ROOT, "docs", "SCREEN_API_DB_MAPPING.csv")
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    used = {(r["method"], p) for r in rows for p in r["route"].removeprefix("one of: ").split(" ")}
    unused = sorted({(m, p) for m, p, *_ in rs if (m, p) not in used and not p.startswith(("/docs", "/openapi", "/redoc"))})
    print(f"{len(rows)} calls from {len({r['screen_file'] for r in rows})} screen files · {missing} UNMATCHED · "
          f"{len(rs)} route-methods, {len(unused)} not called by any screen (webhooks, public site, internal, or dead) → {os.path.relpath(out, ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
