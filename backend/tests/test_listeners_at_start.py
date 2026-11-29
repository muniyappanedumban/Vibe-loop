"""SQLAlchemy listeners are registered at start. A module that registers one and is first imported inside a request does it in the middle of another
thread's commit ("deque mutated during iteration": a 500 after the commit, once per process)."""
import ast, pathlib, subprocess, sys
import pytest
import app
ROOT = pathlib.Path(app.__file__).parent

def registers(src: str) -> bool:
    """Calls event.listen / listens_for, also under another name; a word in a text or a comment doesn't count."""
    for n in ast.walk(ast.parse(src)):
        if isinstance(n, ast.Attribute) and n.attr in ("listens_for", "listen"):
            if n.attr == "listens_for" or (isinstance(n.value, ast.Name) and "event" in n.value.id): return True
        if isinstance(n, ast.ImportFrom) and (n.module or "").startswith("sqlalchemy.event") and any(a.name in ("listen", "listens_for") for a in n.names): return True
    return False
def modules() -> list[str]:
    return sorted(".".join(("app", *p.relative_to(ROOT).with_suffix("").parts)).removesuffix(".__init__") for p in ROOT.rglob("*.py") if registers(p.read_text()))

@pytest.mark.parametrize("src,yes", [("@event.listens_for(S, 'x')\ndef f(): pass", True), ("event.listen(S, 'x', f)", True), ("_event.listen(S, 'x', f)", True), ("from sqlalchemy.event import listens_for as on", True), ("# listens_for", False), ("x = 'listens_for'", False), ("sock.listen(5)", False)])
def test_what_counts(src, yes): assert registers(src) is yes
def test_every_module_that_registers_a_listener_is_loaded_at_start():
    want = modules(); assert want, "the search finds nothing: then it proves nothing"
    r = subprocess.run([sys.executable, "-c", f"import sys, app.main; print([m for m in {want!r} if m not in sys.modules])"], cwd=ROOT.parent, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-800:]
    assert r.stdout.strip().splitlines()[-1] == "[]", f"first imported inside a request: {r.stdout.strip()}"
