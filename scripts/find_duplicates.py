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


def components():
    """EM-23-009: UI components (any exported or local PascalCase function/const component in mobile/src and admin/src) defined
    with the same name in more than one file of the same app, and identical component bodies (whitespace-normalised, ≥ 3
    lines) in different files. Screens are reported separately above; this covers buttons, cards, rows, pickers, etc."""
    import hashlib
    decl = re.compile(r"^(?:export\s+)?(?:default\s+)?(?:function\s+([A-Z]\w*)\s*\(|const\s+([A-Z]\w*)\s*(?::[^=]+)?=\s*(?:React\.memo\()?\(?[^=]*=>)", re.M)
    names, bodies = defaultdict(set), defaultdict(set)
    for base in ("mobile/src", "admin/src"):
        app_ = base.split("/")[0]
        for dp, _, fs in os.walk(os.path.join(ROOT, base)):
            if "node_modules" in dp: continue
            for f in fs:
                if not f.endswith(".tsx"): continue
                p = os.path.join(dp, f); rel = os.path.relpath(p, ROOT); src = open(p, encoding="utf-8").read()
                ms = list(decl.finditer(src))
                for i, m in enumerate(ms):
                    n = m.group(1) or m.group(2)
                    if n.endswith(("Screen", "Page")): continue
                    names[(app_, n)].add(rel)
                    body = src[m.end():ms[i + 1].start() if i + 1 < len(ms) else len(src)]
                    norm = re.sub(r"\s+", " ", body).strip()
                    if body.count("\n") >= 3 and len(norm) > 120: bodies[hashlib.sha1(norm.encode()).hexdigest()].add(f"{rel}:{n}")
    same_name = {k: sorted(v) for k, v in names.items() if len(v) > 1}
    same_body = [sorted(v) for v in bodies.values() if len({x.split(":")[0] for x in v}) > 1]
    return same_name, same_body


def tables():
    """EM-23-007: pairs of tables that look like the same thing twice — singular/plural or prefixed names, or ≥ 80 % of the
    same columns (Jaccard, ignoring id/at/created/updated)."""
    from app.db import Base
    import app.main  # noqa: F401
    ign = {"id", "at", "created_at", "updated_at", "status", "kind", "value", "key", "ns"}
    ts = {t.name: {c.name for c in t.columns} - ign for t in Base.metadata.tables.values()}
    base = lambda n: re.sub(r"(ies|es|s)$", "", n.replace("_", ""))
    out = []
    names = sorted(ts)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            ca, cb = ts[a], ts[b]
            j = len(ca & cb) / len(ca | cb) if (ca | cb) else 0
            same_name = base(a) == base(b) or a.endswith("_" + b) or b.endswith("_" + a)
            if (j >= 0.8 and min(len(ca), len(cb)) >= 4) or (same_name and j >= 0.5):
                out.append((a, b, round(j, 2), "similar name" if same_name else "same columns"))
    return out


def services():
    """EM-23-008: the same function body defined in more than one backend module (≥ 5 statements) — copy-pasted helpers
    that should live in one place."""
    import ast, hashlib
    seen = defaultdict(list)
    for dp, _, fs in os.walk(os.path.join(ROOT, "backend", "app")):
        for f in fs:
            if not f.endswith(".py"): continue
            p = os.path.join(dp, f); tree = ast.parse(open(p, encoding="utf-8").read())
            for n in ast.walk(tree):
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and sum(1 for _ in ast.walk(n) if isinstance(_, ast.stmt)) >= 6:
                    body = ast.dump(ast.Module(body=n.body, type_ignores=[]), annotate_fields=False)
                    seen[hashlib.sha1(body.encode()).hexdigest()].append(f"{os.path.relpath(p, ROOT)}:{n.name}")
    return [v for v in seen.values() if len({x.split(':')[0] for x in v}) > 1]


