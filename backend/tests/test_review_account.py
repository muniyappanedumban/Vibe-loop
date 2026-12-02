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
    for t in (pid, f"post:{pid}", "user:usr_riya", "comment:x", "status:x", "unknown:x", f"none:{pid}", f"general:{pid}", "GENERAL"): assert client.post("/reports", json={"target": t, "reason": "x"}, headers=acc).status_code == 403, t
    with SessionLocal() as db: assert db.query(M.Report).count() == n and not db.get(M.Post, pid).hidden
def test_speak_up_about_the_group_or_nothing_and_not_without_end(client, acc):
    say = lambda **k: client.post("/speakup", json={"category": "child_safety", "details": "a test of the report form", "targetType": "none", **k}, headers=acc).status_code
    assert say(targetType="user", targetId="usr_riya") == 403 and say(targetType="user", targetId=G[1]) == 200
    assert [say() for _ in range(RA.URGENT_A_DAY - 1)] == [200] * (RA.URGENT_A_DAY - 1) and say() == 429
def test_no_contact_card_of_a_real_person(client, acc):
    with SessionLocal() as db: cid = next(c.id for c in db.query(M.Conv) if G[0] in c.members)
    with SessionLocal() as db: n = db.query(M.ChatMsg).count()
    r = client.post(f"/conv/{cid}/messages", json={"kind": "contact", "contactId": "usr_riya"}, headers=acc); assert r.status_code == 403 and r.json()["detail"] == RA.NO
    with SessionLocal() as db: assert db.query(M.ChatMsg).count() == n
def test_it_never_becomes_staff(client, admin, acc):
    r = client.patch(f"/admin/users/{G[0]}", json={"role": "support"}, headers=admin); assert r.status_code == 409 and "keeps its role" in r.json()["detail"], r.text
    with SessionLocal() as db: assert db.get(M.User, G[0]).role == "creator"; db.get(M.User, G[0]).role = "support"; db.commit()
    assert client.post("/posts", json={"kind": "thought", "text": "x"}, headers=acc).json()["detail"] == RA.NO
    for p in ("/me", "/admin/users", "/speakup/queue"): assert client.get(p, headers=acc).status_code in (403, 404), p
    assert client.get("/me", headers=acc).json()["detail"] == RA.NO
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

def test_two_creates_at_once_make_one(client):
    import threading
    out = []
    def make(mail):
        with SessionLocal() as db:
            try: RA.create(db, mail); out.append("made")
            except (ValueError, RA.IntegrityError): db.rollback(); out.append("no")
    ts = [threading.Thread(target=make, args=(f"r{i}@example.test",)) for i in range(4)]; [t.start() for t in ts]; [t.join(30) for t in ts]
    assert sorted(out) == ["made", "no", "no", "no"] and len(group()) == 3
def test_more_than_one_is_an_error_and_off_ends_all(client, acc, capsys):
    with SessionLocal() as db:
        db.add(M.User(id="usr_two", email="two@example.test", handle="@two", name="T", role="creator", password_hash="pbkdf2$x")); db.flush(); db.add(M.KV(ns=RA.NS, key="usr_two", value={"kind": "reviewer"})); db.commit()
        with pytest.raises(ValueError): RA.set_password(db, PW + "3")
        db.rollback()
    assert RA.main(["status"]) == 1 and "ERROR: 2" in capsys.readouterr().out
    with SessionLocal() as db: RA.off(db)
    with SessionLocal() as db: assert all(u.password_hash == "!off" for u in db.query(M.User).filter(M.User.id.in_([G[0], G[1], "usr_two"]))) and client.get("/me", headers=acc).status_code == 401

# ---------- a sign-in beside a change of the password: two connections, each order by hand ----------
def backends(db): from sqlalchemy import text; return db.scalar(text("SELECT pg_backend_pid()"))
def waits_for(pid, seconds=10):
    """Somebody waits for this connection: asked from a third one, not guessed from the clock."""
    import time
    from sqlalchemy import text
    end = time.time() + seconds
    while time.time() < end:
        with SessionLocal() as db:
            if db.scalar(text("SELECT count(*) FROM pg_stat_activity WHERE :p = ANY(pg_blocking_pids(pid))"), {"p": pid}): return True
        time.sleep(0.05)
    return False
