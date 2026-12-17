# Mission Control staff access: Marketing role owns promos/Boosts; finance reads them; every /admin route is permission-guarded.
import ast, glob, os
from tests.test_admin_roles import as_role

def test_marketing_role_owns_promos_and_boosts(client):
    mk = as_role(client, "marketing_admin")
    assert client.get("/admin/ads", headers=mk).status_code == 200
    assert client.get("/admin/promos", headers=mk).status_code == 200
    assert client.get("/admin/payouts", headers=mk).status_code == 403          # no money access
    assert client.get("/admin/finance/overview", headers=mk).status_code == 403
    fin = as_role(client, "finance_admin")
    assert client.get("/admin/ads", headers=fin).status_code == 200              # finance can read campaigns…
    assert client.put("/admin/ads", headers=fin, json=[]).status_code == 403     # …but not change them

def unguarded(source: str) -> list[str]:
    """Addresses under /admin of one module that don't ask perm(): in the route's own signature, or through a function of that module the signature depends on (and so on down)."""
    t = ast.parse(source); fns = {n.name: n for n in t.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    one = lambda n: zip(n.targets[0].elts, n.value.elts) if isinstance(n.targets[0], ast.Tuple) and isinstance(n.value, ast.Tuple) else [(n.targets[0], n.value)]      # READ, WRITE = perm(..), perm(..)
    guards = {k.id for n in t.body if isinstance(n, ast.Assign) for k, v in one(n) if isinstance(k, ast.Name) and isinstance(v, ast.Call) and getattr(v.func, "id", "") == "perm"}
    def asks(fn, seen=()) -> bool:
        src = ast.unparse(fn.args)
        if "perm(" in src or "owner_only" in src or any(g in src for g in guards): return True
        deps = [c.args[0].id for c in ast.walk(fn.args) if isinstance(c, ast.Call) and getattr(c.func, "id", "") == "Depends" and c.args and isinstance(c.args[0], ast.Name)]
        return any(d in fns and d not in seen and asks(fns[d], (*seen, d)) for d in deps)
    return [d.args[0].value for fn in ast.walk(t) if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) for d in fn.decorator_list
            if isinstance(d, ast.Call) and getattr(d.func, "attr", "") in ("get", "post", "put", "patch", "delete", "api_route", "websocket") and d.args and isinstance(d.args[0], ast.Constant) and str(d.args[0].value).startswith("/admin") and not asks(fn)]

def test_every_admin_route_is_permission_guarded():
    """Static check: each /admin route takes a perm() dependency (or the owner-only guard for the role matrix), itself or through a function it depends on."""
    here = os.path.join(os.path.dirname(__file__), "..", "app")
    bad = [f"{os.path.basename(f)} {p}" for f in glob.glob(os.path.join(here, "*.py")) for p in unguarded(open(f).read())]
    assert not bad, bad

ROUTE = '@router.put("/admin/x")\ndef put(a = Depends(door), db = Depends(get_db)): pass\n'
import pytest  # noqa: E402
@pytest.mark.parametrize("door,found", [
    ('def door(a = Depends(perm("finance"))): return a\n', []),                                                         # asks it
    ('F = perm("finance")\ndef door(a = Depends(F)): return a\n', []),
    ('def inner(a = Depends(perm("finance"))): return a\ndef door(a = Depends(inner)): return a\n', []),               # two steps down
    ('def door(a = Depends(current_user)): return a\n', ["/admin/x"]),                                                  # a person, but no right
    ('def door(a = Depends(current_user)):\n    perm("finance")\n    return a\n', ["/admin/x"]),                        # says the word, asks nothing
    ('def door(a = None): return a\n', ["/admin/x"]), ('', ["/admin/x"]),                                               # asks nothing; from elsewhere, can't be seen
    ('def door(a = Depends(door)): return a\n', ["/admin/x"]),                                                          # itself only
    ('def door(a = Depends(current_user)): return a\ndef other(a = Depends(perm("finance"))): return a\n', ["/admin/x"])])
def test_the_check_sees_a_door_that_asks_nothing(door, found): assert unguarded(door + ROUTE) == found
