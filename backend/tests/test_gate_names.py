"""Every feature name a server gate reads must exist in the config. An unknown name is ON (fail open) and no hold can reach it.

Only calls that really end in realtime.feature count: direct calls, and wrappers that pass one of their own parameters to it
(followed across modules). Same-named helpers with their own rules (add-ons, planner, catalogue) are not mixed up with them."""
import ast, pathlib

APP = pathlib.Path(__file__).parents[1] / "app"
# gates whose name is computed: "file:function" -> every name it can produce (a new computed gate fails until it is listed)
COMPUTED = {"routes_chat.py:send": {"voiceNotes", "snaps", "polls"}}


def _parse():
    return {p.relative_to(APP).as_posix(): ast.parse(p.read_text()) for p in APP.rglob("*.py") if "migrations" not in p.parts}


def _module_file(cur: str, node: ast.ImportFrom, files) -> str | None:
    base = cur.split("/")[:-1]
    if node.level: base = base[:len(base) - (node.level - 1)] if node.level > 1 else base
    elif (node.module or "").startswith("app"): base = []
    else: return None
    mod = (node.module or "").removeprefix("app.").removeprefix("app")
    f = "/".join([*base, *[x for x in mod.split(".") if x]]) + ".py"
    return f if f in files else None


def scan(files):
    """(literal names -> where, computed gates -> where). gates: (file, function) -> index of the argument that is the name."""
    gates = {("realtime.py", "feature"): 2}; literal, computed = {}, set()
    def calls(f, tree):
        def walk(node, scope, fn):
            scope = dict(scope)
            body = list(ast.iter_child_nodes(node))
            for n in body:   # names defined or imported in this scope
                if isinstance(n, ast.ImportFrom):
                    src = _module_file(f, n, files)
                    for a in n.names:
                        sub = _module_file(f, ast.ImportFrom(module=f"{n.module + '.' if n.module else ''}{a.name}", names=[], level=n.level), files)
                        if src and (src, a.name) in gates: scope[a.asname or a.name] = (src, a.name)
                        elif sub: scope[a.asname or a.name] = ("module", sub)
                        else: scope.pop(a.asname or a.name, None)
                elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if (f, n.name) in gates: scope[n.name] = (f, n.name)
                    else: scope.pop(n.name, None)
            for n in body:
                inner = n if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) else fn
                if isinstance(n, ast.Call):
                    t = None
                    if isinstance(n.func, ast.Name): t = scope.get(n.func.id)
                    elif isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name):
                        m = scope.get(n.func.value.id)
                        if m and m[0] == "module": t = (m[1], n.func.attr)
                    if t in gates: yield fn, n, gates[t], t
                yield from walk(n, scope, inner)
        # imports inside functions/ifs are visible to that block; block statements share the enclosing scope
        yield from walk(tree, {}, None)
    while True:   # find wrappers to a fixed point
        found = False
        for f, tree in files.items():
            for fn, c, i, _ in list(calls(f, tree)):
                arg = c.args[i] if len(c.args) > i else next((k.value for k in c.keywords if k.arg in ("flag", "key", "name")), None)
                params = [a.arg for a in fn.args.args] if fn else []
                if isinstance(arg, ast.Name) and arg.id in params and (f, fn.name) not in gates:
                    gates[(f, fn.name)] = params.index(arg.id); found = True
        if not found: break
    for f, tree in files.items():
        for fn, c, i, _ in calls(f, tree):
            arg = c.args[i] if len(c.args) > i else next((k.value for k in c.keywords if k.arg in ("flag", "key", "name")), None)
            where = f"{f}:{fn.name if fn else '<module>'}"
            params = [a.arg for a in fn.args.args] if fn else []
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str): literal.setdefault(arg.value, set()).add(where)
            elif isinstance(arg, ast.Name) and arg.id in params: pass      # the wrapper itself
            else: computed.add(where)
    return literal, computed, gates


