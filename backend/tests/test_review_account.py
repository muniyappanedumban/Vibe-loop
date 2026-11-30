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
    r = client.post("/auth/login", json={"email": handle(0), "password": PW}); assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}
def group():
    """The reviewer, then the friends."""
    with SessionLocal() as db: return [k.key for k in sorted(db.query(M.KV).filter_by(ns=RA.NS), key=lambda k: (k.value["kind"] != "reviewer", k.key))]
class Who:
    def __getitem__(self, i): return group()[i]
G = Who()
def handle(i):
    with SessionLocal() as db: return db.get(M.User, G[i]).handle

def test_made_without_a_password_private_and_no_staff(client):
    with SessionLocal() as db: RA.create(db, "reviewer@example.test")
    for h in [handle(i) for i in range(3)]:
        with SessionLocal() as db:
            u = db.query(M.User).filter_by(handle=h).one(); assert len(h) > 10 and "review" not in h and u.role == "creator" and u.password_hash == "!off" and u.profile["social_private"] and u.profile["hidden"] and RA.marked(db, u.id)
        for pw in ("", "!off", "off", "x"): assert client.post("/auth/login", json={"email": h, "password": pw}).status_code in (401, 422, 429)
def test_not_made_twice_and_never_over_somebody(client):
    with SessionLocal() as db:
        with pytest.raises(ValueError): RA.create(db, "riya@vibeloop.app")
        db.rollback(); RA.create(db, "reviewer@example.test")
        with pytest.raises(ValueError): RA.create(db, "another@example.test")
def test_a_handle_alone_isnt_the_account(client):
    with SessionLocal() as db:
        db.add(M.User(id="usr_fake", email="f@example.test", handle="@play.review", name="F", role="creator", password_hash="!x")); db.commit()
        for f in (lambda: RA.set_password(db, PW), lambda: RA.off(db)):
            with pytest.raises(ValueError): f()
@pytest.mark.parametrize("pw", ["", "Short1aaaaaa", "alllowercase12345678", "NoNumberInThisOneHere"])
def test_a_weak_password_isnt_taken(client, pw):
    with SessionLocal() as db:
        RA.create(db, "reviewer@example.test")
        with pytest.raises(ValueError): RA.set_password(db, pw)
        db.rollback(); assert db.get(M.User, G[0]).password_hash == "!off"
def test_a_password_never_stands_in_the_audit(client, acc):
    with SessionLocal() as db: assert not [a for a in db.query(M.Audit) if PW in (a.detail or "") or PW in a.action] and db.query(M.Audit).filter_by(action="review_account.password").count() == 1

@pytest.mark.parametrize("how", ["off", "password"])
def test_off_and_a_new_password_end_every_sign_in(client, acc, how):
    assert client.get("/me", headers=acc).status_code == 200
    with SessionLocal() as db: RA.off(db) if how == "off" else RA.set_password(db, PW + "2")
    assert client.get("/me", headers=acc).status_code == 401 and client.post("/auth/login", json={"email": handle(0), "password": PW}).status_code == 401
    with SessionLocal() as db: assert RA.marked(db, G[0])      # the limits stay

def test_the_use_it_is_for(client, acc):
    with SessionLocal() as db: cid = next(c.id for c in db.query(M.Conv) if G[0] in c.members); pid = db.query(M.Post.id).filter_by(author_id=G[1]).scalar()
    assert client.get("/conv", headers=acc).status_code == 200
    assert client.post(f"/conv/{cid}/messages", json={"kind": "text", "text": "hello"}, headers=acc).status_code == 200
    assert client.post("/posts", json={"kind": "thought", "text": "a test post"}, headers=acc).status_code == 200 and client.post(f"/posts/{pid}/comments", json={"text": "a comment"}, headers=acc).status_code == 200
    assert client.post("/reports", json={"target": pid, "reason": "test"}, headers=acc).status_code != 403
    assert client.post("/speakup", json={"category": "child_safety", "targetType": "none", "details": "a test of the report form"}, headers=acc).status_code == 200
    assert client.post(f"/edges/block/{G[2]}", headers=acc).status_code == 200
def test_not_to_anybody_else(client, acc):
    with SessionLocal() as db:
        other = next(c.id for c in db.query(M.Conv) if G[0] not in c.members); pid = db.query(M.Post.id).filter_by(author_id="usr_riya").first()[0]
        mixed = M.Conv(members=[G[0], G[1], "usr_riya"], group=True, created_by="usr_riya", state={}); db.add(mixed); db.commit(); mixed = mixed.id
    for path in (f"/conv/{other}/messages", f"/conv/{mixed}/messages", f"/posts/{pid}/comments", f"/posts/{pid}/react", "/edges/follow/usr_riya", f"/edges/follow/{G[1]}", "/edges/block/usr_riya", "/edges/block/none", "/conv", f"/posts/{pid}/share", "/sparks", "/messages/x/forward"):
        r = client.post(path, json={}, headers=acc); assert r.status_code == 403 and r.json()["detail"] == RA.NO, path
