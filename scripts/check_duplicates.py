#!/usr/bin/env python3
"""EM-23-006/007/008/020: duplicate APIs, duplicate tables, duplicate service code, and buttons that do nothing.

- API: the same METHOD + path registered by two handlers (FastAPI silently serves only the first).
- Tables: two models with the same __tablename__, or table names equal after dropping "_"/"s" (e.g. user_note vs usernotes).
- Services: identical function bodies (≥ 6 lines, normalised) in two different backend modules — copy-paste to merge.
- No-op buttons: onPress/onClick handlers that do nothing (`() => {}`, `() => null`, `() => undefined`).
Run: python3 scripts/check_duplicates.py [--strict]   (prints file:line; --strict exits 1 on API/table dups or no-op buttons)
Service duplicates are reported but never fail the run (some are intentional thin wrappers).
"""
import ast, hashlib, pathlib, re, sys
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parent.parent
APP = ROOT / "backend/app"

def py_files(): return [p for p in APP.rglob("*.py") if "__pycache__" not in p.parts]

def apis():
    seen = defaultdict(list)
    rx = re.compile(r'@(?:router|app)\.(get|post|put|patch|delete)\(\s*"([^"]+)"')
    for p in py_files():
        prefix = ""
        t = p.read_text(errors="ignore")
        m = re.search(r'APIRouter\([^)]*prefix\s*=\s*"([^"]+)"', t)
        if m: prefix = m.group(1)
        for i, line in enumerate(t.splitlines(), 1):
            for mm in rx.finditer(line):
                seen[(mm.group(1).upper(), prefix + re.sub(r"\{[^}]+\}", "{}", mm.group(2)))].append(f"{p.relative_to(ROOT)}:{i}")
    return {k: v for k, v in seen.items() if len(v) > 1}

def tables():
    names = defaultdict(list)
    for p in py_files():
        for i, line in enumerate(p.read_text(errors="ignore").splitlines(), 1):
            m = re.search(r'__tablename__\s*=\s*"([^"]+)"', line)
            if m: names[m.group(1)].append(f"{p.relative_to(ROOT)}:{i}")
    exact = {k: v for k, v in names.items() if len(v) > 1}
    norm = defaultdict(list)
    for k, v in names.items(): norm[re.sub(r"s$", "", k.replace("_", ""))].append((k, v[0]))
    near = {k: v for k, v in norm.items() if len({n for n, _ in v}) > 1}
    return exact, near

def services():
    bodies = defaultdict(list)
    for p in py_files():
        try: tree = ast.parse(p.read_text(errors="ignore"))
        except SyntaxError: continue
        for n in ast.walk(tree):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and (n.end_lineno or n.lineno) - n.lineno >= 5:
                body = ast.dump(ast.Module(body=n.body, type_ignores=[]), annotate_fields=False)
                bodies[hashlib.sha1(body.encode()).hexdigest()].append(f"{p.relative_to(ROOT)}:{n.lineno} {n.name}")
    return [v for v in bodies.values() if len({x.split(':')[0] for x in v}) > 1]

NOOP = re.compile(r"\bon(Press|Click|LongPress)=\{\s*(\(\)\s*=>\s*(\{\s*\}|null|undefined)|undefined)\s*\}")
def noops():
    out = []
    for root in ("mobile/src", "admin/src", "mobile/App.tsx"):
        base = ROOT / root
        files = [base] if base.is_file() else [p for p in base.rglob("*.tsx") if "node_modules" not in p.parts]
        for p in files:
            for i, line in enumerate(p.read_text(errors="ignore").splitlines(), 1):
                if NOOP.search(line) and not ('onLongPress' in line and 'onPressIn' in line):   # empty onLongPress next to onPressIn = hold-to-pause, on purpose
                    out.append(f"{p.relative_to(ROOT)}:{i} {line.strip()[:110]}")
    return out

if __name__ == "__main__":
    a = apis(); ex, near = tables(); s = services(); nb = noops()
    for (m, path), where in sorted(a.items()): print(f"[api] {m} {path}: {', '.join(where)}")
    for t, where in ex.items(): print(f"[table] {t}: {', '.join(where)}")
    for k, v in near.items(): print(f"[table~] {' / '.join(n for n, _ in v)}: {', '.join(w for _, w in v)}")
    for v in s: print(f"[service] identical body: {' | '.join(v)}")
    for x in nb: print(f"[noop] {x}")
    print(f"duplicates: {len(a)} api, {len(ex)} table, {len(near)} near-table, {len(s)} service; no-op buttons: {len(nb)}")
    sys.exit(1 if "--strict" in sys.argv and (a or ex or nb) else 0)
