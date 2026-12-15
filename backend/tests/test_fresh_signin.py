"""A renewed token isn't a sign-in: what asks "did you just sign in?" reads the proof time, and nothing but a real sign-in makes one."""
import time, jwt, pytest
from app import models as M, refresh_tokens as RT, routes_security as RS, seed, stepup
from app.config import JWT_SECRET
from app.db import SessionLocal
from app.security import auth_of, decode_access, make_access, proved_within
from tests.conftest import login
from tests.test_trust_safety import cfg

def bearer(t): return {"Authorization": "Bearer " + t}
def sign(c): return jwt.encode(c, JWT_SECRET, "HS256")
def enter(client, email="riya@vibeloop.app"):
    r = client.post("/auth/login", json={"email": email, "password": seed.DEMO_PASSWORD}); assert r.status_code == 200, r.text; return r.json()
def age(pair, sec):
    """The same session as if the person had signed in sec ago."""
    sid = RT.sid_of(pair["token"])
    with SessionLocal() as db: r = db.get(M.KV, (RT.NS, sid)); r.value = {**r.value, "auth": r.value["auth"] - sec}; db.commit()
def renew(client, pair):
    r = client.post("/auth/refresh", json={"refreshToken": pair["refreshToken"]}); assert r.status_code == 200, r.text; return r.json()
def export(client, tok): return client.get("/me/export", headers=bearer(tok)).status_code

@pytest.fixture()
def on(client, admin): cfg(client, admin, {"security": {"stepUp": True}})

def test_a_sign_in_is_fresh(client, on): assert export(client, enter(client)["token"]) == 200
def test_renewing_right_before_doesnt_make_it_fresh(client, on):
    p = enter(client); age(p, 301); q = renew(client, p); c = decode_access(q["token"])
    assert time.time() - c["iat"] < 5 and time.time() - c["auth"] > 300 and export(client, q["token"]) == 401
def test_renewing_inside_the_five_minutes_stays_fresh(client, on): p = enter(client); age(p, 200); assert export(client, renew(client, p)["token"]) == 200
def test_the_time_is_copied_through_many_renewals_and_the_grace_window(client):
    p = enter(client); a = auth_of(p["token"]); q = renew(client, p); again = renew(client, p)      # the second is the race: the same pair back
    assert again["refreshToken"] == q["refreshToken"] and [auth_of(x["token"]) for x in (q, again, renew(client, q))] == [a] * 3
@pytest.mark.parametrize("legacy", [False, True])
def test_a_session_from_before_never_gets_one(client, on, legacy):
    p = enter(client); sid, gen, secret = p["refreshToken"].split(".", 2)
    with SessionLocal() as db:
        r = db.get(M.KV, (RT.NS, sid)); v = {k: x for k, x in r.value.items() if k != "auth"}
        if legacy: v = {k: x for k, x in v.items() if k != "fk"} | {"hash": RT._h(secret)}
        r.value = v; db.commit()
    q = renew(client, p); assert auth_of(q["token"]) is None and export(client, q["token"]) == 401
    assert auth_of(renew(client, q)["token"]) is None
@pytest.mark.parametrize("bad", [None, 0, -5, "now", True, 1.5, [1], pytest.param(int(time.time()) + 10_000, id="future")])
def test_a_time_that_cant_be_read_is_not_fresh(client, on, bad):
    c = {**decode_access(enter(client)["token"]), "auth": bad}; t = sign({k: v for k, v in c.items() if v is not None})
    assert auth_of(t) is None and not proved_within("Bearer " + t, 10 ** 9) and export(client, t) == 401
def test_a_token_we_didnt_sign_is_nothing(client):
    c = decode_access(enter(client)["token"]); assert auth_of(jwt.encode(c, "x" * 40, "HS256")) is None and not proved_within("", 999) and not proved_within("Basic x", 999)
