"""Dead code gate: a file nobody opens, or a function, component or value nobody names, is either half finished (built but never connected) or left over.
A name that only a test knows counts too: nothing in the product uses it. So does a list the server walks through while nothing ever puts something in
(ON_STORE = [] … for f in ON_STORE: that is how the money back after a no was never connected).
Only what is NEW is told; what the base commit already had is counted. A new file nothing opens, or a list nothing fills, fails: that part of the work would be missing for people.
Built ahead on purpose? Write "Not connected yet: <why>" at the top of the file. A single unused name is a warning.
Usage: python dead_code.py <base folder> <head folder>. With one folder it lists everything. Types are left out: they are not in the product."""
import ast, os, re, sys
from collections import Counter
from pathlib import Path

APPS = {"mobile": (["mobile/index.ts", "mobile/App.tsx"], ["mobile/src", "mobile/modules"]), "admin": (["admin/src/main.tsx"], ["admin/src"]), "web": (["web/src/main.tsx"], ["web/src"]),
        "landing": (["landing/src/main.tsx", "landing/src/entry-server.tsx"], ["landing/src", "landing/server", "landing/scripts"])}
CODE = (".ts", ".tsx", ".mts", ".mjs", ".js", ".jsx"); SKIP = re.compile(r"(^|/)(node_modules|dist|build|test|tests|__tests__)/|\.(test|d)\.[a-z]+$")
FILE, LIST, LATER = "nothing opens this file", "nothing is ever put into ", re.compile(r"Not connected yet: *\w")
COMMENT = re.compile(r"/\*.*?\*/|(?:^|(?<=\s))//[^\n]*", re.S); NAME = re.compile(r"[A-Za-z_$][\w$]*")
MADE = re.compile(r"^export\s+(?:async\s+)?(?:function\*?|const|let|class|enum)\s+([A-Za-z_$][\w$]*)", re.M)
ASKS = re.compile(r"""(?:\bfrom\s*|\bimport\s*\(?\s*|\brequire\(\s*)['"](\.{1,2}/[^'"]*|\.{1,2})['"]""")


def _texts(root: Path, places: list) -> dict:
    out = {}
    for p in places:
        for f in ([root / p] if (root / p).is_file() else sorted((root / p).rglob("*")) if (root / p).is_dir() else []):
            r = f.relative_to(root).as_posix()
            if f.suffix in CODE and not SKIP.search(r) and f.is_file(): out[r] = COMMENT.sub(" ", f.read_text(errors="ignore"))
    return out


def _opened(files: dict, starts: list) -> set:
    """Every file reached from the start of the app. ./x stands for x.ts, x.tsx, x.web.tsx, x.native.tsx, x/index.ts …"""
    known: dict[str, list] = {}
    for f in files:
        d, b = os.path.split(f); stem = b.split(".")[0]; known.setdefault(f"{d}/{stem}", []).append(f); known.setdefault(f, []).append(f)
        if stem == "index": known.setdefault(d, []).append(f)
        if b.count(".") > 1: known.setdefault(f"{d}/{b.rsplit('.', 1)[0]}", []).append(f)
    todo = [s for s in starts if s in files]; seen = set(todo)
    while todo:
        f = todo.pop()
        for a in ASKS.findall(files[f]):
            at = os.path.normpath(os.path.join(os.path.dirname(f), a))
            for t in known.get(at) or known.get(re.sub(r"\.(ts|tsx|js|jsx|mjs)$", "", at)) or []:
                if t not in seen: seen.add(t); todo.append(t)
    return seen


def web_side(root: Path) -> set:
    out, live = set(), set(); tail = lambda f: f.split("/src/", 1)[-1]  # noqa: E731
    for starts, places in APPS.values():
        files = _texts(root, starts + places); top = root / places[0].split("/")[0]
        build = "\n".join(f.read_text(errors="ignore") for f in [*top.glob("*.config.*"), *(top / "scripts").glob("babel-*.js")])      # what the build itself puts in: ../lib/lazyPage
        seen = _opened(files, starts + [f for f in files if "/src/" in f and f"{Path(f).parent.name}/{Path(f).stem}" in build]); uses = Counter(n for t in [*files.values(), build] for n in NAME.findall(t))
        for f, t in files.items():
            if "/src/" in f:
                if f not in seen: out.add((f, FILE)); continue
                live.add((tail(f), FILE))
            for n in MADE.findall(t): (out if uses[n] == 1 else live).add((f if uses[n] == 1 else tail(f), n))
    return {(f, n) for f, n in out if (tail(f), n) not in live}      # the same library stands in two apps, and one of them uses it


