"""Every /admin operation must refuse an ordinary member (403/401) before doing anything.
Enumerates the real route table, so a new admin endpoint without a staff guard fails this test."""
import re
from fastapi.routing import APIRoute
from app.main import app

ALLOW = set()   # (method, path) pairs that are intentionally open to members — none today


METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE"}


def is_admin(path): return "admin" in path.split("/")   # /admin/... and also e.g. /x/admin/...


def all_ops(routes=None):
    """Every (method, path), hidden ones too. A router included in another router is a candidate that has candidates itself, so this goes all the way down."""
    out = set()
    for r in app.routes if routes is None else routes:
        if hasattr(r, "effective_candidates"):
            c = r.effective_candidates; out |= all_ops(c() if callable(c) else c)
        elif getattr(r, "path", None) and getattr(r, "methods", None):
            out |= {(m, getattr(r, "path_format", r.path)) for m in set(r.methods) & METHODS}
    return out


def admin_ops(): return sorted(x for x in all_ops() if is_admin(x[1]))


def test_the_list_misses_no_route_the_server_describes():
    """Without this a walk that stops too early checks fewer routes and still passes."""
    spec = {(m.upper(), p) for p, v in app.openapi()["paths"].items() for m in v if m.upper() in METHODS}
    assert sorted(spec - all_ops()) == []


def test_every_admin_endpoint_rejects_members(client, riya):
    ops = admin_ops(); assert len(ops) > 150
    leaks = []
    for m, path in ops:
        if (m, path) in ALLOW: continue
        url = re.sub(r"\{[^}]+\}", "x1", path)
        r = client.request(m, url, headers=riya, json={})
        if r.status_code not in (401, 403): leaks.append(f"{m} {path} -> {r.status_code}")
    assert not leaks, "admin endpoints reachable by a member:\n" + "\n".join(leaks)


def test_every_admin_endpoint_rejects_anonymous(client):
    leaks = []
    for m, path in admin_ops():
        r = client.request(m, re.sub(r"\{[^}]+\}", "x1", path), json={})
        if r.status_code not in (401, 403): leaks.append(f"{m} {path} -> {r.status_code}")
    assert not leaks, "admin endpoints reachable without signing in:\n" + "\n".join(leaks)