def known() -> set:
    import app.main  # noqa: F401  modules register their own switch on import
    from app import config_resolver as R, feature_registry as F
    return set(R.BASE["features"]) | set(F.V2_KEYS) | set(F.ALIASES)


def problems(files, names) -> list[str]:
    from app import flags_enforce as E
    literal, computed, _ = scan(files)
    out = [f"{k}: unknown feature name, read by {', '.join(sorted(v))}" for k, v in literal.items() if k not in names]
    out += [f"{w}: computed feature name, add it to COMPUTED" for w in computed if w not in COMPUTED]
    out += [f"{k}: unknown, from COMPUTED {w}" for w, ks in COMPUTED.items() for k in ks if k not in names]
    return out + [f"{fl}: unknown feature name in flags_enforce.RULES" for _, _, fl in E.RULES if fl not in names]


def test_every_gate_reads_a_known_feature():
    files = _parse(); literal, _, gates = scan(files)
    assert len(literal) >= 50 and len(gates) >= 5     # the scan itself still sees the gates (a silent zero would pass anything)
    assert {"lifeReel", "sealed", "readReceipts", "echoes", "sounds"} <= set(literal)
    assert problems(files, known()) == []


def test_the_scan_misses_no_direct_call():
    """Independent of the scope rules: every `feature(a, b, <x>)` in a file that imports realtime.feature is seen by the scan."""
    files = _parse(); literal, computed, gates = scan(files); seen = {w for ws in literal.values() for w in ws} | computed | {f"{f}:{n}" for f, n in gates}
    missed = []
    for f, tree in files.items():
        if f != "realtime.py" and not any(isinstance(n, ast.ImportFrom) and (n.module or "").endswith("realtime") and any(a.name == "feature" for a in n.names) for n in ast.walk(tree)): continue
        for fn in ast.walk(tree):
            if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                direct = [c for c in ast.walk(fn) if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == "feature"]
                nested = {id(c) for k in ast.walk(fn) if k is not fn and isinstance(k, (ast.FunctionDef, ast.AsyncFunctionDef)) for c in ast.walk(k)}
                if any(id(c) not in nested for c in direct) and f"{f}:{fn.name}" not in seen: missed.append(f"{f}:{fn.name}")
                if any(k.arg == "feature" or (isinstance(k.value, ast.Name) and k.value.id == "feature") for c in ast.walk(fn) if isinstance(c, ast.Call) for k in c.keywords): missed.append(f"{f}:{fn.name} (passed on)")
    assert missed == []


def test_the_scan_catches_a_typo_and_a_wrapper():
    files = {"realtime.py": ast.parse("def feature(db, u, flag): pass"),
             "a.py": ast.parse("from .realtime import feature as ft\ndef gate(db, u, k):\n    if not ft(db, u, k): raise Exception\ndef r(db, u):\n    gate(db, u, 'tpyo')"),
             "b.py": ast.parse("def r(db, u):\n    from . import a\n    a.gate(db, u, 'viaModule')\n    from .realtime import feature\n    if True: feature(db, u, 'inIf')\n    feature(db, u, {'x': 'y'}.get('x'))"),
             "c.py": ast.parse("def feature(db, u, flag): pass\ndef r(db, u): feature(db, u, 'notAGate')")}
    literal, computed, _ = scan(files)
    assert set(literal) == {"tpyo", "viaModule", "inIf"} and computed == {"b.py:r"}


def test_latent_protected_parent_and_alias(monkeypatch):
    """Both are latent today (no such pair exists). This records what apply() does, so a change is noticed."""
    from app import feature_registry as F
    prot = sorted(F.PROTECTED)[0]
    f, _ = F.apply({**{k: True for k in F.PROTECTED}, prot: False}, {}, {}, "u1", {}, {}, {}); assert f[prot] is True
    assert not [k for k in F.V2_KEYS if any(p in F.PROTECTED for p in F.parents(k))]                       # no child of a protected key
    assert not [a for a in F.ALIASES if any(p in F.V2_KEYS or p in F.ALIASES for p in F.parents(a))]        # no alias under a real parent
