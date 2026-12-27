"""A sign-out the server didn't hear is told later, with a code that can end that one sign-in and nothing else. And: whoever proves the current code of a sign-in that is over
because the account is set to be deleted hears that, nobody else."""
import ast, pathlib, threading
import pytest
from app import models as M, ratelimit, refresh_tokens as RT, seed
from app.db import SessionLocal
from app.logsafe import redact
from tests.turns import blocked

EMAIL, UID = "riya@vibeloop.app", "usr_riya"
OK = {"ok": True}
def enter(client, email=EMAIL): r = client.post("/auth/login", json={"email": email, "password": seed.DEMO_PASSWORD}); assert r.status_code == 200, r.text; return r.json()
def h(p): return {"Authorization": "Bearer " + p["token"]}
def end(client, code): ratelimit.limiter.reset(); r = client.post("/auth/session/end", json={"endCode": code}); assert r.status_code == 200 and r.json() == OK, r.text
def alive(client, p): return client.get("/me", headers=h(p)).status_code == 200
def renew(client, code): ratelimit.limiter.reset(); return client.post("/auth/refresh", json={"refreshToken": code})
def row(p):
    with SessionLocal() as db: return db.get(M.KV, (RT.NS, RT.sid_of(p["token"])))
def events(kind="sign_out"):
    with SessionLocal() as db: return db.query(M.SecurityEvent).filter_by(user_id=UID, kind=kind).filter(M.SecurityEvent.detail.like("%told later")).count()
def change(f, uid=UID):
    with SessionLocal() as db: f(db.get(M.User, uid)); db.commit()

def test_it_ends_this_sign_in_and_no_other(client):
    a, b, o = enter(client), enter(client), enter(client, "u1@demo.vibeloop.app"); end(client, a["endCode"])
    assert not alive(client, a) and alive(client, b) and alive(client, o) and renew(client, a["refreshToken"]).status_code == 401 and renew(client, b["refreshToken"]).status_code == 200 and row(a) is None and events() == 1
    end(client, a["endCode"]); assert events() == 1 and alive(client, b)      # again: the same answer, nothing more
def test_its_push_messages_end_and_no_last_line_is_sent(client, monkeypatch):
    from app import push
    sent = []; monkeypatch.setattr(push, "farewell", lambda *a: sent.append(a)); a, b = enter(client), enter(client)
    for p, n in ((a, "a"), (b, "b")): assert client.post("/push/token", headers=h(p), json={"token": f"ExponentPushToken[end{n}]", "platform": "ios"}).status_code == 200
    end(client, a["endCode"])
    with SessionLocal() as db: assert [t.token for t in db.query(M.PushToken).filter(M.PushToken.token.like("%[end%"))] == ["ExponentPushToken[endb]"]
    assert sent == []
def test_the_code_is_the_same_for_the_life_of_the_sign_in(client):
    a = enter(client); q = renew(client, a["refreshToken"]).json(); z = renew(client, a["refreshToken"]).json()      # the second: the grace window
    assert a["endCode"] == q["endCode"] == z["endCode"] != enter(client)["endCode"]; end(client, a["endCode"]); assert renew(client, q["refreshToken"]).status_code == 401
def test_it_opens_nothing_and_nothing_else_opens_the_door(client):
    a = enter(client); sid, secret = a["endCode"].split("."); assert renew(client, a["endCode"]).status_code in (401, 422) and renew(client, f"{sid}.1.{secret}").status_code == 401 and alive(client, a)
    b = enter(client)
    for bad in (a["refreshToken"], a["token"][:200], f"{sid}.{'0' * 64}", f"{sid}.{secret[:-1]}", f"{sid}.{secret}x", f"{RT.sid_of(b['token'])}.{secret}", f"ses_nobody.{secret}", "x" * 40, f"{sid}.ü{secret[1:]}"): end(client, bad)
    for short in (f"{sid}."[:19], "x" * 19, ""): ratelimit.limiter.reset(); assert client.post("/auth/session/end", json={"endCode": short}).status_code == 422, short      # a shape no code has: refused before anybody is looked for, whoever they are
    assert alive(client, a) and alive(client, b) and events() == 0 and renew(client, a["refreshToken"]).status_code == 200
@pytest.mark.parametrize("how", ["suspended", "deleting", "token_version", "expired"])
def test_ending_is_always_allowed(client, how):
    a = enter(client)
    if how == "suspended": change(lambda u: setattr(u, "suspended", True))
    if how == "deleting": change(lambda u: setattr(u, "settings", {**(u.settings or {}), "deleteAt": M.now_ms() + 9_999_999, "deleteRequestedAt": 1}))
    if how == "token_version": change(lambda u: setattr(u, "token_version", (u.token_version or 0) + 1))
    if how == "expired":
        with SessionLocal() as db: r = db.get(M.KV, (RT.NS, RT.sid_of(a["token"]))); r.value = {**r.value, "exp": 1}; db.commit()
    end(client, a["endCode"])
    with SessionLocal() as db: assert db.get(M.AuthSession, RT.sid_of(a["token"])).revoked_at and db.get(M.KV, (RT.NS, RT.sid_of(a["token"]))) is None