@pytest.mark.parametrize("sec,ok", [(299, True), (302, False)])
def test_the_edge(client, on, sec, ok, monkeypatch):
    """The clock that asks "did you just sign in?" is frozen, so 299 s and 302 s are exact however slow the machine is (it flaked under load)."""
    from app import security
    c = decode_access(enter(client)["token"]); now = int(time.time()); c["auth"] = now - sec
    monkeypatch.setattr(security, "time", type("Frozen", (), {"time": staticmethod(lambda: float(now))}))      # only security.py's clock: tokens are still made and checked by jwt with the real one
    assert (export(client, sign(c)) == 200) is ok
def test_signing_in_again_counts(client, on): p = enter(client); age(p, 999); renew(client, p); assert export(client, enter(client)["token"]) == 200
def test_only_the_session_that_signed_in(client, on):
    old = enter(client); age(old, 999); enter(client); assert export(client, renew(client, old)["token"]) == 401
def test_the_sheet_passes_one_scope_and_moves_no_time(client, on):
    p = enter(client); age(p, 999); q = renew(client, p); h = bearer(q["token"])
    tok = client.post("/me/step-up", headers=h, json={"scope": "export", "password": seed.DEMO_PASSWORD}).json()["stepUpToken"]
    assert client.get("/me/export", headers={**h, "X-Step-Up": tok}).status_code == 200 and export(client, q["token"]) == 401
    assert auth_of(renew(client, q)["token"]) == auth_of(q["token"])

# ---- staff: twelve hours from the proof, renewals or not
OWNER = "admin@vibeloop.app"
def users(client, tok): return client.get("/admin/users", headers=bearer(tok))
def test_twelve_hours_end_in_spite_of_renewals(client):
    p = enter(client, OWNER); age(p, 11 * 3600); p = renew(client, p); assert users(client, p["token"]).status_code == 200
    age(p, 3601); p = renew(client, p); r = users(client, p["token"]); assert r.status_code == 401 and "sign in again" in r.json()["detail"]
    assert users(client, enter(client, OWNER)["token"]).status_code == 200
def test_staff_without_a_proof_time_sign_in_again_the_owner_too(client):
    with SessionLocal() as db: u = db.get(M.User, "usr_admin"); bare, ok = make_access(u), make_access(u, auth=int(time.time()))
    assert users(client, bare).status_code == 401 and users(client, ok).status_code == 200
def test_the_sheet_doesnt_restart_the_twelve_hours(client):
    p = enter(client, OWNER); age(p, 13 * 3600); q = renew(client, p); h = bearer(q["token"])
    tok = client.post("/me/step-up", headers=h, json={"scope": "admin_change", "password": seed.DEMO_PASSWORD}).json()["stepUpToken"]
    assert client.get("/admin/users", headers={**h, "X-Step-Up": tok}).status_code == 401
def test_a_person_keeps_using_the_app_without_one(client):
    with SessionLocal() as db: t = make_access(db.get(M.User, "usr_riya"))
    assert client.get("/me", headers=bearer(t)).status_code == 200

# ---- who sets it
class Req:
    headers = {"x-device-id": "d1"}; client = type("C", (), {"host": "testclient"})()
@pytest.mark.parametrize("proved", [False, True])
def test_a_session_has_it_only_when_the_person_proved_themselves(client, proved):
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); d = RS.sign_in_or_challenge(db, u, Req(), "x", proved=proved); sid = RT.sid_of(d["token"])
        assert (auth_of(d["token"]) is not None) is proved and ("auth" in db.get(M.KV, (RT.NS, sid)).value) is proved
def test_without_the_word_there_is_none(client):
    with SessionLocal() as db: assert auth_of(RS.start_session(db, db.get(M.User, "usr_riya"), Req(), "x")) is None; db.rollback()
