"""Every /admin operation must refuse an ordinary member (403/401) before doing anything.
Enumerates the real route table, so a new admin endpoint without a staff guard fails this test."""
import re
from fastapi.routing import APIRoute
from app.main import app

ALLOW = set()   # (method, path) pairs that are intentionally open to members — none today


def admin_ops():
    out = set()
    for r in app.routes:
        cands = [r] if isinstance(r, APIRoute) else ((r.effective_candidates() if callable(r.effective_candidates) else r.effective_candidates) if hasattr(r, "effective_candidates") else [])
        for c in cands:
            if getattr(c, "endpoint", None) is None or not c.path.startswith("/admin"): continue
            for m in set(c.methods) - {"HEAD", "OPTIONS"}: out.add((m, c.path))
    return sorted(out)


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
