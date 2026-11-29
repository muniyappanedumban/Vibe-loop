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


# ---------- the routes with parameters: every one is asked with every kind of real id ----------
DESIGNED = set()   # a route that may show message text must be named here with its reason; none today


def admin_param_gets():
    out = []
    def walk(items):
        for r in items:
            if hasattr(r, "effective_candidates"): c = r.effective_candidates; walk(c() if callable(c) else c)
            elif getattr(r, "methods", None) and "GET" in r.methods and r.path.startswith("/admin/") and "{" in r.path: out.append(r.path)
    walk(app.routes); return sorted(set(out))


def real_ids(client, admin):
    """One id of every kind a staff page can be opened with, the private message's own among them."""
    from app.db import SessionLocal, Base
    from app import models as M
    from sqlalchemy import String, select
    with SessionLocal() as db:
        ids = {"usr_riya", "u1", "cv_u1", "c1", "base", "IN", "en", "hi", "social", "chat"}
        ids |= set(db.scalars(select(M.ChatMsg.id).where(M.ChatMsg.text == SECRET))) | set(db.scalars(select(M.Message.id).where(M.Message.text == SECRET)))
        for t in Base.metadata.sorted_tables:
            pk = list(t.primary_key.columns)
            if len(pk) == 1: ids |= {str(x) for x in db.scalars(select(pk[0]).limit(1))}
    mid = next(i for i in ids if i.startswith("cm"))
    r = client.post("/admin/speakup/legal-order", headers=admin, json={"authority": "Test court", "reference": "R-1", "orderDate": "2026-11-29", "targetType": "message", "targetId": mid})
    assert r.status_code == 200, r.text
    return sorted(ids | {r.json()["id"], mid})


def test_no_admin_route_with_parameters_returns_private_messages(client, riya, admin):
    import itertools, re
    assert client.post("/chats/c1/messages", headers=riya, json={"text": SECRET}).status_code == 200
    assert client.post("/conv/cv_u1/messages", headers=riya, json={"text": SECRET}).status_code == 200
    ids = real_ids(client, admin); paths = admin_param_gets(); assert len(paths) >= 34, len(paths)
    client = type(client)(app, raise_server_exceptions=False); leaks, opened = [], set()
    for p in paths:
        names = re.findall(r"\{[^}]+\}", p)
        for combo in (itertools.product(ids, repeat=1) if len(names) == 1 else itertools.product(ids[:12] + [i for i in ids if i.startswith("cm")], repeat=len(names))):
            u = p
            for n, v in zip(names, combo): u = u.replace(n, v, 1)
            for q in ("", "?reason=Access request 12"):
                r = client.get(u + q, headers=admin)
                if r.status_code == 200: opened.add(p)
                if SECRET in r.text and p not in DESIGNED: leaks.append(u)
    print("never opened with any id:", sorted(set(paths) - opened))
    assert not leaks, leaks[:20]
    assert {"/admin/privacy/users/{uid}/export", "/admin/speakup/{tid}"} <= opened, "the two known ways to message text were not reached"
