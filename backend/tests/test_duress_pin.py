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
    # the random hex salt/hash can contain "2468" by chance (seen on CI 3 Dec), so look for the PIN in every other field
    with SessionLocal() as db: v = db.get(M.KV, ("duress", "usr_riya")).value
    assert "2468" not in str({k: x for k, x in v.items() if k not in ("salt", "hash")}) and len(v["hash"]) == 64 and v["hash"] != "2468"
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
        ws.send_json({"type": "ping"}); seen = []
        while True:                                                                      # frames up to the pong: none about the hidden chat
            f = ws.receive_json()
            if f["type"] == "pong": break
            seen.append(f)
        from app.duress import conv_of
        assert all(conv_of(f) != "cv_u1" for f in seen), seen


def test_hidden_chat_push_and_notices_skip_the_decoy_phone(client, admin):
    """vibeloop5 #1 #2: pure parts, no Postgres JSON needed."""
    from app import duress as D
    from types import SimpleNamespace as NS
    set_features(client, admin, duressPin=True); lock()
    with SessionLocal() as db:
        db.merge(M.KV(ns="duressS", key="ses_decoy", value={"at": 1})); db.commit()
        toks = [NS(session_id="ses_decoy"), NS(session_id="ses_real"), NS(session_id=None)]
        kept = D.push_tokens(db, "usr_riya", toks, {"route": "ChatRoom", "params": {"id": "cv_u1"}})
        assert [t.session_id for t in kept] == ["ses_real", None]     # ses_decoy isn't a live AuthSession here, so no live decoy: the old token keeps getting it
        assert len(D.push_tokens(db, "usr_riya", toks, {"route": "Post", "params": {"id": "p1"}})) == 3     # not about a chat
    assert D.conv_of({"type": "notice.new", "notice": {"route": "ChatRoom", "params": {"id": "c9"}}}) == "c9"
    assert D.conv_of({"type": "receipt", "convId": "c8"}) == "c8" and D.conv_of({"message": {"convId": "c7"}}) == "c7" and D.conv_of({"type": "presence"}) is None


def test_duress_events_never_reach_the_admin_audit(client, admin):
    set_features(client, admin, duressPin=True)
    real, _ = signin(client); client.put("/me/duress-pin", headers=real, json={"pin": "2468"})
    with SessionLocal() as db:
        assert not db.query(M.Audit).filter(M.Audit.action.like("duress%")).count()
        assert db.get(M.KV, ("duressL", "usr_riya")).value["events"][-1]["what"] == "set"


def test_a_session_that_ends_takes_its_mark(client, admin):
    from app.session_end import end
    with SessionLocal() as db:
        db.merge(M.KV(ns="duressS", key="ses_gone", value={"at": 1})); db.commit()
        s = db.query(M.AuthSession).filter_by(user_id="usr_riya", revoked_at=None).first()
        if s:
            db.merge(M.KV(ns="duressS", key=s.id, value={"at": 1})); db.commit()
            end(db, "usr_riya", sids=[s.id], tell=False); db.commit()
            assert db.get(M.KV, ("duressS", s.id)) is None


def test_an_old_token_without_a_session_is_hidden_while_a_decoy_is_live(client, admin):
    from app import duress as D
    from types import SimpleNamespace as NS
    set_features(client, admin, duressPin=True); lock()
    h, r = signin(client)
    with SessionLocal() as db:
        sid = db.query(M.AuthSession).filter_by(user_id="usr_riya", revoked_at=None).order_by(M.AuthSession.created_at.desc()).first().id
        db.merge(M.KV(ns="duressS", key=sid, value={"at": 1})); db.commit()
        kept = D.push_tokens(db, "usr_riya", [NS(session_id=None), NS(session_id="ses_other")], {"route": "ChatRoom", "params": {"id": "cv_u1"}})
        assert [t.session_id for t in kept] == ["ses_other"]