@pytest.mark.parametrize("m,path", [("POST", "/me/email/change/start"), ("POST", "/me/2fa/setup"), ("POST", "/auth/logout-all"), ("PATCH", "/me/profile"), ("PUT", "/settings"), ("POST", "/me/delete"), ("POST", "/money/tips"), ("POST", "/me/device-code"), ("POST", "/media"), ("POST", "/uploads"),
                                    ("POST", "/business/wallet/topup"), ("PUT", "/me/kyc"), ("POST", "/admin/money/settings"), ("DELETE", "/admin/promos/x"), ("POST", "/some/route/of/tomorrow"), ("POST", "/POSTS"), ("PUT", "/posts")])
def test_everything_else_is_refused_also_what_comes_later(client, acc, m, path):
    r = client.request(m, path, json={}, headers=acc)
    if r.status_code in (404, 405): return      # no such route: nothing runs
    assert r.status_code == 403 and r.json()["detail"] == RA.NO, (path, r.status_code)
@pytest.mark.parametrize("extra", [{"text": "hello @riya.makes"}, {"text": "hello \uff20riya.makes"}, {"tags": ["@riya.makes"]}, {"collab": "usr_riya"}, {"collab": "@riya.makes"}, {"place": "Dharmapuri"}, {"mediaUrl": "/media/x.jpg"}])
def test_a_post_names_nobody(client, acc, extra):
    with SessionLocal() as db: n = db.query(M.Post).count(), db.query(M.Notice).filter_by(user_id="usr_riya").count()
    r = client.post("/posts", json={"kind": "thought", "text": "x", **extra}, headers=acc); assert r.status_code == 403 and r.json()["detail"] == RA.NO, r.text
    with SessionLocal() as db: assert (db.query(M.Post).count(), db.query(M.Notice).filter_by(user_id="usr_riya").count()) == n; pid = db.query(M.Post.id).filter_by(author_id=G[1]).scalar()
    assert client.post(f"/posts/{pid}/comments", json={"text": "hi @riya.makes"}, headers=acc).status_code == 403
def test_nobody_else_is_asked(client, riya, acc):
    assert client.post("/posts", json={"kind": "thought", "text": "mine @riya.makes"}, headers=riya).status_code == 200
    with SessionLocal() as db: assert RA.frame_ok(db, "usr_riya", {"type": "party.x"}) and RA.frame_ok(db, "usr_riya", {"type": "call.invite", "to": "u1"})
def test_the_live_connection(client, acc):
    me, f = G[0], G[1]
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

@pytest.mark.parametrize("how", ["email code", "phone code", "google", "sign-up codes", "device code", "password"])
def test_only_the_reviewer_only_by_password_only_while_it_is_set(client, acc, how):
    def opens(i):
        with SessionLocal() as db:
            try: RA.sign_in(db, db.get(M.User, G[i]), how); return True
            except RA.HTTPException: return False
    assert opens(0) is (how == "password") and not opens(1) and not opens(2)
    with SessionLocal() as db: RA.sign_in(db, db.get(M.User, "usr_riya"), how); RA.off(db)
    assert not opens(0)
def test_a_mailed_code_opens_nothing_before_and_after_off(client, acc):
    from app.ratelimit import limiter
    def code(): limiter.reset(); return client.post("/auth/otp/request", json={"identifier": handle(0)}).json()["demoCode"]
    def use(c): limiter.reset(); return client.post("/auth/otp/verify", json={"identifier": handle(0), "code": c})
    r = use(code()); assert r.status_code == 403 and "token" not in r.json()
    c = code()
    with SessionLocal() as db: RA.off(db)
    assert use(c).status_code in (400, 403) and use(code()).status_code == 403
    with SessionLocal() as db: assert not db.query(M.AuthSession).filter(M.AuthSession.user_id == G[0], M.AuthSession.revoked_at.is_(None)).count()
@pytest.mark.parametrize("how,code", [("email code", 403), ("google", 403), ("password", 401)])
def test_the_second_step_asks_too(client, acc, how, code):
    """A ticket from another way opens nothing (the account has no second step itself: a wrong code gets its own answer)."""
    import time, jwt
    from app.config import APPROVAL_SECRET
    with SessionLocal() as db: u = db.get(M.User, G[0]); t = jwt.encode({"sub": u.id, "act": "mfa", "how": how, "tv": u.token_version or 0, "exp": int(time.time()) + 60}, APPROVAL_SECRET, "HS256")
    r = client.post("/auth/mfa/verify", json={"ticket": t, "code": "000000"}); assert "token" not in r.json() and (r.status_code == 403 if code == 403 else r.status_code in (400, 401)), r.text