def test_an_existing_session_takes_no_newer_time(client):
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); tok = RS.start_session(db, u, Req(), "x"); sid = RT.sid_of(tok)
        RT.issue(db, u, sid); db.flush(); RT.issue(db, u, sid, int(time.time())); assert "auth" not in db.get(M.KV, (RT.NS, sid)).value; db.rollback()
def test_every_sign_in_says_which_it_is():
    """A new way in must decide. Reads the source: who calls with proved=True, and who may not."""
    import pathlib, re
    root = pathlib.Path(RS.__file__).parent; got = {}
    for f in root.rglob("*.py"):
        src = f.read_text()
        for m in re.finditer(r"(?<!def )\b(?:start_session|sign_in_or_challenge)\(db", src):
            d, i = 0, m.end() - 3
            for i in range(m.end() - 3, len(src)):
                d += {"(": 1, ")": -1}.get(src[i], 0)
                if d == 0: break
            call = src[m.start():i + 1]; got.setdefault(f.name, []).append("_just_now" if "proved=_just_now(" in call else "proved=True" in call)
    assert got == {"main.py": [True, True], "google_signin.py": ["_just_now"], "auth_otp.py": [True, True], "routes_identity.py": [True, True],
                   "routes_device_login.py": [False], "routes_recovery.py": [False], "routes_security.py": [False, True],
                   "own_email.py": [False], "passkeys.py": [True], "staff_google.py": ["_just_now"],      # staff Google (OFF): Google's own time decides, as for google_signin
                   "enterprise_sso.py": [False],      # company sign-in (OFF): the company's own page proves the person, so it never counts as a fresh proof here
                   "phone_accounts.py": [True, True]}, got   # auth_otp: the second is the phone-first sign-up, right after the one-time code to the number   # phone_accounts (R153, OFF): both come right after a one-time code to the phone or its email, as auth_otp's   # own_email (6e0c56f1): confirming an address mid-session starts a session that is NOT fresh; money and admin changes still ask   # routes_security: the pass-through, then the second step
def test_nobody_asks_iat_for_freshness():
    import pathlib
    root = pathlib.Path(RS.__file__).parent
    assert [f.name for f in root.rglob("*.py") if 'get("iat"' in f.read_text()] == ["google_signin.py"]   # there it is Google's own answer, not our token

# ---- the other readers
def stale(client, email): p = enter(client, email); age(p, 999); return bearer(renew(client, p)["token"])
def test_staff_money_changes_ask(client, on):
    U = "/admin/ads/policy"; assert client.put(U, headers=bearer(enter(client, OWNER)["token"]), json={}).status_code == 200
    r = client.put(U, headers=stale(client, OWNER), json={}); assert r.status_code == 401 and r.json()["detail"]["scope"] == "payment"
def test_permanent_deletes_ask(client, on):
    r = client.delete("/admin/promos/none", headers=stale(client, OWNER)); assert r.status_code == 401 and r.json()["detail"]["scope"] == "admin_change"
    assert client.delete("/admin/promos/none", headers=bearer(enter(client, OWNER)["token"])).status_code == 404
def test_the_portal_asks(client, on):
    from app import biz_access as BA
    from fastapi import HTTPException
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); BA._step_up(db, u, "export", bearer(enter(client)["token"])["Authorization"], "")
        with pytest.raises(HTTPException) as e: BA._step_up(db, u, "export", stale(client, "riya@vibeloop.app")["Authorization"], "")
        assert e.value.status_code == 401 and e.value.detail["code"] == "step_up_required"
def test_the_account_mode_asks(client):
    from app import routes_account_mode as AM
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); f = lambda h: AM._fresh(db, u, h["Authorization"], None, None)
        assert f(bearer(enter(client)["token"])) and not f(stale(client, "riya@vibeloop.app"))

# ---- vibeloop5's reading
def suspend(uid, on=True):
    with SessionLocal() as db: db.get(M.User, uid).suspended = on; db.commit()
