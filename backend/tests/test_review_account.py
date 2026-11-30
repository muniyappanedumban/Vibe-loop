"""Google's review account: what it may change is a short list, it only reaches its own group, and nothing signs in without its password."""
import pytest
from app import models as M, review_account as RA
from app.db import SessionLocal

PW = "Only-for-this-test-9x"      # made up here, used nowhere else
@pytest.fixture()
def acc(client):
    from app.ratelimit import limiter
    limiter.reset()
    with SessionLocal() as db: RA.create(db, "reviewer@example.test"); RA.set_password(db, PW)
    r = client.post("/auth/login", json={"email": RA.REVIEWER, "password": PW}); assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}
def uid(h):
    with SessionLocal() as db: return db.query(M.User.id).filter_by(handle=h).scalar()

def test_made_without_a_password_private_and_no_staff(client):
    with SessionLocal() as db: RA.create(db, "reviewer@example.test")
    for h in (RA.REVIEWER, *RA.FRIENDS):
        with SessionLocal() as db:
            u = db.query(M.User).filter_by(handle=h).one(); assert u.role == "creator" and u.password_hash == "!off" and u.profile["social_private"] and u.profile["hidden"] and RA.marked(db, u.id)
        for pw in ("", "!off", "off", "x"): assert client.post("/auth/login", json={"email": h, "password": pw}).status_code in (401, 422, 429)
def test_not_made_twice_and_never_over_somebody(client):
    with SessionLocal() as db:
        with pytest.raises(ValueError): RA.create(db, "riya@vibeloop.app")
        db.rollback(); RA.create(db, "reviewer@example.test")
        with pytest.raises(ValueError): RA.create(db, "another@example.test")
def test_a_handle_alone_isnt_the_account(client):
    with SessionLocal() as db:
        db.add(M.User(id="usr_fake", email="f@example.test", handle=RA.REVIEWER, name="F", role="creator", password_hash="!x")); db.commit()
        for f in (lambda: RA.set_password(db, PW), lambda: RA.off(db)):
            with pytest.raises(ValueError): f()
@pytest.mark.parametrize("pw", ["", "Short1aaaaaa", "alllowercase12345678", "NoNumberInThisOneHere"])
def test_a_weak_password_isnt_taken(client, pw):
    with SessionLocal() as db:
        RA.create(db, "reviewer@example.test")
        with pytest.raises(ValueError): RA.set_password(db, pw)
        db.rollback(); assert db.query(M.User).filter_by(handle=RA.REVIEWER).one().password_hash == "!off"
def test_a_password_never_stands_in_the_audit(client, acc):
    with SessionLocal() as db: assert not [a for a in db.query(M.Audit) if PW in (a.detail or "") or PW in a.action] and db.query(M.Audit).filter_by(action="review_account.password").count() == 1

@pytest.mark.parametrize("how", ["off", "password"])
def test_off_and_a_new_password_end_every_sign_in(client, acc, how):
    assert client.get("/me", headers=acc).status_code == 200
    with SessionLocal() as db: RA.off(db) if how == "off" else RA.set_password(db, PW + "2")
    assert client.get("/me", headers=acc).status_code == 401 and client.post("/auth/login", json={"email": RA.REVIEWER, "password": PW}).status_code == 401
    with SessionLocal() as db: assert RA.marked(db, uid(RA.REVIEWER))      # the limits stay

def test_the_use_it_is_for(client, acc):
    with SessionLocal() as db: cid = next(c.id for c in db.query(M.Conv) if uid(RA.REVIEWER) in c.members); pid = db.query(M.Post.id).filter_by(author_id=uid(RA.FRIENDS[0])).scalar()
    assert client.get("/conv", headers=acc).status_code == 200
    assert client.post(f"/conv/{cid}/messages", json={"kind": "text", "text": "hello"}, headers=acc).status_code == 200
    assert client.post("/posts", json={"kind": "thought", "text": "a test post"}, headers=acc).status_code == 200 and client.post(f"/posts/{pid}/comments", json={"text": "a comment"}, headers=acc).status_code == 200
    assert client.post("/reports", json={"target": pid, "reason": "test"}, headers=acc).status_code != 403
    assert client.post("/speakup", json={"category": "child_safety", "targetType": "none", "details": "a test of the report form"}, headers=acc).status_code == 200
    assert client.post(f"/edges/block/{uid(RA.FRIENDS[1])}", headers=acc).status_code == 200
