#!/usr/bin/env python3
"""Duplicate screens and APIs report (EM-23-005 / EM-23-006). Generated from code; re-run any time:
  backend/.venv/bin/python scripts/find_duplicates.py      → docs/registers/DUPLICATES_REPORT.md, exit 1 if hard duplicates exist

API (hard): the same METHOD + path registered more than once (the later one is unreachable — FastAPI serves the first).
API (soft): paths that differ only by a trailing slash, letter case, or parameter name (e.g. /x/{id} vs /x/{uid}).
Screens (hard): the same exported screen/page component name defined in more than one file.
Screens (soft): two navigator registrations with the same route name.
"""
import os, re, sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend")); os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://localhost/none")


def routes():
    from app.main import app
    from fastapi.routing import APIRoute
    out = []
    def expand(items):
        for r in items:
            if isinstance(r, APIRoute) or (getattr(r, "endpoint", None) and getattr(r, "methods", None) and getattr(r, "path", None) is not None):
                for m in r.methods: out.append((m, r.path, f"{r.endpoint.__module__}.{r.endpoint.__name__}"))
            elif hasattr(r, "effective_candidates"): expand(r.effective_candidates())
    expand(app.routes)
    return out


def screens():
    comp = defaultdict(set); names = defaultdict(set)
    exp = re.compile(r"export\s+(?:default\s+)?function\s+([A-Z]\w*(?:Screen|Page))\b|export\s+const\s+([A-Z]\w*(?:Screen|Page))\s*=")
    nav = re.compile(r"<\w+\.Screen\s+name=['\"]([^'\"]+)['\"]")
    for base in ("mobile/src", "admin/src"):
        for dp, _, fs in os.walk(os.path.join(ROOT, base)):
            if "node_modules" in dp: continue
            for f in fs:
                if not f.endswith((".tsx", ".ts")): continue
                p = os.path.join(dp, f); rel = os.path.relpath(p, ROOT); src = open(p, encoding="utf-8").read()
                for m in exp.finditer(src): comp[(base.split("/")[0], m.group(1) or m.group(2))].add(rel)
                for m in nav.finditer(src): names[(base.split("/")[0], m.group(1))].add(rel)
    return comp, names


def main():
    rs = routes(); seen = defaultdict(list)
    for m, p, h in rs: seen[(m, p)].append(h)
    hard_api = {k: v for k, v in seen.items() if len(v) > 1}
    norm = defaultdict(set)
    for (m, p) in seen: norm[(m, re.sub(r"\{[^}]+\}", "{}", p.rstrip("/").lower()) or "/")].add(p)
    soft_api = {k: sorted(v) for k, v in norm.items() if len(v) > 1}
    comp, names = screens()
    hard_scr = {k: sorted(v) for k, v in comp.items() if len(v) > 1}
    soft_scr = {k: sorted(v) for k, v in names.items() if len(v) > 1}
    L = ["# Duplicate screens and APIs (generated)", "", "`backend/.venv/bin/python scripts/find_duplicates.py` — EM-23-005 / EM-23-006.", "",
         f"- Route-methods scanned: {len(seen)}", f"- **Hard API duplicates** (same method + path twice): {len(hard_api)}",
         f"- Soft API near-duplicates (slash/case/param name): {len(soft_api)}", f"- **Hard screen duplicates** (same component name in two files): {len(hard_scr)}",
         f"- Navigator route names registered twice: {len(soft_scr)}", ""]
    if hard_api: L += ["## Hard API duplicates", ""] + [f"- `{m} {p}` → {', '.join(v)}" for (m, p), v in sorted(hard_api.items())] + [""]
    if soft_api: L += ["## Soft API near-duplicates", ""] + [f"- `{m}` {' · '.join(v)}" for (m, _), v in sorted(soft_api.items())] + [""]
    if hard_scr: L += ["## Hard screen duplicates", ""] + [f"- {app}: `{n}` in {', '.join(v)}" for (app, n), v in sorted(hard_scr.items())] + [""]
    if soft_scr: L += ["## Navigator names registered twice", ""] + [f"- {app}: `{n}` in {', '.join(v)}" for (app, n), v in sorted(soft_scr.items())] + [""]
    os.makedirs(os.path.join(ROOT, "docs", "registers"), exist_ok=True)
    open(os.path.join(ROOT, "docs", "registers", "DUPLICATES_REPORT.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L[4:9]))
    return 1 if hard_api or hard_scr else 0


if __name__ == "__main__":
    sys.exit(main())