def empty_lists(trees: dict) -> set:
    """Module lists that start empty and are walked through, but that no line of the server fills or hands on."""
    made, walked, other = {}, set(), set()
    for f, tree in trees.items():
        for x in tree.body:
            for y in x.targets if isinstance(x, ast.Assign) else [x.target] if isinstance(x, ast.AnnAssign) else []:
                if isinstance(y, ast.Name) and y.id.isupper() and isinstance(x.value, ast.List) and not x.value.elts: made.setdefault(y.id, []).append((f, y))
    own = {id(y) for ls in made.values() for _, y in ls}
    for tree in trees.values():
        walks = {id(x.iter) for x in ast.walk(tree) if isinstance(x, (ast.For, ast.comprehension))}
        for x in ast.walk(tree):
            n = x.id if isinstance(x, ast.Name) else x.attr if isinstance(x, ast.Attribute) else None
            if n in made and id(x) not in own: (walked if id(x) in walks else other).add(n)
    return {(f, LIST + n) for n, ls in made.items() if n in walked and n not in other for f, _ in ls}


def server_side(root: Path) -> set:
    files = {f.relative_to(root).as_posix(): f.read_text(errors="ignore") for d in ("backend/app", "backend/scripts", "backend/alembic") for f in sorted((root / d).rglob("*.py")) if "/versions/" not in f.as_posix()}
    uses = Counter(n for t in files.values() for n in NAME.findall(re.sub(r"(?:^|(?<=\s))#[^\n]*", " ", t))); trees = {f: ast.parse(t) for f, t in files.items() if f.startswith("backend/app/")}; out = empty_lists(trees)
    for f, tree in trees.items():
        if uses[Path(f).stem] == 0 and f.count("/") == 2 and Path(f).stem not in ("__init__", "main"): out.add((f, FILE)); continue
        for x in tree.body:
            names = [x.name] if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and not x.decorator_list else [y.id for y in x.targets if isinstance(y, ast.Name)] if isinstance(x, ast.Assign) else []
            out |= {(f, n) for n in names if uses[n] == 1 and not n.startswith("__")}
    return out


def found(root: str) -> set: return web_side(Path(root)) | server_side(Path(root))


def new(base: str, head: str) -> tuple[int, int, list]:
    """(before, now, new ones as (file, what, does it fail)). A name that moved to another file is not new."""
    a, b = found(base), found(head); names = Counter(n for _, n in a)
    return len(a), len(b), sorted((f, n, (n == FILE or n.startswith(LIST)) and not LATER.search((Path(head) / f).read_text(errors="ignore")[:900])) for f, n in b - a if n == FILE or not names[n])


def self_test():
    import tempfile
    def tree(top, **files):
        for f, t in files.items(): f = Path(top) / f.replace("__", "/").replace("_dot_", "."); f.parent.mkdir(parents=True, exist_ok=True); f.write_text(t)
        return str(top)
    with tempfile.TemporaryDirectory() as d:
        app = {"admin__src__main_dot_tsx": "import { used } from './lib/a'\nused()\n", "admin__src__lib__a_dot_ts": "export const used = () => 1\nexport const old = 1 // old\n", "backend__app__main_dot_py": "from . import part\npart.go()\n"}
        base = tree(Path(d) / "base", **app, backend__app__part_dot_py="HOOK = []\nMORE: list = []\ndef go():\n    for f in HOOK: f()\n    for f in MORE: f()\nHOOK.append(print)\nMORE.append(print)\n")
        head = tree(Path(d) / "head", **app, backend__app__part_dot_py="HOOK = []\nMORE: list = []\nLOOP = []\ndef go():\n    for f in HOOK: f()\n    for f in MORE + LOOP: f()\n    [f() for f in LOOP]\nfor a, b in ((LOOP, print),): a.append(b)\ndef left(): return 1\n@go\ndef route(): pass\n",
                    admin__src__lib__alone_dot_ts="export const alone = 1\n", admin__src__lib__later_dot_ts="/** Not connected yet: the next build of the app */\nexport const later = 1\n", web__src__main_dot_tsx="import { a, b } from './lib/both'\na(b)\n",
                    web__src__lib__both_dot_ts="export const a = 1, x = 2\nexport const b = 1\n", admin__src__lib__both_dot_ts="export const a = 1\nexport const b = 1\nexport const only = 1\n")
        (Path(head) / "admin/src/main.tsx").write_text("import { used } from './lib/a'\nimport { a } from './lib/both'\nused(a)\n")
        n0, n1, got = new(base, head)
        assert got == [("admin/src/lib/alone.ts", FILE, True), ("admin/src/lib/both.ts", "only", False), ("admin/src/lib/later.ts", FILE, False), ("backend/app/part.py", "left", False), ("backend/app/part.py", LIST + "HOOK", True)], got
        assert (n0, n1) == (1, 6) and new(head, head)[2] == []


if __name__ == "__main__":
    self_test()
    if len(sys.argv) == 2:
        for f, n in sorted(found(sys.argv[1])): print(f"{f}: {n}")
        sys.exit()
    before, now, rows = new(*sys.argv[1:3])
    for f, n, stop in rows: print(f"::{'error' if stop else 'warning'} file={f}::{f}: {n if n == FILE or n.startswith(LIST) else f'nothing uses {n}'}. Connect it or take it out")
    print(f"unused code: {before} before, {now} now, {len(rows)} new"); sys.exit(1 if any(r[2] for r in rows) else 0)
