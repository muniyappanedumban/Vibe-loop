"""ONE LIST 192: decoy PIN (designed with vibeloop5). OFF by default; a decoy session doesn't see locked chats anywhere it
looks; the answers never tell; refresh keeps it; leaving needs a full sign-in; nothing is wiped."""
from app import models as M
from app.db import SessionLocal
from app.seed import DEMO_PASSWORD
from tests.test_v5 import set_features
from tests.test_v6 import recv_until

PW = {"email": "riya@vibeloop.app", "password": DEMO_PASSWORD}


def signin(client):
    r = client.post("/auth/login", json=PW).json(); return {"Authorization": "Bearer " + r["token"]}, r


def lock(cid="cv_u1", uid="usr_riya"):
    with SessionLocal() as db:
        c = db.get(M.Conv, cid); st = {k: dict(v) for k, v in (c.state or {}).items()}; st[uid] = {**st.get(uid, {}), "locked": True}; c.state = st; db.commit()


def ids(client, h): return [c["id"] for c in client.get("/conv", headers=h).json()]


def test_off_by_default(client):
    h, _ = signin(client)
    assert client.put("/me/duress-pin", headers=h, json={"pin": "2468"}).status_code == 403
    assert client.post("/me/duress", headers=h, json={"pin": "2468"}).status_code == 403


def test_decoy_session_hides_locked_chats_and_says_nothing(client, admin):
    set_features(client, admin, duressPin=True); lock()
    real, _ = signin(client)
    assert client.put("/me/duress-pin", headers=real, json={"pin": "2468"}).json() == {"ok": True}
    with SessionLocal() as db: v = db.get(M.KV, ("duress", "usr_riya")).value; assert "2468" not in str(v) and len(v["hash"]) == 64
    other, _ = signin(client)                                   # the phone being forced open
    assert "cv_u1" in ids(client, other)
    wrong = client.post("/me/duress", headers=other, json={"pin": "1111"}); right = client.post("/me/duress", headers=other, json={"pin": "2468"})
    assert wrong.status_code == right.status_code == 200 and wrong.json() == right.json() == {"ok": True}      # the same answer either way
    assert "cv_u1" not in ids(client, other) and "cv_u1" in ids(client, real)          # only this session is a decoy
    assert client.get("/conv/cv_u1/messages", headers=other).status_code == 404
    assert client.post("/conv/cv_u1/messages", headers=other, json={"text": "x"}).status_code == 404
    assert "cv_u1" not in str(client.get("/search/messages", params={"q": "a"}, headers=other).json())
    assert "decoy" not in str(client.get("/me", headers=other).json()).lower()
    # from the decoy session the PIN can't be changed or removed, and the answer doesn't say so
    assert client.put("/me/duress-pin", headers=other, json={"pin": "9999"}).json() == {"ok": True}
    assert client.delete("/me/duress-pin", headers=other).json() == {"ok": True}
    with SessionLocal() as db: assert db.get(M.KV, ("duress", "usr_riya")).value["hash"] == v["hash"]
    with SessionLocal() as db: assert db.get(M.Conv, "cv_u1") is not None                 # nothing wiped
    again, _ = signin(client); assert "cv_u1" in ids(client, again)                       # a full sign-in is a normal session


def test_refresh_keeps_the_decoy(client, admin):
    set_features(client, admin, duressPin=True); lock()
    real, _ = signin(client); client.put("/me/duress-pin", headers=real, json={"pin": "2468"})
    h, r = signin(client); client.post("/me/duress", headers=h, json={"pin": "2468"})
    n = client.post("/auth/refresh", json={"refreshToken": r["refreshToken"]})
    if n.status_code == 200:
        assert "cv_u1" not in ids(client, {"Authorization": "Bearer " + n.json()["token"]})


def test_setting_needs_a_fresh_sign_in(client, admin, monkeypatch):
    set_features(client, admin, duressPin=True); h, _ = signin(client)
    from app import duress
    monkeypatch.setattr(duress, "proved_within", lambda a, s: False)
    assert client.put("/me/duress-pin", headers=h, json={"pin": "2468"}).status_code == 403


def test_sign_out_others_is_opt_in_and_once_an_hour(client, admin):
    set_features(client, admin, duressPin=True)
    real, _ = signin(client); client.put("/me/duress-pin", headers=real, json={"pin": "2468", "signOutOthers": True})
    other, _ = signin(client); third, _ = signin(client)
    client.post("/me/duress", headers=other, json={"pin": "2468"})
    assert client.get("/me", headers=real).status_code == 401 and client.get("/me", headers=third).status_code == 401 and client.get("/me", headers=other).status_code == 200
    fresh, _ = signin(client); client.post("/me/duress", headers=other, json={"pin": "2468"})
    assert client.get("/me", headers=fresh).status_code == 200                           # not again within the hour


def test_realtime_frames_of_hidden_chats_stop(client, admin):
    set_features(client, admin, duressPin=True); lock()
    real, _ = signin(client); client.put("/me/duress-pin", headers=real, json={"pin": "2468"})
    h, r = signin(client); client.post("/me/duress", headers=h, json={"pin": "2468"})
    from tests.conftest import login
    u1 = login(client, "u1@demo.vibeloop.app")
    with client.websocket_connect(f"/ws?token={r['token']}") as ws:
        recv_until(ws, "hello")
        client.post("/conv/cv_u1/messages", headers=u1, json={"text": "secret"})
        ws.send_json({"type": "ping"}); f = ws.receive_json()
        assert f["type"] == "pong"                                                       # the message frame never came first