def test_a_pin_stored_before_the_server_secret_still_works_and_gets_it(client, admin):
    import os
    from app import duress as D
    set_features(client, admin, duressPin=True); lock()
    salt = os.urandom(16); old = D._hash("2468", salt).hex()
    with SessionLocal() as db: db.merge(M.KV(ns="duress", key="usr_riya", value={"salt": salt.hex(), "hash": old, "signOutOthers": False})); db.commit()
    row = lambda: SessionLocal().get(M.KV, ("duress", "usr_riya")).value  # noqa: E731
    for pin, hidden in (("1111", False), ("2468", True), ("2468", True)):
        h, _ = signin(client); assert client.post("/me/duress", headers=h, json={"pin": pin}).json() == {"ok": True}
        assert ("cv_u1" not in ids(client, h)) is hidden and (row()["hash"] != old) is hidden
    assert row()["key"].startswith("enc:")
    real, _ = signin(client); client.put("/me/duress-pin", headers=real, json={"pin": "1357"}); v = row()
    assert v["hash"] != D._hash("1357", bytes.fromhex(v["salt"])).hex()      # the row alone isn't enough to try PINs


def test_a_pin_survives_a_new_server_key(client, admin, monkeypatch):
    from cryptography.fernet import Fernet
    from app import crypto_store as K, duress as D
    set_features(client, admin, duressPin=True); lock()
    old, new = Fernet.generate_key().decode(), Fernet.generate_key().decode()
    try:
        monkeypatch.setenv("MASTER_KEY", old); K.reset(); D._dummy_key.cache_clear()
        real, _ = signin(client); client.put("/me/duress-pin", headers=real, json={"pin": "2468"})
        monkeypatch.setenv("MASTER_KEY", new); monkeypatch.setenv("MASTER_KEY_PREVIOUS", old); K.reset(); D._dummy_key.cache_clear()
        h, _ = signin(client); client.post("/me/duress", headers=h, json={"pin": "2468"}); assert "cv_u1" not in ids(client, h)
        with SessionLocal() as db:      # what the re-encrypt job does to every stored value; then the old key goes
            r = db.get(M.KV, ("duress", "usr_riya")); r.value = {**r.value, "key": K.rotate(r.value["key"])}; db.commit()
        monkeypatch.delenv("MASTER_KEY_PREVIOUS"); K.reset(); D._dummy_key.cache_clear()
        h, _ = signin(client); client.post("/me/duress", headers=h, json={"pin": "2468"}); assert "cv_u1" not in ids(client, h)
    finally: monkeypatch.undo(); K.reset(); D._dummy_key.cache_clear()


def test_the_phone_checked_the_pin_itself(client, admin):
    """The app keeps its PINs on the phone: no PIN is sent, and it works while the switch is off, because the phone loads nothing until it did."""
    lock(); real, _ = signin(client); other, _ = signin(client); assert "cv_u1" in ids(client, other)
    assert client.post("/me/duress", headers=other, json={"here": True}).json() == {"ok": True}
    assert "cv_u1" not in ids(client, other) and "cv_u1" in ids(client, real)
    client.post("/me/duress", headers=other, json={"here": True, "signOutOthers": True}); assert client.get("/me", headers=real).status_code == 200     # never chosen beforehand


def test_signing_out_others_is_chosen_beforehand_without_sending_a_pin(client, admin, monkeypatch):
    set_features(client, admin, duressPin=True); real, _ = signin(client); other, _ = signin(client); choose = {"signOutOthers": True}
    monkeypatch.setattr("app.duress.proved_within", lambda *a: False); assert client.put("/me/duress-pin", headers=real, json=choose).status_code == 403
    monkeypatch.setattr("app.duress.proved_within", lambda *a: True); assert client.put("/me/duress-pin", headers=real, json=choose).status_code == 200
    assert client.post("/me/duress", headers=other, json={"here": True}).status_code == 200
    assert client.get("/me", headers=real).status_code == 401 and client.get("/me", headers=other).status_code == 200
    fresh, _ = signin(client); client.post("/me/duress", headers=other, json={"here": True}); assert client.get("/me", headers=fresh).status_code == 200      # not again within the hour
    assert client.post("/me/duress", headers=fresh, json={}).status_code == 422
    monkeypatch.setattr("app.duress.proved_within", lambda *a: False); assert client.put("/me/duress-pin", headers=fresh, json={"signOutOthers": False}).status_code == 200      # off needs no fresh sign-in
    with SessionLocal() as db: assert db.get(M.KV, ("duress", "usr_riya")).value["signOutOthers"] is False
    set_features(client, admin, duressPin=False); assert client.put("/me/duress-pin", headers=fresh, json={"signOutOthers": False}).status_code == 200 and client.put("/me/duress-pin", headers=fresh, json=choose).status_code == 403
