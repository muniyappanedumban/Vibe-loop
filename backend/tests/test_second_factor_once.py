"""A second-factor code works once, wherever it is used, also when two requests come at the same moment. The clock is pinned."""
import threading
import pytest
from app import routes_security as RS, routes_account_mode as AM, seed
from app.crypto_store import encrypt
from app.db import SessionLocal
from app import models as M
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")   # adults' features; the seed's people have no date

SECRET = "JBSWY3DPEHPK3PXP"


@pytest.fixture()
def clock(monkeypatch):
    c = {"step": 60_000_000, "at": 1.0}
    monkeypatch.setattr(RS, "totp_match", (lambda real: lambda secret, code, now=None: real(secret, code, c["step"] * 30 + c["at"]))(RS.totp_match)); return c


@pytest.fixture()
def me(client, riya, clock):
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.totp_secret = encrypt(SECRET); u.mfa_required = True; db.commit()
    return riya


def _code(clock, d=0): return RS.totp_at(SECRET, clock["step"] + d)
def _step(client, h, code): return client.post("/me/step-up", headers=h, json={"scope": "export", "totp": code}).status_code
def _signin(client, code):
    t = client.post("/auth/login", json={"email": "riya@vibeloop.app", "password": seed.DEMO_PASSWORD}).json()
    return client.post("/auth/mfa/verify", json={"ticket": t["mfaTicket"], "code": code}).status_code
def _email(client, h, code):
    s = client.post("/me/email/change/start", headers=h, json={"newEmail": "riya2@demo.vibeloop.app", "password": seed.DEMO_PASSWORD}); assert s.status_code == 200, s.text
    d = s.json()["demoCodes"]; return client.post("/me/email/change/confirm", headers=h, json={"currentCode": d["current"], "newCode": d["new"], "totp": code}).status_code
def _fresh(code):
    with SessionLocal() as db: ok = AM._fresh(db, db.get(M.User, "usr_riya"), "", None, code); db.commit(); return 200 if ok else 401


def _use(client, h, code, way): return {"step-up": lambda: _step(client, h, code), "sign-in": lambda: _signin(client, code), "account type": lambda: _fresh(code), "email change": lambda: _email(client, h, code)}[way]()


WAYS = ["step-up", "sign-in", "account type"]


@pytest.mark.parametrize("second", WAYS)
@pytest.mark.parametrize("first", WAYS)
def test_a_code_used_in_one_place_is_refused_in_every_place(client, me, clock, first, second):
    c = _code(clock); assert _use(client, me, c, first) == 200
    for at in (1.0, 29.9): clock["at"] = at; assert _use(client, me, c, second) in (400, 401)
    clock["step"] += 1; assert _use(client, me, c, second) in (400, 401)          # still inside the drift window
    assert _use(client, me, _code(clock), second) == 200                          # the next code is fine


@pytest.mark.parametrize("first", WAYS)
def test_email_change_refuses_a_used_code(client, me, clock, first):
    c = _code(clock); assert _use(client, me, c, first) == 200; assert _email(client, me, c) == 400


def test_email_change_uses_the_code_up(client, me, clock):
    c = _code(clock); assert _email(client, me, c) == 200; assert _fresh(c) == 401


def test_an_older_code_is_refused_after_a_newer_one(client, me, clock):
    assert _step(client, me, _code(clock, 1)) == 200 and _step(client, me, _code(clock)) == 401


def test_the_code_that_switched_it_on_cannot_sign_in(client, riya, clock):
    s = client.post("/me/2fa/setup", headers=riya).json()["secret"]; c = RS.totp_at(s, clock["step"])
    assert client.post("/me/2fa/enable", headers=riya, json={"code": c}).status_code == 200; assert _signin(client, c) == 400


def test_a_stale_copy_of_the_settings_cannot_bring_a_code_back(client, me, clock):
    c = _code(clock); assert _step(client, me, c) == 200
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); s = dict(u.settings or {}); s.pop("totpLastStep", None); u.settings = s; db.commit()   # another request wrote its older copy
    assert _step(client, me, c) == 401


def test_a_code_written_down_before_this_row_existed_is_refused(client, me, clock):
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.settings = {**(u.settings or {}), "totpLastStep": clock["step"]}; db.commit()
    assert _step(client, me, _code(clock)) == 401


def test_using_a_code_does_not_write_the_settings(client, me, clock):
    with SessionLocal() as a:
        u = a.get(M.User, "usr_riya"); dict(u.settings or {})
        with SessionLocal() as b: x = b.get(M.User, "usr_riya"); x.settings = {**(x.settings or {}), "restrictedUntil": 4_000_000_000_000}; b.commit()
        assert RS.use_totp(a, u, _code(clock)); a.commit()
    with SessionLocal() as db: assert db.get(M.User, "usr_riya").settings["restrictedUntil"] == 4_000_000_000_000


