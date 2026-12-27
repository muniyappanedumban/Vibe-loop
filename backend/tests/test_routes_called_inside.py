"""A route function called from inside the app gets no values from FastAPI: a parameter left out there is the Query(...) object itself, which counts as "yes".
On 27 Dec the map of live shops and RAJI's shop help broke that way when two shop routes got new parameters."""
import ast, pathlib

APP = pathlib.Path(__file__).parents[1] / "app"
ASKED = {"Query", "Header", "Body", "Path", "Cookie", "File", "Form"}

def left_out() -> tuple[int, list[str]]:
    trees = {p: ast.parse(p.read_text(encoding="utf-8")) for p in APP.rglob("*.py")}; name = lambda p: ".".join(p.relative_to(APP).with_suffix("").parts)  # noqa: E731
    routes, bad = {}, []
    for p, t in trees.items():
        for f in t.body:
            if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)) and any(isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr in ("get", "post", "put", "patch", "delete") for d in f.decorator_list):
                a = f.args.args; d = [None] * (len(a) - len(f.args.defaults)) + f.args.defaults
                routes[name(p), f.name] = [(x.arg, isinstance(y, ast.Call) and getattr(y.func, "id", "") in ASKED) for x, y in zip(a, d)]
    for p, t in trees.items():
        here = {f.name: (name(p), f.name) for f in t.body if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))}; mods = {}
        for n in ast.walk(t):
            if isinstance(n, ast.ImportFrom) and n.level == 1:
                for x in n.names: (here if n.module else mods)[x.asname or x.name] = (n.module, x.name) if n.module else x.name
        for n in ast.walk(t):
            if not isinstance(n, ast.Call) or any(isinstance(x, ast.Starred) for x in n.args) or any(x.arg is None for x in n.keywords): continue
            k = here.get(n.func.id) if isinstance(n.func, ast.Name) else (mods.get(n.func.value.id), n.func.attr) if isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name) else None
            if k not in routes: continue
            given = {x for x, _ in routes[k][:len(n.args)]} | {x.arg for x in n.keywords}
            bad += [f"{p.relative_to(APP)}:{n.lineno} calls {k[0]}.{k[1]} without {x}" for x, q in routes[k] if q and x not in given]
    return len(routes), bad

def test_a_route_called_from_inside_gets_every_value():
    n, bad = left_out(); assert n > 1000 and not bad, bad