def test_an_erased_account_gets_nothing_written(client):
    a = enter(client); change(lambda u: setattr(u, "settings", {"deletedAt": 1, "deletedBy": "self"})); n = events(); end(client, a["endCode"]); assert events() == n
def test_a_session_from_before_has_none_and_gets_it_with_a_renewal(client):
    a = enter(client); sid, _, secret = a["refreshToken"].split(".", 2)
    with SessionLocal() as db:
        r = db.get(M.KV, (RT.NS, sid)); r.value = {k: x for k, x in r.value.items() if k != "fk"} | {"hash": RT._h(secret)}; db.flush(); assert RT.end_code(db, sid) is None and RT.end_code(db, None) is None and RT.end_code(db, "ses_x") is None; db.commit()
    end(client, a["endCode"]); assert alive(client, a); q = renew(client, a["refreshToken"]).json(); assert q["endCode"]; end(client, q["endCode"]); assert not alive(client, a)
@pytest.mark.parametrize("fk", ["", None, "enc:v1:broken", 5])
def test_a_key_that_cant_be_read_ends_nothing_and_breaks_nothing(client, fk):
    a = enter(client)
    with SessionLocal() as db: r = db.get(M.KV, (RT.NS, RT.sid_of(a["token"]))); r.value = {**r.value, "fk": fk}; db.flush(); assert RT.end_code(db, RT.sid_of(a["token"])) is None; db.commit()
    end(client, a["endCode"]); assert alive(client, a)
def test_staff_are_audited(client):
    with SessionLocal() as db: u = db.get(M.User, UID); was = u.role; u.role = "support"; db.commit()
    a = enter(client); assert "endCode" in a, a; end(client, a["endCode"])
    with SessionLocal() as db: assert db.query(M.Audit).filter_by(action="auth.sign_out_later").count() == 1; db.get(M.User, UID).role = was; db.commit()
def test_limits(client):
    a = enter(client); ratelimit.limiter.reset(); n = ratelimit.LIMITS["session_end_one"]
    codes = [client.post("/auth/session/end", json={"endCode": f"{RT.sid_of(a['token'])}.{'0' * 64}"}).status_code for _ in range(n + 1)]
    assert codes == [200] * n + [429] and client.post("/auth/session/end", json={"endCode": enter(client)["endCode"]}).status_code == 200 and alive(client, a)
    assert client.post("/auth/session/end", json={"endCode": "x" * 201}).status_code == 422 and client.post("/auth/session/end", json={}).status_code == 422 and client.get("/auth/session/end").status_code in (404, 405)
def test_never_in_a_log_or_in_staffs_lists(client, admin):
    a = enter(client)
    for t in ('{"endCode": "%s"}' % a["endCode"], "endCode=%s" % a["endCode"], '{"refreshToken": "%s"}' % a["refreshToken"], '{"token":"%s"}' % a["token"], "refreshToken=%s&x=1" % a["refreshToken"]):
        assert a["endCode"].split(".")[1] not in redact(t) and a["refreshToken"].split(".")[2] not in redact(t)
    for path in (f"/admin/users/{UID}/security", "/me/sessions", "/me/security-events", "/me/export"):
        r = client.get(path, headers=admin if path.startswith("/admin") else h(a)); assert a["endCode"].split(".")[1] not in r.text, path
def test_only_answers_to_a_proven_sign_in_carry_it():
    """Every place that returns a renewal code returns this too, and nothing else does. (A Lift order has an endCode too: the digits said on arrival, no sign-in.)"""
    with_rt, with_end = set(), set()
    for p in sorted((pathlib.Path(RT.__file__).parent).rglob("*.py")):
        for n in ast.walk(ast.parse(p.read_text())):
            if isinstance(n, ast.Dict):
                keys = {k.value for k in n.keys if isinstance(k, ast.Constant)}
                if "refreshToken" in keys: with_rt.add((p.name, n.lineno))
                if "endCode" in keys and "feeGst" not in keys: with_end.add((p.name, n.lineno))
    assert with_rt == with_end and len(with_rt) == 8, (with_rt ^ with_end, len(with_rt))
def test_it_can_never_equal_a_renewal_secret():
    fk = b"k" * 32; assert RT.END.startswith("vibeloop/session-end/") and all(RT._end_secret(fk, u, s) != RT._secret(fk, g) for u in ("", "1", "u") for s in ("", "1", "rt:1") for g in range(1, 50)) and RT._end_secret(fk, "a", "b|c") != RT._end_secret(fk, "a", "bc")