@pytest.mark.parametrize("bad", [{}, {"step": "x"}, {"step": None}, {"step": [1]}, {"step": -5}, {"step": "9" * 40}])
def test_a_damaged_row_refuses_and_a_staff_reset_clears_it(client, me, admin, clock, bad):
    with SessionLocal() as db: db.merge(M.KV(ns=RS.TOTP_NS, key="usr_riya", value=bad)); db.commit()
    assert _step(client, me, _code(clock)) == 401
    assert client.post("/admin/users/usr_riya/2fa-reset", headers=admin, json={"reason": "locked out, checked by phone"}).status_code == 200
    with SessionLocal() as db: assert db.get(M.KV, (RS.TOTP_NS, "usr_riya")) is None and db.get(M.User, "usr_riya").totp_secret is None


def test_two_places_at_the_same_moment_one_wins(client, me, clock):
    c = _code(clock); ticket = client.post("/auth/login", json={"email": "riya@vibeloop.app", "password": seed.DEMO_PASSWORD}).json()["mfaTicket"]; b = threading.Barrier(2); out = []
    def a1(): b.wait(); out.append(_step(client, me, c))
    def a2(): b.wait(); out.append(client.post("/auth/mfa/verify", json={"ticket": ticket, "code": c}).status_code)
    ts = [threading.Thread(target=a1), threading.Thread(target=a2)]; [t.start() for t in ts]; [t.join(30) for t in ts]
    assert sorted(x == 200 for x in out) == [False, True], out


def test_switching_it_on_keeps_what_staff_set_meanwhile(client, riya, clock):
    from types import SimpleNamespace as N
    s = client.post("/me/2fa/setup", headers=riya).json()["secret"]
    with SessionLocal() as a:
        u = a.get(M.User, "usr_riya"); dict(u.settings or {})
        with SessionLocal() as b: x = b.get(M.User, "usr_riya"); x.settings = {**(x.settings or {}), "restrictedUntil": 4_000_000_000_000}; b.commit()
        RS.mfa_enable(RS.CodeIn(code=RS.totp_at(s, clock["step"])), N(headers={}, client=N(host="127.0.0.1")), u, a)
    with SessionLocal() as db: v = db.get(M.User, "usr_riya").settings; assert v["restrictedUntil"] == 4_000_000_000_000 and "totpPending" not in v


def _req():
    from types import SimpleNamespace as N
    return N(headers={}, client=N(host="127.0.0.1"))


@pytest.mark.parametrize("what", ["enable", "setup"])
def test_a_request_that_read_the_person_before_it_was_on_cannot_replace_the_secret(client, riya, clock, what, monkeypatch):
    from fastapi import HTTPException
    from app import stepup; monkeypatch.setattr(stepup, "fresh", lambda *a: True)   # setup asks for a fresh sign-in now; this test is about the race
    s = client.post("/me/2fa/setup", headers=riya).json()["secret"]; code = RS.totp_at(s, clock["step"])
    with SessionLocal() as late:
        u = late.get(M.User, "usr_riya"); assert u.totp_secret is None and (u.settings or {})["totpPending"]
        assert client.post("/me/2fa/enable", headers=riya, json={"code": code}).status_code == 200
        with SessionLocal() as db: before = db.get(M.User, "usr_riya").totp_secret, db.get(M.KV, (RS.TOTP_NS, "usr_riya")).value
        with pytest.raises(HTTPException) as e: (RS.mfa_enable(RS.CodeIn(code=code), _req(), u, late) if what == "enable" else RS.mfa_setup(u=u, db=late))
        assert e.value.status_code == 409
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); assert (u.totp_secret, db.get(M.KV, (RS.TOTP_NS, "usr_riya")).value) == before and "totpPending" not in u.settings


def test_enable_refuses_while_it_is_on_even_with_a_pending_secret(client, me, clock):
    s2 = RS.new_secret()
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.settings = {**(u.settings or {}), "totpPending": encrypt(s2)}; db.commit()
    assert client.post("/me/2fa/enable", headers=me, json={"code": RS.totp_at(s2, clock["step"])}).status_code == 409
    assert _step(client, me, _code(clock)) == 200


def test_the_account_type_route_itself_uses_it_up(client, me, clock, monkeypatch):
    monkeypatch.setattr(AM, "FRESH_SEC", -1); monkeypatch.setattr(AM, "availability", lambda db, u: {m: {"ok": True} for m in ("general", "professional", "organisation")})
    c = _code(clock); r = client.put("/me/account-mode", headers=me, json={"mode": "professional", "totp": c}); assert r.status_code == 200, r.text
    assert _step(client, me, c) == 401


def test_recovery_codes_are_not_accepted_where_they_were_not(client, me, clock):
    with SessionLocal() as db: rc = RS.new_recovery_codes(db, db.get(M.User, "usr_riya"))[0]; db.commit()
    assert _step(client, me, rc) == 422 and _fresh(rc) == 401 and _email(client, me, rc) == 422
    assert _signin(client, rc) == 200 and _signin(client, rc) == 400


def test_a_wrong_code_uses_nothing_up(client, me, clock):
    good = _code(clock); bad = "000000" if good != "000000" else "111111"; assert _step(client, me, bad) == 401 and _step(client, me, good) == 200


