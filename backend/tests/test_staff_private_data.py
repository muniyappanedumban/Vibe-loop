"""EM-19-033 / EM-12-062: no admin role — not even the owner — can read private message text through the admin API by
default. We plant a unique phrase in a Hush chat, then call every parameter-free GET under /admin/ as the owner and as a
platform admin and check the phrase never comes back (stats and counts are fine; content is not)."""
from fastapi.routing import APIRoute
from app.main import app
from tests.conftest import login

SECRET = "zq7-private-phrase-913"

def admin_gets():
    out = []
    def walk(items):
        for r in items:
            if isinstance(r, APIRoute) or (getattr(r, "endpoint", None) and getattr(r, "methods", None)):
                if "GET" in r.methods and r.path.startswith("/admin/") and "{" not in r.path: out.append(r.path)
            elif hasattr(r, "effective_candidates"): walk(r.effective_candidates())
    walk(app.routes); return sorted(set(out))

def test_no_admin_route_returns_private_messages(client, riya):
    assert client.post("/chats/c1/messages", headers=riya, json={"text": SECRET}).status_code == 200
    assert client.post("/conv/cv_u1/messages", headers=riya, json={"text": SECRET}).status_code == 200
    assert SECRET in client.post("/chats/c1/messages", headers=riya, json={"text": "ping"}).text          # the phrase really is stored and readable by its owner
    from app.db import SessionLocal
    from app import models as M
    with SessionLocal() as db:                                           # a platform admin (super_admin) besides the owner account
        u = db.get(M.User, client.get("/me", headers=login(client, "u1@demo.vibeloop.app")).json()["id"]); u.role = "super_admin"; db.commit()
    paths = admin_gets(); assert len(paths) > 100
    leaks = []
    for who in ("admin@vibeloop.app", "u1@demo.vibeloop.app"):
        h = login(client, who)
        for p in paths:
            r = client.get(p, headers=h)
            if SECRET in r.text: leaks.append(f"{who} {p}")
    assert not leaks, leaks