def test_a_renewal_from_before_off_opens_nothing(client):
    from app.ratelimit import limiter
    limiter.reset()
    with SessionLocal() as db: RA.create(db, "reviewer@example.test"); RA.set_password(db, PW)
    rt = client.post("/auth/login", json={"email": handle(0), "password": PW}).json()["refreshToken"]
    with SessionLocal() as db: RA.off(db)
    assert client.post("/auth/refresh", json={"refreshToken": rt}).status_code == 401
@pytest.mark.parametrize("limit", [1, 2])
def test_its_report_never_counts_against_a_real_post(client, admin, riya, acc, limit):
    from tests.test_trust_safety import cfg
    cfg(client, admin, {"limits": {"autoHideReports": limit}})
    with SessionLocal() as db: pid = db.query(M.Post.id).filter(M.Post.author_id == "usr_riya", M.Post.hidden == False).first()[0]; n = db.query(M.Report).count()  # noqa: E712
    for t in (pid, f"post:{pid}", "user:usr_riya", "comment:x", "status:x", "unknown:x"): assert client.post("/reports", json={"target": t, "reason": "x"}, headers=acc).status_code == 403, t
    with SessionLocal() as db: assert db.query(M.Report).count() == n and not db.get(M.Post, pid).hidden
def test_speak_up_about_the_group_or_nothing_and_not_without_end(client, acc):
    say = lambda **k: client.post("/speakup", json={"category": "child_safety", "details": "a test of the report form", "targetType": "none", **k}, headers=acc).status_code
    assert say(targetType="user", targetId="usr_riya") == 403 and say(targetType="user", targetId=G[1]) == 200
    assert [say() for _ in range(RA.URGENT_A_DAY - 1)] == [200] * (RA.URGENT_A_DAY - 1) and say() == 429
def test_no_contact_card_of_a_real_person(client, acc):
    with SessionLocal() as db: cid = next(c.id for c in db.query(M.Conv) if G[0] in c.members)
    r = client.post(f"/conv/{cid}/messages", json={"kind": "contact", "text": "", "ref": {"id": "usr_riya"}}, headers=acc); assert r.status_code in (403, 422)
def test_it_never_becomes_staff(client, admin, acc):
    assert client.patch(f"/admin/users/{G[0]}", json={"role": "support"}, headers=admin).status_code in (401, 409)
    with SessionLocal() as db: assert db.get(M.User, G[0]).role == "creator"; db.get(M.User, G[0]).role = "support"; db.commit()
    assert client.post("/posts", json={"kind": "thought", "text": "x"}, headers=acc).json()["detail"] == RA.NO
def test_a_forged_host_changes_nothing(client, acc):
    for host in ("x/posts?", "x/posts#", "testserver/posts"):
        r = client.put("/settings", json={"biometric": True}, headers={**acc, "Host": host}); assert r.status_code in (400, 403), host
def test_a_terminal_that_would_show_the_password_is_refused(client, monkeypatch, capsys):
    import getpass, warnings
    with SessionLocal() as db: RA.create(db, "reviewer@example.test")
    monkeypatch.setattr("sys.stdin", type("T", (), {"isatty": lambda s: True})())
    def shows(prompt): warnings.warn("can't hide", getpass.GetPassWarning); return PW
    monkeypatch.setattr(getpass, "getpass", shows); assert RA.main(["password"]) == 1 and PW not in capsys.readouterr().out
    with SessionLocal() as db: assert db.get(M.User, G[0]).password_hash == "!off"

def routes(app):
    """Every route that can really be chosen, also those of included routers. An unknown kind is an error, not a gap."""
    from fastapi.routing import APIRoute, APIWebSocketRoute
    from starlette.routing import Route
    for r in app.routes:
        if hasattr(r, "effective_route_contexts"):
            for c in r.effective_route_contexts(): yield c
        elif isinstance(r, (APIRoute, APIWebSocketRoute, Route)): yield r
        else: raise AssertionError(f"unknown kind of route: {type(r).__name__}")
def test_every_write_route_has_the_guard(client):
    from app.main import app
    def calls(d): return {d.call} | {x for s in d.dependencies for x in calls(s)}
    n, bare = 0, []
    for r in routes(app):
        m = set(getattr(r, "methods", None) or ()) - {"GET", "HEAD", "OPTIONS"}
        if not m: continue
        n += 1; d = getattr(r, "dependant", None)
        if d is None or RA.guard not in calls(d): bare.append((sorted(m), getattr(r, "path", "?")))
    assert n > 900 and not bare, (n, bare[:5])
