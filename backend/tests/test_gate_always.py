"""gate(always=True): a second person even with maker-checker off; carrying the approved request out asks nobody again."""
import pytest
from app import models as M, makerchecker as MC
from app.db import SessionLocal

def ask(always, on=False):
    with SessionLocal() as db:
        db.merge(M.KV(ns="money", key="makerchecker", value={"enabled": on})); db.commit()
        r = MC.gate(db, db.get(M.User, "usr_admin"), "refund", "test.x", {}, 0, "s", always=always); return None if r is None else r.status_code
@pytest.mark.parametrize("always,want", [(True, 202), (False, None)])
def test_off_only_always_asks(client, always, want): assert ask(always) == want
@pytest.mark.parametrize("always", [True, False])
def test_never_while_carrying_out(client, always):
    tok = MC._executing.set(True)
    try: assert ask(always, True) is None
    finally: MC._executing.reset(tok)

def test_every_call_of_gate_uses_parameters_it_has():
    """No database: a keyword gate() doesn't have is a crash only when that line runs."""
    import ast, inspect, pathlib, app
    known = set(inspect.signature(MC.gate).parameters)
    for p in pathlib.Path(app.__file__).parent.rglob("*.py"):
        for n in ast.walk(ast.parse(p.read_text())):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "gate" and isinstance(n.func.value, ast.Name) and n.func.value.id in ("MC", "_MC", "makerchecker"):
                assert {k.arg for k in n.keywords} <= known, f"{p.name}:{n.lineno}"
