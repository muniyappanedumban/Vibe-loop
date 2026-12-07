"""Every name the server takes from its own files is there. Inside a "try" a wrong name stays silent for ever (a lost setting, a switch that does
nothing), and a merge can lose a file that only such a line uses. Read from the source: nothing is run, no database."""
import ast, pathlib

APP = pathlib.Path(__file__).resolve().parents[1] / "app"


def names(tree):
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)): out.add(n.name)
        elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store): out.add(n.id)
        elif isinstance(n, (ast.Import, ast.ImportFrom)): out |= {(a.asname or a.name).split(".")[0] for a in n.names}
    return out


def test_nothing_is_imported_that_is_not_there():
    trees = {".".join(("app", *f.relative_to(APP).with_suffix("").parts)).removesuffix(".__init__"): (f, ast.parse(f.read_text())) for f in APP.rglob("*.py")}
    has = {m: names(t) for m, (_, t) in trees.items()}; bad = []
    for m, (f, t) in trees.items():
        pkg = (m if f.name == "__init__.py" else m.rsplit(".", 1)[0]).split(".")
        for n in ast.walk(t):
            if not isinstance(n, ast.ImportFrom) or not n.level: continue
            base = ".".join(pkg[:len(pkg) - n.level + 1] + ([n.module] if n.module else []))
            bad += [f"{f.name}:{n.lineno} {base}.{a.name}" for a in n.names
                    if a.name != "*" and f"{base}.{a.name}" not in trees and a.name not in has.get(base, ()) and "*" not in has.get(base, ())]
    assert not bad, bad
