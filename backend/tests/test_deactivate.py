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
    assert client.post("/me/deactivate", headers=riya, json={"confirm": handle, "password": "wrong"}).status_code == 403
    r = client.post("/me/deactivate", headers=riya, json={"confirm": handle, "password": DEMO_PASSWORD}); assert r.json()["deactivated"]
    assert client.get("/me", headers=riya).status_code in (401, 403)                     # signed out everywhere
    with SessionLocal() as db:
        u = db.query(M.User).filter_by(handle=handle).one(); assert u.suspended and (u.settings or {}).get("_deactivatedAt")
    assert client.get(f"/users/{uid}/posts", headers=u1).status_code == 404             # hidden like a suspended account
    assert client.get(f"/users/lookup?handle={handle}", headers=u1).status_code == 404
    back = client.post("/auth/login", json={"email": "riya@vibeloop.app", "password": DEMO_PASSWORD})
    assert back.status_code == 200
    with SessionLocal() as db:
        u = db.query(M.User).filter_by(handle=handle).one(); assert not u.suspended and "_deactivatedAt" not in (u.settings or {})
        assert db.query(M.SecurityEvent).filter_by(user_id=u.id, kind="account_reactivated").count() == 1

def test_staff_suspension_is_not_lifted_by_sign_in(client, riya, admin):
    handle = me(client, riya)["handle"]; uid = me(client, riya)["id"]
    client.post("/me/deactivate", headers=riya, json={"confirm": handle, "password": DEMO_PASSWORD})
    client.patch(f"/admin/users/{uid}", headers=admin, json={"suspended": True})
    assert client.post("/auth/login", json={"email": "riya@vibeloop.app", "password": DEMO_PASSWORD}).status_code == 403
    with SessionLocal() as db:
        u = db.get(M.User, uid); assert u.suspended                                     # staff suspension stays

def test_staff_cannot_self_deactivate(client, admin):
    assert client.post("/me/deactivate", headers=admin, json={"confirm": me(client, admin)["handle"], "password": DEMO_PASSWORD}).status_code == 409


# ---------- a staff suspension always wins ----------
import pytest
from app import routes_deactivate as D


def u_of(**kw): return M.User(id="x", handle="@x", email="x@x", name="x", role="creator", settings=kw, suspended=False)


def test_unit_marker_cannot_come_from_a_client_key():
    u = u_of(deactivatedAt=1); u.suspended = True
    assert D.refused(u) and not D.is_deactivated(u)


def test_unit_any_later_suspension_ends_the_marker():
    u = u_of(); u.suspended = True; u.settings = {**u.settings, D.KEY: 5}
    assert D.is_deactivated(u) and not D.refused(u)
    u.suspended = True                                                                  # e.g. Speak Up or risk: no suspendedAt
    assert D.refused(u) and D.KEY not in u.settings


def test_unit_staff_lifting_it_leaves_nothing_behind():
    u = u_of(); u.suspended = True; u.settings = {D.KEY: 5}; u.suspended = False; u.suspended = True
    assert D.refused(u)


def test_unit_admin_json_tells_staff_the_truth():
    from app.serial import user_admin_json
    u = u_of(); u.suspended = True; u.settings = {D.KEY: 5}; j = user_admin_json(u); assert j["deactivated"] is True and j["suspended"] is False
    u.suspended = True; j = user_admin_json(u); assert j["deactivated"] is False and j["suspended"] is True


def off(client, riya): assert client.post("/me/deactivate", headers=riya, json={"confirm": me(client, riya)["handle"], "password": DEMO_PASSWORD}).status_code == 200
def sign_in(client): return client.post("/auth/login", json={"email": "riya@vibeloop.app", "password": DEMO_PASSWORD})


def staff(how, uid):
    """Exactly what each staff path does to the row."""
    with SessionLocal() as db:
        u = db.get(M.User, uid); u.suspended = True
        if how == "admin": u.settings = {**(u.settings or {}), "suspendedAt": M.now_ms()}
        else: u.token_version = (u.token_version or 0) + 1                              # Speak Up, risk: no suspendedAt
        db.commit()


@pytest.mark.parametrize("first", ["deactivated", "planted key"])
@pytest.mark.parametrize("how", ["admin", "speakup or risk"])
def test_sign_in_never_lifts_a_staff_suspension(client, riya, first, how):
    uid = me(client, riya)["id"]
    if first == "deactivated": off(client, riya)
    else: client.put("/settings", headers=riya, json={"deactivatedAt": 1, "_deactivatedAt": 1})
    staff(how, uid); assert sign_in(client).status_code == 403
    with SessionLocal() as db: assert db.get(M.User, uid).suspended


def test_the_server_key_cannot_be_written_or_read(client, riya):
    client.put("/settings", headers=riya, json={"_deactivatedAt": 1, "theme": "x"})
    with SessionLocal() as db: assert "_deactivatedAt" not in (db.get(M.User, me(client, riya)["id"]).settings or {})


