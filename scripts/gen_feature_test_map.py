#!/usr/bin/env python3
"""EM-25-023: generate the feature → acceptance-test traceability map from the code.
Writes docs/registers/FEATURE_TEST_MAP.csv (one row per server switch) and docs/registers/ROUTE_TEST_MAP.csv (one row
per API route). Re-run after changes:  backend/.venv/bin/python scripts/gen_feature_test_map.py

How (mention-based, so it is a lower bound, not proof of behaviour coverage):
- switches: every key in config_resolver.BASE["features"] after the app is imported (modules add their own keys);
  a test covers a switch when its source quotes the key ("key" or 'key').
- routes: every FastAPI route; a test covers a route when its source has a call whose literal path matches the route
  pattern ({param} matches one path segment, f-string {x} parts count as a segment).
No DB connection is made. Rows with no test are status=untested so they can be picked up."""
import csv, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://x@127.0.0.1:1/none")
TESTS = os.path.join(ROOT, "backend", "tests")
CALL = re.compile(r"""\.(get|post|put|patch|delete)\(\s*f?(['"])(/(?:\{[^}]*\}|(?!\2)[^{])*)\2""")  # f-string {x['id']} kept whole


def load_tests():
    out = {}
    for f in sorted(os.listdir(TESTS)):
        if f.startswith("test_") and f.endswith(".py"): out[f] = open(os.path.join(TESTS, f), encoding="utf-8").read()
    return out


def seg_re(route: str):
    parts = [("[^/]+" if re.fullmatch(r"\{[^}]+\}", s) else re.escape(s)) for s in route.strip("/").split("/")]
    return re.compile("^/" + "/".join(parts) + "$")


def walk(routes, prefix=""):
    """Yield (path, route) for every APIRoute, following included routers (newer FastAPI keeps them nested)."""
    from fastapi.routing import APIRoute
    for r in routes:
        if isinstance(r, APIRoute): yield prefix + r.path, r
        elif hasattr(r, "original_router"):
            yield from walk(r.original_router.routes, prefix + (getattr(r.include_context, "prefix", "") or ""))


def main():
    from app import main as _m  # noqa: F401  (imports every module so their switches register)
    from app.config_resolver import BASE
    tests = load_tests()
    calls = {f: [(m.upper(), re.sub(r"\{[^}]*\}", "x", p.split("?")[0])) for m, _, p in CALL.findall(src)] for f, src in tests.items()}
    reg = os.path.join(ROOT, "docs", "registers"); os.makedirs(reg, exist_ok=True)

    feats = BASE["features"]; frows = []
    for k in sorted(feats):
        hit = [f for f, src in tests.items() if f'"{k}"' in src or f"'{k}'" in src]
        frows.append({"switch": k, "default": "on" if feats[k] else "off", "status": "tested" if hit else "untested", "tests": " ".join(hit)})
    with open(os.path.join(reg, "FEATURE_TEST_MAP.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, ["switch", "default", "status", "tests"]); w.writeheader(); w.writerows(frows)

    rrows = []
    seen = set()
    for path, r in walk(_m.app.routes):
        rx = seg_re(path)
        for meth in sorted(r.methods - {"HEAD", "OPTIONS"}):
            if (meth, path) in seen: continue
            seen.add((meth, path))
            hit = sorted({f for f, cs in calls.items() for m, p in cs if m == meth and rx.match(p)})
            rrows.append({"method": meth, "path": path, "module": r.endpoint.__module__.replace("app.", ""), "status": "tested" if hit else "untested", "tests": " ".join(hit)})
    rrows.sort(key=lambda x: (x["module"], x["path"], x["method"]))
    with open(os.path.join(reg, "ROUTE_TEST_MAP.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, ["method", "path", "module", "status", "tests"]); w.writeheader(); w.writerows(rrows)

    ft = sum(r["status"] == "tested" for r in frows); rt = sum(r["status"] == "tested" for r in rrows)
    print(f"switches: {ft}/{len(frows)} mentioned by a test; routes: {rt}/{len(rrows)} called by a test")


if __name__ == "__main__": main()
