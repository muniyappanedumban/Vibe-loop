#!/usr/bin/env python3
"""EM-24-035 feature-by-feature test matrix for the user app and admin, generated (never hand-edited).

For every screen file in docs/SCREEN_API_DB_MAPPING.csv: the APIs it calls, how many of those a backend test exercises
(path match in backend/tests), and the UI checks that open it. App screens listed in mobile/src/navigation/routes.ts are opened
by the crawl (scripts/crawl-mobile.mjs) and the accessibility audit (scripts/a11y-app.mjs) on every run; admin pages are
type-checked and built in CI. Output: docs/registers/FEATURE_TEST_MATRIX.csv + a summary line.
  python3 scripts/gen_feature_test_matrix.py
"""
import csv, collections, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parent.parent
tests = "\n".join(p.read_text(errors="ignore") for p in (ROOT / "backend/tests").rglob("*.py"))
routes_ts = (ROOT / "mobile/src/navigation/routes.ts").read_text()
nav = set(re.findall(r"name: '([A-Za-z0-9]+)'", routes_ts))

def rx(route):
    # a path parameter is either a literal id or an f-string expression such as {c['id']} (which may contain quotes)
    parts = [r"(?:\{[^}]*\}|[^/\"'\s{}]+)" if p.startswith("{") else re.escape(p) for p in route.strip("/").split("/")]
    return re.compile("/" + "/".join(parts) + r"(?![\w-])")

# One route->test source of truth: vibeloop2's docs/registers/ROUTE_TEST_MAP.csv (#398, EM-25-023) when present; this
# script only adds the per-screen view on top. Until that file exists, a local matcher is the fallback.
ROUTE_MAP = ROOT / "docs/registers/ROUTE_TEST_MAP.csv"
mapped = {(r["method"], r["path"]): r["status"] == "tested" for r in csv.DictReader(open(ROUTE_MAP))} if ROUTE_MAP.exists() else None
seen = {}
def tested(route, method=None):
    if mapped is not None and (method, route) in mapped: return mapped[(method, route)]
    if route not in seen: seen[route] = bool(rx(route).search(tests))
    return seen[route]

by = collections.defaultdict(set); unmatched = 0
for r in csv.DictReader(open(ROOT / "docs/SCREEN_API_DB_MAPPING.csv")):
    if r["route"] == "UNMATCHED": unmatched += 1; continue   # the mapper couldn't resolve a dynamic client path; not countable
    if r["route"]: by[(r["app"], r["screen_file"])].add((r["method"], r["route"]))

rows = []
for (app, f), apis in sorted(by.items()):
    name = pathlib.Path(f).stem
    if not apis: continue
    t = sorted(a for a in apis if tested(a[1], a[0])); u = sorted(a for a in apis if not tested(a[1], a[0]))
    if app == "admin": ui = "admin build (CI)"
    elif name in nav: ui = "crawl + axe audit (all routes)"
    else: ui = "component (opened via its parent screen)"
    rows.append({"app": app, "screen_file": f, "apis": len(apis), "apis_tested": len(t), "coverage": f"{len(t) / len(apis):.0%}",
                 "ui_checks": ui, "untested_apis": " ".join(f"{m} {p}" for m, p in u)[:600]})

dst = ROOT / "docs/registers/FEATURE_TEST_MATRIX.csv"; dst.parent.mkdir(parents=True, exist_ok=True)
with dst.open("w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
tot = sum(r["apis"] for r in rows); ok = sum(r["apis_tested"] for r in rows)
full = sum(r["apis"] == r["apis_tested"] for r in rows)
print(f"[route source: {'ROUTE_TEST_MAP.csv' if mapped is not None else 'local matcher'}] {len(rows)} screens; {ok}/{tot} screen->API calls have a backend test ({ok / tot:.0%}); {full} screens fully covered; {unmatched} dynamic calls not resolvable -> {dst.relative_to(ROOT)}")