def test_back_with_google(client, riya, admin, monkeypatch):
    from app import google_signin as G
    from tests import test_google_signin as TG
    monkeypatch.setattr(G, "_keys", lambda force=False: {"k1": TG.KEY.public_key()}); TG.on(client, admin)
    with SessionLocal() as db:   # the seed's second account on this address (usr_riya_chat) is active, and Google picks an active one first
        if x := db.get(M.User, "usr_riya_chat"): x.email = "riya.chat@example.com"; db.commit()
    uid = me(client, riya)["id"]; off(client, riya)
    staff("speakup or risk", "usr_riya_chat")   # the seed's second account on this email is active and Google would pick it first
    r = client.post("/auth/google", json={"idToken": TG.tok()}); assert r.status_code == 200, r.text
    with SessionLocal() as db: assert not db.get(M.User, uid).suspended
    staff("speakup or risk", uid); assert client.post("/auth/google", json={"idToken": TG.tok()}).status_code == 403


def test_a_wrong_password_does_not_look_like_being_signed_out(client, riya):
    r = client.post("/me/deactivate", headers=riya, json={"confirm": me(client, riya)["handle"], "password": "wrong"})
    assert r.status_code == 403 and client.get("/me", headers=riya).status_code == 200     # 401 would make the app sign out


def test_a_suspension_landing_mid_request_is_not_overwritten(client, riya, monkeypatch):
    """Staff suspend after /me/deactivate has loaded the row and checked the password, before it saves."""
    uid = me(client, riya)["id"]; handle = me(client, riya)["handle"]; real = D.verify_password
    monkeypatch.setattr(D, "verify_password", lambda *a: real(*a) and (staff("speakup or risk", uid) or True))
    assert client.post("/me/deactivate", headers=riya, json={"confirm": handle, "password": DEMO_PASSWORD}).status_code == 403
    with SessionLocal() as db: u = db.get(M.User, uid); assert u.suspended and D.refused(u)


def test_a_suspension_landing_during_sign_in_is_not_lifted(client, riya):
    uid = me(client, riya)["id"]; off(client, riya)
    import fastapi
    with SessionLocal() as db:
        u = db.get(M.User, uid); assert D.is_deactivated(u)                             # loaded before staff act
        staff("speakup or risk", uid)
        with pytest.raises(fastapi.HTTPException): D.reactivate(db, u, "password")
        db.rollback()
    with SessionLocal() as db: assert db.get(M.User, uid).suspended


def test_deactivated_shares_the_pending_deletion_hiding(client, riya):     # vibeloop1, 30 Nov: one hiding for both
    from app.v2common import blocked_between, pending_deletion_ids
    u2 = login(client, "u2@demo.vibeloop.app"); handle = me(client, riya)["handle"]; uid = me(client, riya)["id"]
    with SessionLocal() as db:
        if not db.get(M.Edge, (uid, "follow", "u1")): db.add(M.Edge(user_id=uid, kind="follow", target="u1")); db.commit()
    assert any(x["id"] == uid for x in client.get("/users/u1/followers", headers=u2).json()["items"])
    client.post("/me/deactivate", headers=riya, json={"confirm": handle, "password": DEMO_PASSWORD})
    with SessionLocal() as db: assert uid in pending_deletion_ids(db) and blocked_between(db, "u2", uid)
    assert all(x["id"] != uid for x in client.get("/users/u1/followers", headers=u2).json()["items"])     # lists: only the shared hiding covers these
    assert uid not in [x["id"] for x in client.get("/search", params={"q": "riya"}, headers=u2).json()["people"]]
    assert client.post("/auth/login", json={"email": "riya@vibeloop.app", "password": DEMO_PASSWORD}).status_code == 200
    with SessionLocal() as db: assert uid not in pending_deletion_ids(db) and not blocked_between(db, "u2", uid)
    assert any(x["id"] == uid for x in client.get("/users/u1/followers", headers=u2).json()["items"])


def test_a_renewed_token_is_not_a_fresh_sign_in(client, riya):     # vibeloop3 D2: a new iat from a refresh doesn't count as proof
    import jwt, time
    from app.config import JWT_SECRET
    from app.security import decode_access
    tok = client.post("/auth/login", json={"email": "riya@vibeloop.app", "password": DEMO_PASSWORD}).json()["token"]
    c = decode_access(tok); c["iat"] = int(time.time()); c["auth"] = int(time.time()) - 3600     # made just now, proved an hour ago
    h = {"Authorization": "Bearer " + jwt.encode(c, JWT_SECRET, "HS256")}
    assert client.post("/me/deactivate", headers=h, json={"confirm": me(client, h)["handle"]}).status_code == 403
    c["auth"] = int(time.time()) - 60
    h = {"Authorization": "Bearer " + jwt.encode(c, JWT_SECRET, "HS256")}
    assert client.post("/me/deactivate", headers=h, json={"confirm": me(client, h)["handle"]}).status_code == 200
