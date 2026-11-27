"""RBAC-WRITE: every admin write route (POST/PUT/PATCH/DELETE under /admin) refuses anonymous callers and signed-in non-staff
users before doing anything. Generated from the live route table, so new admin routes are covered automatically."""
import re
from tests.conftest import login

# Routes under /admin that are deliberately reachable without staff rights (each with a reason). Keep this list tiny.
EXEMPT: dict[tuple[str, str], str] = {}


def admin_writes(app):
    out, seen = [], set()
    def expand(items):
        for r in items:
            if getattr(r, "endpoint", None) and getattr(r, "methods", None) and getattr(r, "path", None) is not None:
                for m in r.methods:
                    if m in ("POST", "PUT", "PATCH", "DELETE") and r.path.startswith("/admin") and (m, r.path) not in seen:
                        seen.add((m, r.path)); out.append((m, r.path))
            elif hasattr(r, "effective_candidates"): expand(r.effective_candidates())
    expand(app.routes)
    return sorted(out)


def test_every_admin_write_route_requires_staff(client):
    from app.main import app
    routes = admin_writes(app); assert len(routes) > 100
    user = login(client, "u1@demo.vibeloop.app")
    bad = []
    for m, path in routes:
        if (m, path) in EXEMPT: continue
        url = re.sub(r"\{[^}]+\}", "x0", path)
        for who, h in (("anon", {}), ("user", user)):
            r = client.request(m, url, headers=h, json={})
            if r.status_code not in (401, 403): bad.append(f"{who} {m} {path} → {r.status_code}")
    assert not bad, f"{len(bad)} admin write route(s) not refused:\n" + "\n".join(bad[:60])