def main():
    rs = routes(); seen = defaultdict(list)
    for m, p, h in rs: seen[(m, p)].append(h)
    hard_api = {k: v for k, v in seen.items() if len(v) > 1}
    norm = defaultdict(set)
    for (m, p) in seen: norm[(m, re.sub(r"\{[^}]+\}", "{}", p.rstrip("/").lower()) or "/")].add(p)
    soft_api = {k: sorted(v) for k, v in norm.items() if len(v) > 1}
    comp, names = screens()
    hard_scr = {k: sorted(v) for k, v in comp.items() if len(v) > 1}
    dup_tables, dup_funcs = tables(), services()
    comp_names, comp_bodies = components()
    soft_scr = {k: sorted(v) for k, v in names.items() if len(v) > 1}
    L = ["# Duplicate screens and APIs (generated)", "", "`backend/.venv/bin/python scripts/find_duplicates.py` — EM-23-005 / EM-23-006.", "",
         f"- Route-methods scanned: {len(seen)}", f"- **Hard API duplicates** (same method + path twice): {len(hard_api)}",
         f"- Soft API near-duplicates (slash/case/param name): {len(soft_api)}", f"- **Hard screen duplicates** (same component name in two files): {len(hard_scr)}",
         f"- Navigator route names registered twice: {len(soft_scr)}",
         f"- Tables that look duplicated (EM-23-007): {len(dup_tables)}", f"- Identical function bodies in different modules (EM-23-008): {len(dup_funcs)}",
         f"- UI components with the same name in two files (EM-23-009): {len(comp_names)}", f"- Identical UI component bodies in two files (EM-23-009): {len(comp_bodies)}", ""]
    if hard_api: L += ["## Hard API duplicates", ""] + [f"- `{m} {p}` → {', '.join(v)}" for (m, p), v in sorted(hard_api.items())] + [""]
    if soft_api: L += ["## Soft API near-duplicates", ""] + [f"- `{m}` {' · '.join(v)}" for (m, _), v in sorted(soft_api.items())] + [""]
    if hard_scr: L += ["## Hard screen duplicates", ""] + [f"- {app}: `{n}` in {', '.join(v)}" for (app, n), v in sorted(hard_scr.items())] + [""]
    if soft_scr: L += ["## Navigator names registered twice", ""] + [f"- {app}: `{n}` in {', '.join(v)}" for (app, n), v in sorted(soft_scr.items())] + [""]
    if dup_tables: L += ["## Tables that look duplicated", "", "| A | B | shared columns | why |", "|---|---|---|---|"] + [f"| {a} | {b} | {j:.0%} | {w} |" for a, b, j, w in dup_tables] + [""]
    if dup_funcs: L += ["## Identical function bodies (candidates for one shared helper)", ""] + [f"- {' = '.join(v)}" for v in dup_funcs] + [""]
    if comp_names: L += ["## UI components with the same name in two files", ""] + [f"- {app}: `{n}` in {', '.join(v)}" for (app, n), v in sorted(comp_names.items())] + [""]
    if comp_bodies: L += ["## Identical UI component bodies (candidates for one shared component)", ""] + [f"- {' = '.join(v)}" for v in comp_bodies] + [""]
    os.makedirs(os.path.join(ROOT, "docs", "registers"), exist_ok=True)
    text = "\n".join(L) + "\n"
    open(os.path.join(ROOT, "docs", "registers", "DUPLICATES_REPORT.md"), "w").write(text)
    # EM-26-019 deliverable name: same content as plain text
    open(os.path.join(ROOT, "docs", "registers", "DUPLICATE-FEATURE-REPORT.txt"), "w").write(re.sub(r"[`*]", "", text.replace("# Duplicate screens and APIs (generated)", "DUPLICATE FEATURE REPORT (generated)")))
    print("\n".join(L[4:13]))
    return 1 if hard_api or hard_scr else 0


if __name__ == "__main__":
    sys.exit(main())