@pytest.mark.parametrize("what", ["code", "recovery"])
def test_eight_at_once_one_wins(client, me, clock, what):
    with SessionLocal() as db: rc = RS.new_recovery_codes(db, db.get(M.User, "usr_riya"))[0]; db.commit()
    x = _code(clock) if what == "code" else rc; b = threading.Barrier(8); out = []
    def go():
        with SessionLocal() as db:
            u = db.get(M.User, "usr_riya"); b.wait(); r = RS.check_second_factor(db, u, x); db.commit(); out.append(r)
    ts = [threading.Thread(target=go) for _ in range(8)]; [t.start() for t in ts]; [t.join(30) for t in ts]
    assert len(out) == 8 and sum(r is not None for r in out) == 1, out


def test_off_and_on_again_with_a_new_secret_in_the_same_step(client, me, clock):
    c = _code(clock); r = client.post("/me/2fa/disable", headers=me, json={"code": c}); assert r.status_code == 200, r.text
    s2 = client.post("/me/2fa/setup", headers=me).json()["secret"]; on = RS.totp_at(s2, clock["step"])
    assert client.post("/me/2fa/enable", headers=me, json={"code": on}).status_code == 200
    assert _signin(client, on) == 400 and _signin(client, c) == 400
    clock["step"] += 1; assert _signin(client, RS.totp_at(s2, clock["step"])) == 200


def test_a_failed_email_change_uses_nothing_up_and_changes_nothing(client, me, clock):
    s = client.post("/me/email/change/start", headers=me, json={"newEmail": "riya2@demo.vibeloop.app"}).json()["demoCodes"]; c = _code(clock)
    wrong = "000000" if s["new"] != "000000" else "111111"
    assert client.post("/me/email/change/confirm", headers=me, json={"currentCode": s["current"], "newCode": wrong, "totp": c}).status_code == 400
    with SessionLocal() as db: assert db.get(M.User, "usr_riya").email == "riya@vibeloop.app" and db.get(M.KV, (RS.TOTP_NS, "usr_riya")) is None
    assert _step(client, me, c) == 200


def test_a_used_code_and_a_wrong_one_get_the_same_answer(client, me, clock):
    def ask(way, c): 
        if way == "step-up": r = client.post("/me/step-up", headers=me, json={"scope": "export", "totp": c})
        else: r = client.post("/auth/mfa/verify", json={"ticket": client.post("/auth/login", json={"email": "riya@vibeloop.app", "password": seed.DEMO_PASSWORD}).json()["mfaTicket"], "code": c})
        return r.status_code, r.json()["detail"]
    used = _code(clock); assert _step(client, me, used) == 200; wrong = next(x for x in ("000000", "111111", "222222", "333333") if x not in {_code(clock, d) for d in (-1, 0, 1)})
    for way in ("step-up", "sign-in"): a, b = ask(way, used), ask(way, wrong); assert a == b and "wait for the next" in a[1]


def test_nobody_else_compares_codes():
    """totp_match is called in routes_security only; everything else goes through use_totp or check_second_factor."""
    import re
    from pathlib import Path
    app = Path(RS.__file__).parent
    assert sorted(p.name for p in app.rglob("*.py") if re.search(r"\btotp_match\b", p.read_text())) == ["routes_security.py"]


def test_no_row_count_is_asked_after_an_insert():
    """The driver answers -1 after INSERT … ON CONFLICT: a check on it refuses, or accepts, everything. Use returning()."""
    import ast
    from pathlib import Path
    bad = []
    for p in Path(RS.__file__).parent.rglob("*.py"):
        for f in ast.walk(ast.parse(p.read_text())):
            if not isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)): continue
            src = ast.unparse(f)
            if ".rowcount" not in src: continue
            for n in ast.walk(f):
                if isinstance(n, ast.Attribute) and n.attr == "rowcount":
                    what = ast.unparse(n.value); names = {x.id for x in ast.walk(n.value) if isinstance(x, ast.Name)}; made = ""
                    for _ in range(6):      # r = db.execute(q), q = insert(…): follow the names
                        for a in ast.walk(f):
                            if isinstance(a, (ast.Assign, ast.NamedExpr)) and any(isinstance(t, ast.Name) and t.id in names for t in (a.targets if isinstance(a, ast.Assign) else [a.target])):
                                made += ast.unparse(a.value); names |= {x.id for x in ast.walk(a.value) if isinstance(x, ast.Name) and x.id not in ("db", "M", "u")}
                    if "insert(" in what or "insert(" in made or "INSERT " in what + made: bad.append(f"{p.name}:{n.lineno}")
    assert bad == []


def test_two_places_many_times_one_wins(client, me, clock):
    """The same race again and again, each with a fresh step: a read-then-write rule lets two through sooner or later."""
    for _ in range(25):
        clock["step"] += 1; c = _code(clock); b = threading.Barrier(4); out = []
        def go():
            with SessionLocal() as db:
                u = db.get(M.User, "usr_riya"); u.settings; b.wait(); ok = RS.use_totp(db, u, c); db.commit(); out.append(ok)
        ts = [threading.Thread(target=go) for _ in range(4)]; [t.start() for t in ts]; [t.join(30) for t in ts]
        assert sorted(out) == [False, False, False, True], out