def change(db, how):
    """What the commands do, up to their commit."""
    us = RA._reviewers(db); u = us[0]; u.password_hash = "!off" if how == "off" else RA.hash_password(PW + "-new"); RA._end(db, u); db.flush()
def second_step(u):
    import time, jwt
    from app.config import APPROVAL_SECRET
    return jwt.encode({"sub": u.id, "act": "mfa", "how": "password", "tv": u.token_version or 0, "exp": int(time.time()) + 60}, APPROVAL_SECRET, "HS256")
def live():
    with SessionLocal() as db: return db.query(M.AuthSession).filter(M.AuthSession.user_id == G[0], M.AuthSession.revoked_at.is_(None)).count()
def start(client, door, monkeypatch):
    """The request, as a function. The second step's code is right whatever it is."""
    from app import routes_security as RS
    from app.ratelimit import limiter
    limiter.reset()
    if door == "login": h = handle(0); return lambda: client.post("/auth/login", json={"email": h, "password": PW})
    monkeypatch.setattr(RS, "check_second_factor", lambda db, u, code: "authenticator")
    with SessionLocal() as db: t = second_step(db.get(M.User, G[0]))
    return lambda: client.post("/auth/mfa/verify", json={"ticket": t, "code": "000000"})
def new_password_works(client, how):
    from app.ratelimit import limiter
    limiter.reset(); r = client.post("/auth/login", json={"email": handle(0), "password": PW + "-new"}); assert r.status_code == (401 if how == "off" else 200)

@pytest.mark.parametrize("how", ["password", "off"])
@pytest.mark.parametrize("door", ["login", "second step"])
def test_a_change_first_then_the_old_sign_in_gets_nothing(client, acc, monkeypatch, door, how):
    import threading
    go, out, checked = start(client, door, monkeypatch), [], threading.Event()
    real = RA.sign_in
    def late(db, u, *a): checked.set(); return real(db, u, *a)      # the password (or the ticket) has been checked; nothing is locked yet
    monkeypatch.setattr(RA, "sign_in", late)
    with SessionLocal() as db:
        change(db, how); t = threading.Thread(target=lambda: out.append(go())); t.start()
        try: assert checked.wait(15) and waits_for(backends(db)) and not out
        finally: db.commit(); t.join(30)
    assert len(out) == 1 and out[0].status_code in (401, 403) and not {"token", "refreshToken"} & set(out[0].json()), out[0].text
    if how == "password": assert out[0].status_code == 401
    assert live() == 0; monkeypatch.setattr(RA, "sign_in", real); new_password_works(client, how)

@pytest.mark.parametrize("how", ["password", "off"])
@pytest.mark.parametrize("door", ["login", "second step"])
def test_the_sign_in_first_then_the_change_waits_and_ends_it(client, acc, monkeypatch, door, how):
    import threading
    from app import routes_security as RS
    go, out, pid, held, free, real = start(client, door, monkeypatch), [], [], threading.Event(), threading.Event(), RS.start_session
    def slow(db, u, *a, **k): pid.append(backends(db)); held.set(); assert free.wait(30); return real(db, u, *a, **k)      # the row is held, nothing is saved yet
    monkeypatch.setattr(RS, "start_session", slow)
    t = threading.Thread(target=lambda: out.append(go())); t.start(); assert held.wait(15); done = []
    def alter():
        with SessionLocal() as db: change(db, how); db.commit(); done.append(1)
    c = threading.Thread(target=alter); c.start()
    try: assert waits_for(pid[0]) and not done
    finally: free.set(); t.join(30); c.join(30)
    assert done and out[0].status_code == 200 and live() == 0; r = out[0].json()
    assert client.get("/me", headers={"Authorization": f"Bearer {r['token']}"}).status_code == 401 and client.post("/auth/refresh", json={"refreshToken": r["refreshToken"]}).status_code == 401
    monkeypatch.setattr(RS, "start_session", real); new_password_works(client, how)