# ---- two connections ----
def _both(first, second):
    """first is in the middle of its transaction; second waits for it."""
    out, done = [], threading.Event()
    def go():
        try: out.append(second())
        except Exception as e: out.append(repr(e))
        done.set()
    with SessionLocal() as db:
        first(db); t = threading.Thread(target=go); t.start(); waited = blocked(t); db.commit()
    t.join(30); return waited, out[0]
def test_a_renewal_under_way_dies_with_the_session(client):
    a = enter(client); sid = RT.sid_of(a["token"]); pair = {}
    def first(db): db.get(M.KV, (RT.NS, sid), with_for_update=True); pair["rt"] = RT.issue(db, db.get(M.User, UID), sid); db.flush()
    waited, code = _both(first, lambda: client.post("/auth/session/end", json={"endCode": a["endCode"]}).status_code)
    assert waited and code == 200 and renew(client, pair["rt"]).status_code == 401 and not alive(client, a)
def test_a_renewal_after_the_end_finds_nothing(client):
    a = enter(client); sid = RT.sid_of(a["token"])
    def first(db): db.delete(db.get(M.KV, (RT.NS, sid), with_for_update=True)); db.flush()
    waited, code = _both(first, lambda: client.post("/auth/refresh", json={"refreshToken": a["refreshToken"]}).status_code); assert waited and code == 401
def test_an_erasure_beside_it_makes_no_circle(client):
    a = enter(client)
    def first(db): db.get(M.User, UID, with_for_update=True); db.flush()
    waited, code = _both(first, lambda: client.post("/auth/session/end", json={"endCode": a["endCode"]}).status_code); assert waited and code == 200 and not alive(client, a)

# ---- "the account is set to be deleted" ----
def deleting(at=None): change(lambda u: setattr(u, "settings", {**(u.settings or {}), "deleteAt": at or M.now_ms() + 9_999_999, "deleteRequestedAt": 1}))
def over(p):
    from app.session_end import end as E
    with SessionLocal() as db: E(db, UID); u = db.get(M.User, UID); u.token_version = (u.token_version or 0) + 1; db.commit()
PLAIN = {"detail": "Session ended — sign in again", "code": "session_ended"}   # the app signs out on this code only
def test_the_current_code_hears_it(client):
    a = enter(client); deleting(1_999_999_999_999); over(a); r = renew(client, a["refreshToken"]); assert r.status_code == 401 and r.json() == {**PLAIN, "account": "deleting", "deleteAt": 1_999_999_999_999}
def test_nobody_else_hears_anything(client):
    a = enter(client); q = renew(client, a["refreshToken"]).json(); b = enter(client, "u1@demo.vibeloop.app"); deleting(); over(a); sid, gen, secret = q["refreshToken"].split(".", 2)
    for c in (a["refreshToken"], f"{sid}.{gen}.{'0' * 64}", f"{sid}.{int(gen) + 1}.{secret}", f"{sid}.0.{secret}", f"{sid}.{gen}.{secret[:-1]}", f"ses_nobody.{gen}.{secret}", f"{RT.sid_of(b['token'])}.{gen}.{secret}", "x" * 30):
        r = renew(client, c); assert r.status_code == 401 and r.json() == PLAIN, c
    assert renew(client, q["refreshToken"]).json()["account"] == "deleting"
@pytest.mark.parametrize("st", [{}, {"deleteAt": None}, {"deletedAt": 5, "deletedBy": "self"}, {"deletedAt": 5, "deleteAt": 1_999_999_999_999}])
def test_every_other_reason_is_the_same_refusal(client, st):
    a = enter(client); over(a); change(lambda u: setattr(u, "settings", st)); r = renew(client, a["refreshToken"]); assert r.status_code == 401 and r.json() == PLAIN
def test_a_date_that_cant_be_read_is_still_in_force(client):
    """As everywhere (user_json): an unreadable deletion date is a running deletion, far away. The phone keeps what isn't sent, and the person can cancel."""
    from app.user_json import RESTRICTIONS
    a = enter(client); over(a); change(lambda u: setattr(u, "settings", {"deleteAt": "soon"})); r = renew(client, a["refreshToken"])
    assert r.status_code == 401 and r.json() == {**PLAIN, "account": "deleting", "deleteAt": RESTRICTIONS["deleteAt"]}
    sid, gen, secret = a["refreshToken"].split(".", 2)
    for c in (f"{sid}.{gen}.{'0' * 64}", f"{sid}.{int(gen) + 1}.{secret}", f"{sid}.0.{secret}"): x = renew(client, c); assert x.status_code == 401 and x.json() == PLAIN, c      # without the proof: nothing, here too