def test_not_to_anybody_else(client, acc):
    with SessionLocal() as db:
        other = next(c.id for c in db.query(M.Conv) if uid(RA.REVIEWER) not in c.members); pid = db.query(M.Post.id).filter_by(author_id="usr_riya").first()[0]
        mixed = M.Conv(members=[uid(RA.REVIEWER), uid(RA.FRIENDS[0]), "usr_riya"], group=True, created_by="usr_riya", state={}); db.add(mixed); db.commit(); mixed = mixed.id
    for path in (f"/conv/{other}/messages", f"/conv/{mixed}/messages", f"/posts/{pid}/comments", f"/posts/{pid}/react", "/edges/follow/usr_riya", "/edges/block/usr_riya", "/edges/follow/none", "/conv", f"/posts/{pid}/share", "/sparks", "/messages/x/forward"):
        r = client.post(path, json={}, headers=acc); assert r.status_code == 403 and r.json()["detail"] == RA.NO, path
@pytest.mark.parametrize("m,path", [("POST", "/me/email/change/start"), ("POST", "/me/2fa/setup"), ("POST", "/auth/logout-all"), ("PATCH", "/me/profile"), ("PUT", "/settings"), ("POST", "/me/delete"), ("POST", "/money/tips"), ("POST", "/me/device-code"),
                                    ("POST", "/business/wallet/topup"), ("PUT", "/me/kyc"), ("POST", "/admin/money/settings"), ("DELETE", "/admin/promos/x"), ("POST", "/some/route/of/tomorrow"), ("POST", "/POSTS"), ("PUT", "/posts")])
def test_everything_else_is_refused_also_what_comes_later(client, acc, m, path):
    r = client.request(m, path, json={}, headers=acc)
    if r.status_code in (404, 405): return      # no such route: nothing runs
    assert r.status_code == 403 and r.json()["detail"] == RA.NO, (path, r.status_code)
@pytest.mark.parametrize("extra", [{"text": "hello @riya.makes"}, {"text": "hello \uff20riya.makes"}, {"tags": ["@riya.makes"]}, {"collab": "usr_riya"}, {"collab": "@riya.makes"}, {"place": "Dharmapuri"}])
def test_a_post_names_nobody(client, acc, extra):
    with SessionLocal() as db: n = db.query(M.Post).count(), db.query(M.Notice).filter_by(user_id="usr_riya").count()
    r = client.post("/posts", json={"kind": "thought", "text": "x", **extra}, headers=acc); assert r.status_code == 403 and r.json()["detail"] == RA.NO, r.text
    with SessionLocal() as db: assert (db.query(M.Post).count(), db.query(M.Notice).filter_by(user_id="usr_riya").count()) == n; pid = db.query(M.Post.id).filter_by(author_id=uid(RA.FRIENDS[0])).scalar()
    assert client.post(f"/posts/{pid}/comments", json={"text": "hi @riya.makes"}, headers=acc).status_code == 403
def test_nobody_else_is_asked(client, riya, acc):
    assert client.post("/posts", json={"kind": "thought", "text": "mine @riya.makes"}, headers=riya).status_code == 200
    with SessionLocal() as db: assert RA.frame_ok(db, "usr_riya", {"type": "party.x"}) and RA.frame_ok(db, "usr_riya", {"type": "call.invite", "to": "u1"})
def test_the_live_connection(client, acc):
    me, f = uid(RA.REVIEWER), uid(RA.FRIENDS[0])
    with SessionLocal() as db:
        mine = next(c.id for c in db.query(M.Conv) if me in c.members); other = next(c.id for c in db.query(M.Conv) if me not in c.members)
        db.add(M.Call(id="call_in", caller_id=f, callee_id=me, media="audio")); db.add(M.Call(id="call_out", caller_id="usr_riya", callee_id=me, media="audio")); db.commit()
        for msg, ok in (({"type": "call.invite", "to": f}, True), ({"type": "call.invite", "to": "usr_riya"}, False), ({"type": "call.invite"}, False), ({"type": "call.answer", "callId": "call_in"}, True), ({"type": "call.answer", "callId": "call_out"}, False),
                        ({"type": "typing", "convId": mine}, True), ({"type": "typing", "convId": other}, False), ({"type": "party.join"}, False), ({"type": "call.group.join"}, False), ({}, False)): assert RA.frame_ok(db, me, msg) is ok, msg
    from app import realtime as RT
    assert RT.handle(me, {"type": "call.invite", "to": "usr_riya", "media": "audio", "sdp": "x"})["code"] == "not_allowed"
def test_the_command_takes_no_password_from_the_command_line_or_a_pipe(client, monkeypatch, capsys):
    with SessionLocal() as db: RA.create(db, "reviewer@example.test")
    assert RA.main(["password", PW]) == 2 and RA.main([]) == 2
    import io; monkeypatch.setattr("sys.stdin", io.StringIO(PW + "\n" + PW)); assert RA.main(["password"]) == 1 and PW not in capsys.readouterr().out