def test_unsaved_changes_are_never_read_away(client, acc):
    with SessionLocal() as db:
        u = db.get(M.User, G[0]); u.name = "changed"
        with pytest.raises(RA.HTTPException): RA.sign_in(db, u, "password")
        assert u.name == "changed"

def routes(app):
    """Every route that can be chosen, normal and low-priority, also those of included routers, as (path, methods, dependant, kind). An unknown kind or a mount is an error, not a gap."""
    from fastapi.routing import APIRoute, APIWebSocketRoute
    from starlette.routing import Route, WebSocketRoute
    def one(r):
        o = getattr(r, "original_route", r)
        if not isinstance(o, (APIRoute, APIWebSocketRoute, Route, WebSocketRoute)): raise AssertionError(f"unknown kind of route: {type(o).__name__} {getattr(o, 'path', '')}")
        ws = isinstance(o, (APIWebSocketRoute, WebSocketRoute)); shown = getattr(r, "starlette_route", None) or r
        return getattr(shown, "path", None) or o.path, None if ws else o.methods, getattr(r, "dependant", None) or getattr(o, "dependant", None), "ws" if ws else "http"
    def walk(rs, low=()):
        for r in [*rs, *low]:
            if hasattr(r, "effective_candidates"): yield from walk(r.effective_candidates(), r.effective_low_priority_routes())
            else: yield one(r)
    yield from walk(app.routes, getattr(app.router, "_low_priority_routes", ()))
def unguarded(app):
    def calls(d): return {d.call} | {x for s in d.dependencies for x in calls(s)}
    n, bare = 0, []
    for path, methods, dep, kind in routes(app):
        if kind == "ws":
            if path != "/ws": bare.append(("websocket", path))
            continue
        if methods is not None and not set(methods) - {"GET", "HEAD", "OPTIONS"}: continue      # no methods: every method
        n += 1
        if dep is None or RA.guard not in calls(dep): bare.append((sorted(methods or ["any"]), path))
    return n, bare
def test_every_write_route_has_the_guard(client):
    from app.main import app
    n, bare = unguarded(app); assert n > 900 and not bare, (n, bare[:5])
@pytest.mark.parametrize("plant", ["bare write", "no methods", "websocket", "mount", "mount inside", "included without the guard"])
def test_a_gap_is_seen(plant):
    from fastapi import APIRouter, Depends, FastAPI
    from starlette.routing import Mount, Route
    async def any_method(scope, receive, send): ...
    class Asgi:
        async def __call__(self, scope, receive, send): ...
    def small():
        app = FastAPI(dependencies=[Depends(RA.guard)]); inner = APIRouter(); inner.add_api_route("/ok", lambda: {}, methods=["POST"]); app.include_router(inner); return app
    n, bare = unguarded(small()); assert (n, bare) == (1, [])
    app = small(); sub = APIRouter()
    if plant == "bare write": app.router.routes.append(Route("/x", lambda r: None, methods=["POST"]))
    elif plant == "no methods": app.router.routes.append(Route("/x", Asgi()))
    elif plant == "websocket": app.add_api_websocket_route("/other", lambda ws: None)
    elif plant == "mount": app.router.routes.append(Mount("/m", app=Asgi()))
    elif plant == "mount inside": sub.routes.append(Mount("/m", app=Asgi())); app.include_router(sub)
    else: sub.routes.append(Route("/x", lambda r: None, methods=["DELETE"])); app.include_router(sub)
    try: bare = unguarded(app)[1]
    except AssertionError as e: assert "mount" in plant and "Mount" in str(e); return
    assert bare and "mount" not in plant
def test_behind_a_proxys_prefix_the_same_list_counts(client, acc):
    """route_path takes a proxy's root_path off as Starlette does: a refused write stays refused, an allowed one still passes the guard (was: every write refused with a root_path)."""
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app, root_path="/api")
    assert c.put("/api/settings", json={"biometric": True}, headers=acc).status_code == 403
    assert c.post("/api/auth/logout", headers=acc).status_code != 403
