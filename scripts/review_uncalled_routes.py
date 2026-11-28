#!/usr/bin/env python3
"""EM-23-010 unused-routes review. Input: docs/registers/UNCALLED_ROUTES.csv (vibeloop2, routes no screen calls).
For every route still waiting for a screen, records whether any backend test exercises it, and gives a verdict:
  keep-tested   - has a test; it stays until its screen lands
  needs-test    - no screen and no test: add a test or remove it before release (the real dead-code candidates)
Output: docs/registers/UNCALLED_ROUTES_REVIEW.csv.  Run: python3 scripts/review_uncalled_routes.py [uncalled.csv]
"""
import csv, pathlib, re, sys
src = sys.argv[1] if len(sys.argv) > 1 else "docs/registers/UNCALLED_ROUTES.csv"
tests = "\n".join(p.read_text(errors="ignore") for p in pathlib.Path("backend/tests").rglob("*.py"))
def rx(route):
    parts = [r"(?:\{[^}]*\}|[^/\"'\s{}]+)" if p.startswith("{") else re.escape(p) for p in route.strip("/").split("/")]   # id or f-string expr
    return re.compile("/" + "/".join(parts) + r"(?![\w-])")
out = []
for r in csv.DictReader(open(src)):
    if not r["classification"].startswith("pending-"): continue
    t = bool(rx(r["route"]).search(tests))
    out.append({**r, "tested": "yes" if t else "no", "verdict": "keep-tested" if t else "needs-test"})
dst = pathlib.Path("docs/registers/UNCALLED_ROUTES_REVIEW.csv")
with dst.open("w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["method", "route", "handler", "classification", "tested", "verdict"]); w.writeheader(); w.writerows(out)
n = sum(o["verdict"] == "needs-test" for o in out)
print(f"{len(out)} pending routes reviewed: {len(out)-n} keep-tested, {n} needs-test -> {dst}")
