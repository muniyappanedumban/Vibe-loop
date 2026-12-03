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
API = re.compile(r"""\bapi(?:<[^>]*>)?\(\s*([`'"])(.+?)\1\s*(?:,\s*\{([^}]*)\})?""")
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
        for meth in r.methods: rs.append((meth, r.path, rx, tables, f"{r.endpoint.__module__}.{r.endpoint.__name__}"))
    return rs


def main():
    calls, rs = scan(), routes()
    from app import models as Mm
    tbl = {n: getattr(getattr(Mm, n), "__tablename__", n) for n in dir(Mm) if hasattr(getattr(Mm, n), "__tablename__")}
    rows, missing = [], 0
    for app, f, meth, path in calls:
        probe = path.replace("{p}", "x")
        hit = next((r for r in rs if (r[0] == meth or (meth == "ANY" and r[0] == "GET")) and r[2].match(probe)), None) \
            or (next((r for r in rs if r[2].match(probe)), None) if meth == "ANY" else None)
        if meth == "ANY" and not hit: continue   # a literal that isn't an API path (screen name, asset, URL fragment)
        if not hit: missing += 1
        rows.append({"app": app, "screen_file": f, "method": hit[0] if meth == "ANY" and hit else meth, "found_by": "literal" if meth == "ANY" else "call", "client_path": path, "route": hit[1] if hit else "UNMATCHED",
                     "handler": hit[4] if hit else "", "tables_lower_bound": " ".join(tbl.get(t, t) for t in hit[3]) if hit else ""})
    out = os.path.join(ROOT, "docs", "SCREEN_API_DB_MAPPING.csv")
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    used = {(r["method"], r["route"]) for r in rows}
    unused = sorted({(m, p) for m, p, *_ in rs if (m, p) not in used and not p.startswith(("/docs", "/openapi", "/redoc"))})
    print(f"{len(rows)} calls from {len({r['screen_file'] for r in rows})} screen files · {missing} UNMATCHED · "
          f"{len(rs)} route-methods, {len(unused)} not called by any screen (webhooks, public site, internal, or dead) → {os.path.relpath(out, ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