def test_a_legacy_session_hears_nothing(client):
    a = enter(client); sid, _, secret = a["refreshToken"].split(".", 2)
    with SessionLocal() as db: r = db.get(M.KV, (RT.NS, sid)); r.value = {k: x for k, x in r.value.items() if k != "fk"} | {"hash": RT._h(secret)}; db.commit()
    deleting(); over(a); assert renew(client, a["refreshToken"]).json() == PLAIN
def test_a_copied_old_code_is_still_a_theft(client):
    a = enter(client); q = renew(client, a["refreshToken"]).json()
    with SessionLocal() as db: r = db.get(M.KV, (RT.NS, RT.sid_of(a["token"]))); r.value = {**r.value, "rotAt": 1}; db.commit()
    deleting(); r = renew(client, a["refreshToken"]); assert r.status_code == 401 and r.json() == PLAIN and renew(client, q["refreshToken"]).status_code == 401
    with SessionLocal() as db: assert db.query(M.SecurityEvent).filter_by(user_id=UID, kind="refresh_token_reuse").count() == 1
def test_a_key_that_cant_be_read_is_the_plain_refusal(client):
    a = enter(client); deleting(); over(a)
    for fk in ("enc:v1:broken", 5, None):
        with SessionLocal() as db: r = db.get(M.KV, (RT.NS, RT.sid_of(a["token"]))); r.value = {**r.value, "fk": fk}; db.commit()
        r = renew(client, a["refreshToken"]); assert r.status_code == 401 and r.json() == PLAIN, fk
def test_a_key_that_cant_be_read_never_breaks_a_renewal(client):
    for fk in ("enc:v1:broken", 5):
        a = enter(client)
        with SessionLocal() as db: r = db.get(M.KV, (RT.NS, RT.sid_of(a["token"]))); r.value = {**r.value, "fk": fk}; db.commit()
        r = renew(client, a["refreshToken"]); assert r.status_code == 401 and r.json() == PLAIN and alive(client, a), fk
@pytest.mark.parametrize("legacy", [False, True])
def test_a_secret_that_isnt_plain_letters_is_refused(client, legacy):
    a = enter(client); sid, gen, secret = a["refreshToken"].split(".", 2)
    if legacy:
        with SessionLocal() as db: r = db.get(M.KV, (RT.NS, sid)); r.value = {k: x for k, x in r.value.items() if k != "fk"} | {"hash": RT._h(secret)}; db.commit()
    r = renew(client, f"{sid}.{gen}.ü{secret[1:]}"); assert r.status_code == 401 and r.json() == PLAIN
    deleting(); over(a); assert renew(client, f"{sid}.{gen}.ü{secret[1:]}").json() == PLAIN
    end(client, f"{sid}.ü{secret[1:]}")
def test_an_ended_session_touches_no_other_phone(client):
    a = enter(client)
    with SessionLocal() as db: db.get(M.AuthSession, RT.sid_of(a["token"])).revoked_at = 5; db.add(M.PushToken(token="ExponentPushToken[endold]", user_id=UID, platform="ios", provider="expo")); db.commit()
    end(client, a["endCode"])
    with SessionLocal() as db: assert db.get(M.PushToken, "ExponentPushToken[endold]") and db.get(M.AuthSession, RT.sid_of(a["token"])).revoked_at == 5 and db.get(M.KV, (RT.NS, RT.sid_of(a["token"]))) is None
def test_a_theft_ends_the_session_also_when_nobody_can_be_told(client, monkeypatch):
    from app import routes_security as RS
    a = enter(client); q = renew(client, a["refreshToken"]).json()
    with SessionLocal() as db: r = db.get(M.KV, (RT.NS, RT.sid_of(a["token"]))); r.value = {**r.value, "rotAt": 1}; db.commit()
    def boom(*a, **k): raise RuntimeError("no")
    monkeypatch.setattr(RS, "event", boom); r = renew(client, a["refreshToken"]); assert r.status_code == 401 and r.json() == PLAIN and not alive(client, q)
def test_a_theft_and_an_erasure_make_no_circle(client):
    a = enter(client); q = renew(client, a["refreshToken"]).json(); sid = RT.sid_of(a["token"])
    with SessionLocal() as db: r = db.get(M.KV, (RT.NS, sid)); r.value = {**r.value, "rotAt": 1}; db.commit()
    out = []
    def steal(): out.append(renew(client, a["refreshToken"]).status_code)
    with SessionLocal() as db:
        db.get(M.User, UID, with_for_update=True); t = threading.Thread(target=steal); t.start(); assert blocked(t)
        if k := db.get(M.KV, (RT.NS, sid), with_for_update=True, populate_existing=True): db.delete(k)
        db.commit()
    t.join(30); assert out == [401] and not alive(client, q)
