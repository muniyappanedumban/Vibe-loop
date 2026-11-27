"""EM-17-044 temporary deactivation: hidden like a suspended account, every device signed out, back on next sign-in;
a staff suspension is never lifted by signing in."""
from app import models as M
from app.db import SessionLocal
from app.seed import DEMO_PASSWORD
from tests.conftest import login


def me(c, h): return c.get("/me", headers=h).json()

def test_deactivate_hide_and_come_back(client, riya):
    u1 = login(client, "u1@demo.vibeloop.app"); handle = me(client, riya)["handle"]
    uid = me(client, riya)["id"]
    assert client.get(f"/users/{uid}/posts", headers=u1).status_code == 200
    assert client.post("/me/deactivate", headers=riya, json={"confirm": "@someone", "password": DEMO_PASSWORD}).status_code == 400
    assert client.post("/me/deactivate", headers=riya, json={"confirm": handle, "password": "wrong"}).status_code == 401
    r = client.post("/me/deactivate", headers=riya, json={"confirm": handle, "password": DEMO_PASSWORD}); assert r.json()["deactivated"]
    assert client.get("/me", headers=riya).status_code in (401, 403)                     # signed out everywhere
    with SessionLocal() as db:
        u = db.query(M.User).filter_by(handle=handle).one(); assert u.suspended and (u.settings or {}).get("deactivatedAt")
    assert client.get(f"/users/{uid}/posts", headers=u1).status_code == 404             # hidden like a suspended account
    assert client.get(f"/users/lookup?handle={handle}", headers=u1).status_code == 404
    back = client.post("/auth/login", json={"email": "riya@vibeloop.app", "password": DEMO_PASSWORD})
    assert back.status_code == 200
    with SessionLocal() as db:
        u = db.query(M.User).filter_by(handle=handle).one(); assert not u.suspended and "deactivatedAt" not in (u.settings or {})
        assert db.query(M.SecurityEvent).filter_by(user_id=u.id, kind="account_reactivated").count() == 1

def test_staff_suspension_is_not_lifted_by_sign_in(client, riya, admin):
    handle = me(client, riya)["handle"]; uid = me(client, riya)["id"]
    client.post("/me/deactivate", headers=riya, json={"confirm": handle, "password": DEMO_PASSWORD})
    client.patch(f"/admin/users/{uid}", headers=admin, json={"suspended": True})
    assert client.post("/auth/login", json={"email": "riya@vibeloop.app", "password": DEMO_PASSWORD}).status_code in (403, 200)
    with SessionLocal() as db:
        u = db.get(M.User, uid); assert u.suspended                                     # staff suspension stays

def test_staff_cannot_self_deactivate(client, admin):
    assert client.post("/me/deactivate", headers=admin, json={"confirm": me(client, admin)["handle"], "password": DEMO_PASSWORD}).status_code == 409
