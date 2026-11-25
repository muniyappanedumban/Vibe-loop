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

def test_every_admin_route_is_permission_guarded():
    """Static check: each /admin route takes a perm() dependency (or the owner-only guard for the role matrix)."""
    here = os.path.join(os.path.dirname(__file__), "..", "app"); bad = []
    for f in glob.glob(os.path.join(here, "*.py")):
        t = ast.parse(open(f).read())
        guards = {n.targets[0].id for n in t.body if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call) and getattr(n.value.func, "id", "") == "perm" and isinstance(n.targets[0], ast.Name)}
        for fn in [n for n in ast.walk(t) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
            for d in fn.decorator_list:
                if isinstance(d, ast.Call) and d.args and isinstance(d.args[0], ast.Constant) and str(d.args[0].value).startswith("/admin"):
                    src = ast.unparse(fn.args)
                    if not ("perm(" in src or "owner_only" in src or any(g in src for g in guards)): bad.append(f"{os.path.basename(f)} {d.args[0].value}")
    assert not bad, bad