def test_a_suspended_person_reaches_their_export_and_nothing_else(client, on):
    h = stale(client, "riya@vibeloop.app"); suspend("usr_riya"); assert client.get("/me/export", headers=h).status_code == 401
    for scope in stepup.STEP_SCOPES:
        r = client.post("/me/step-up", headers=h, json={"scope": scope, "password": seed.DEMO_PASSWORD}); assert r.status_code == (200 if scope == "export" else 403), scope
        assert client.post("/me/step-up/code", headers=h, json={"scope": scope}).status_code == (200 if scope == "export" else 403)
        if scope == "export": tok = r.json()["stepUpToken"]
    assert client.get("/me/export", headers={**h, "X-Step-Up": tok}).status_code == 200 and client.get("/me", headers={**h, "X-Step-Up": tok}).status_code == 403
def test_a_wrong_answer_has_its_own_code(client):
    h = bearer(enter(client)["token"]); r = client.post("/me/step-up", headers=h, json={"scope": "export", "password": "wrong"})
    assert r.status_code == 401 and r.json()["code"] == "step_up_wrong" and "try again" in r.json()["detail"]
    c = decode_access(h["Authorization"][7:]); dead = bearer(sign({**c, "exp": int(time.time()) - 900}))
    r = client.post("/me/step-up", headers=dead, json={"scope": "export", "password": seed.DEMO_PASSWORD}); assert r.status_code == 401 and "code" not in r.json()
@pytest.mark.parametrize("bad", ["x", "5", [], {}, 1.5, True, -1, pytest.param(int(time.time()) + 10_000, id="future")])
def test_a_stored_time_that_cant_be_read_still_renews(client, bad):
    p = enter(client); sid = RT.sid_of(p["token"])
    with SessionLocal() as db: r = db.get(M.KV, (RT.NS, sid)); r.value = {**r.value, "auth": bad}; db.commit()
    assert auth_of(renew(client, p)["token"]) is None
@pytest.mark.parametrize("ago,ok", [(0, True), (299, True), (302, False), (3500, False), (-30, True), (-300, False), (None, False), ("x", False), (True, False)])
def test_googles_answer_proves_only_when_it_is_new(ago, ok):
    from app.google_signin import _just_now
    t = None if ago is None else ago if isinstance(ago, (str, bool)) else time.time() - ago
    assert _just_now({"iat": t}) is ok

def test_what_app_206_sees(client, on):
    """206's sheet knows password, totp and email_code, sends channel "email", and shows a "detail" only when it is text."""
    h = stale(client, "riya@vibeloop.app"); need = client.get("/me/export", headers=h).json()["detail"]
    assert need["code"] == "step_up_required" and need["scope"] == "export" and need["methods"][0] == "password" and "email_code" in need["methods"]
    wrong = client.post("/me/step-up", headers=h, json={"scope": "export", "password": "no"}); assert wrong.status_code == 401 and isinstance(wrong.json()["detail"], str)
    code = client.post("/me/step-up/code", headers=h, json={"scope": "export", "channel": "email"}).json()["demoCode"]
    tok = client.post("/me/step-up", headers=h, json={"scope": "export", "code": code, "channel": "email"}).json()["stepUpToken"]
    assert client.get("/me/export", headers={**h, "x-step-up": tok}).status_code == 200
def test_app_206_renews_after_a_wrong_password_and_may_still_confirm(client, on):
    """206 takes every 401 for an expired token: it renews once and sends the same wrong password again. Nobody is signed out by the server."""
    p = enter(client); age(p, 999); p = renew(client, p); bad = {"scope": "export", "password": "no"}
    assert client.post("/me/step-up", headers=bearer(p["token"]), json=bad).status_code == 401
    p = renew(client, p); assert client.post("/me/step-up", headers=bearer(p["token"]), json=bad).status_code == 401
    assert client.post("/me/step-up", headers=bearer(p["token"]), json={"scope": "export", "password": seed.DEMO_PASSWORD}).status_code == 200
