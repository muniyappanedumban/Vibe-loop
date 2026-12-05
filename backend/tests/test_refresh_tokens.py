"""EM-20-006 refresh-token rotation: sign-in returns a refresh token; refreshing rotates it; reusing an old one ends the
session (theft detection); sign-out-everywhere and garbage tokens are refused; secrets never stored."""
from app import models as M
from app.db import SessionLocal
from app.seed import DEMO_PASSWORD

def signin(client): return client.post("/auth/login", json={"email": "admin@vibeloop.app", "password": DEMO_PASSWORD}).json()


def test_rotation_and_reuse_detection(client):
    s = signin(client); rt1 = s["refreshToken"]; assert rt1 and rt1.count(".") == 2
    r = client.post("/auth/refresh", json={"refreshToken": rt1}).json(); rt2 = r["refreshToken"]
    assert rt2 != rt1 and client.get("/me", headers={"Authorization": f"Bearer {r['token']}"}).status_code == 200
    r3 = client.post("/auth/refresh", json={"refreshToken": rt2}).json(); rt3 = r3["refreshToken"]
    assert client.post("/auth/refresh", json={"refreshToken": rt1}).status_code == 401        # old token replayed → session ended
    assert client.post("/auth/refresh", json={"refreshToken": rt3}).status_code == 401        # the thief's AND the owner's copy stop working
    assert client.get("/me", headers={"Authorization": f"Bearer {r3['token']}"}).status_code == 401
    with SessionLocal() as db:
        uid = db.query(M.User).filter_by(email="admin@vibeloop.app").one().id
        assert db.query(M.SecurityEvent).filter_by(user_id=uid, kind="refresh_token_reuse").count() == 1
        assert rt3.split(".")[2] not in str([k.value for k in db.query(M.KV).filter_by(ns="refresh")])   # only hashes stored

def test_garbage_and_forged_tokens_do_nothing(client):
    s = signin(client); sid = s["refreshToken"].split(".")[0]
    for bad in ("x" * 30, f"{sid}.1.not-the-secret-at-all-xxxx", f"{sid}.0.whatever-whatever-whatever"):
        r = client.post("/auth/refresh", json={"refreshToken": bad}); assert r.status_code == 401 and r.json()["code"] == "session_ended"   # the app signs out on this code only
    assert client.post("/auth/refresh", json={"refreshToken": s["refreshToken"]}).status_code == 200   # a forged guess didn't revoke the real session

def test_signout_everywhere_kills_refresh(client):
    s = signin(client); h = {"Authorization": f"Bearer {s['token']}"}
    with SessionLocal() as db:
        u = db.query(M.User).filter_by(email="admin@vibeloop.app").one(); u.token_version = (u.token_version or 0) + 1; db.commit()
    assert client.post("/auth/refresh", json={"refreshToken": s["refreshToken"]}).status_code == 401

def test_racing_refreshes_get_the_same_pair(client):
    s = signin(client); rt1 = s["refreshToken"]
    a = client.post("/auth/refresh", json={"refreshToken": rt1}).json()
    b = client.post("/auth/refresh", json={"refreshToken": rt1})                  # the second tab, a moment later
    assert b.status_code == 200 and b.json()["refreshToken"] == a["refreshToken"]   # same new pair, no logout
    assert client.post("/auth/refresh", json={"refreshToken": a["refreshToken"]}).status_code == 200

def _later(rt, ms=3_600_000):
    """As if the last renewal (and what was seen of the session since) were an hour ago."""
    with SessionLocal() as db:
        sid = rt.split(".")[0]; k = db.get(M.KV, ("refresh", sid)); k.value = {**k.value, "rotAt": k.value["rotAt"] - ms}; db.get(M.AuthSession, sid).last_seen -= ms; db.commit()

def test_an_answer_that_never_arrived_is_not_a_theft(client):
    rt1 = signin(client)["refreshToken"]; lost = client.post("/auth/refresh", json={"refreshToken": rt1}).json(); _later(rt1)
    again = client.post("/auth/refresh", json={"refreshToken": rt1}); assert again.status_code == 200 and again.json()["refreshToken"] == lost["refreshToken"]
    assert client.get("/me", headers={"Authorization": f"Bearer {again.json()['token']}"}).status_code == 200

def test_the_old_code_after_the_new_pair_was_used_is_a_theft(client):
    rt1 = signin(client)["refreshToken"]; new = client.post("/auth/refresh", json={"refreshToken": rt1}).json()
    assert client.get("/me", headers={"Authorization": f"Bearer {new['token']}"}).status_code == 200      # at once: the once-a-minute write must not hide it
    _later(rt1); assert client.post("/auth/refresh", json={"refreshToken": rt1}).status_code == 401
    assert client.post("/auth/refresh", json={"refreshToken": new["refreshToken"]}).status_code == 401

def test_reuse_detected_after_many_rotations(client):
    s = signin(client); first = s["refreshToken"]; cur = first
    from app.ratelimit import limiter
    for _ in range(15): limiter.reset(); cur = client.post("/auth/refresh", json={"refreshToken": cur}).json()["refreshToken"]   # spread over a month in real life
    assert client.post("/auth/refresh", json={"refreshToken": first}).status_code == 401      # generation 1, 15 rotations ago
    assert client.post("/auth/refresh", json={"refreshToken": cur}).status_code == 401        # family revoked

def test_every_sign_in_path_issues_a_refresh_token(client, riya):
    """Password, OTP code, sign-up codes, device code and MFA go through sign_in_or_challenge / start_session + issue;
    the email-change confirm (which signs the person back in) now does too."""
    s = client.post("/me/email/change/start", headers=riya, json={"newEmail": "riya.rt@example.com"}).json()
    r = client.post("/me/email/change/confirm", headers=riya, json={"currentCode": s["demoCodes"]["current"], "newCode": s["demoCodes"]["new"]}).json()
    assert r["refreshToken"] and client.post("/auth/refresh", json={"refreshToken": r["refreshToken"]}).status_code == 200
    import inspect
    from app import routes_identity, routes_device_login, auth_otp
    for mod in (routes_identity, routes_device_login, auth_otp):
        assert "sign_in_or_challenge(" in inspect.getsource(mod), mod.__name__
