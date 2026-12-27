"""Everything that gives an address to an account waits for the address, at every door, in one order."""
import ast, pathlib, threading
import pytest
from app import models as M, own_email as O, ratelimit, signup_proof as SP
from app.db import SessionLocal, engine
from tests.conftest import login
from tests.test_own_email import PH, UID, begun, inn, row, wait_for
from tests.test_signup_proof import ME, V, code, made, phone_only, register
from tests.turns import blocked

PG = engine.dialect.name == "postgresql"
only_pg = pytest.mark.skipif(not PG, reason="SQLite has no advisory locks; there the lock does nothing (test_on_sqlite_it_does_nothing)")

def otp_verify(client, mp):
    made(client); c = code(client); return lambda: client.post("/auth/otp/verify", json={"identifier": V, "code": c}, headers=ME)
def register_verify(client, mp):
    r = register(client, ME, phone=PH); return lambda: client.post("/auth/register/verify", json={"email": V, "emailCode": r["email"]["demoCode"], "phoneCode": r["phone"]["demoCode"]}, headers=ME)
def google(client, mp):
    from app import google_signin as G, routes_integrations as RI
    mp.setattr(G, "verify", lambda t, ids: {"email": V, "sub": "123456789", "iat": 1}); mp.setattr(RI, "get_config", lambda db, k: {"enabled": True, "clientIds": "c"})
    made(client); return lambda: client.post("/auth/google", json={"idToken": "x" * 30})
def second_step(client, mp):
    from tests.test_signup_proof import HIM, PW, post, signup, two_step
    s = signup(client, HIM, email=V, password=PW, name="S", handle="stranger1").json(); two_step(s["user"]["id"]); t = post(client, "/auth/login", HIM, email=V, password=PW).json()["mfaTicket"]
    return lambda: client.post("/auth/mfa/verify", json={"ticket": t, "code": "000000"}, headers=HIM)
def recovery(client, mp):
    from tests.test_staff_recover import ticket
    a = login(client, "admin@vibeloop.app"); t = ticket(client); return lambda: client.post("/admin/users/usr_riya/recover", headers=a, json={"newEmail": V, "ticketId": t, "note": "checked the identity documents"})
def own_start(client, mp):
    phone_only(client); h = inn(client); return lambda: client.post("/me/email/own/start", headers=h)
def own_confirm(client, mp):
    h, p, e = begun(client); return lambda: client.post("/me/email/own/confirm", headers=h, json={"phoneCode": p, "emailCode": e})
def change_confirm(client, mp):
    h = login(client, "riya@vibeloop.app"); ratelimit.limiter.reset(); c = client.post("/me/email/change/start", headers=h, json={"newEmail": V}).json()["demoCodes"]
    return lambda: client.post("/me/email/change/confirm", headers=h, json={"currentCode": c["current"], "newCode": c["new"]})
DOORS = {f.__name__: f for f in (otp_verify, register_verify, google, second_step, recovery, own_start, own_confirm, change_confirm)}

def beside(address, go, seconds=0.6):
    """Only the address is held, not one row. (did it wait, its answer)"""
    out = []; ratelimit.limiter.reset()
    with SessionLocal() as db:
        SP.one_at_a_time(db, address); t = threading.Thread(target=lambda: out.append(go())); t.start(); t.join(seconds); waited = not out; db.rollback()
    t.join(30); assert out, "it never came back"; return waited, out[0]

@only_pg
@pytest.mark.parametrize("door", DOORS)
def test_every_door_waits_for_its_address(client, monkeypatch, door):
    go = DOORS[door](client, monkeypatch); waited, r = beside(f"  {V.upper()} ", go); assert waited, door      # written otherwise, the same address
    assert r.status_code in ((400, 401) if door == "second_step" else (200,)), r.text      # that one is given a wrong code on purpose: only its waiting is asked
@only_pg
@pytest.mark.parametrize("door", DOORS)
def test_no_door_waits_for_another_address(client, monkeypatch, door):
    waited, r = beside("somebody.else@example.com", DOORS[door](client, monkeypatch), 20); assert not waited, door

@only_pg
def test_a_change_waits_for_who_proves_the_address_now(client):
    from tests.conftest import login
    phone_only(client); h = login(client, "riya@vibeloop.app"); ratelimit.limiter.reset(); c = client.post("/me/email/change/start", headers=h, json={"newEmail": V}).json()["demoCodes"]
    def prove(db): u = db.get(M.User, UID); u.email_verified = True
    r = wait_for(client, lambda: client.post("/me/email/change/confirm", headers=h, json={"currentCode": c["current"], "newCode": c["new"]}), prove); assert r.status_code == 200, r.text
    with SessionLocal() as db: assert db.get(M.KV, (SP.LATE, "usr_riya")) is not None
@only_pg
def test_a_proof_waits_for_who_moves_to_the_address_now(client):
    """Not one row of the address yet but its own: the mover isn't among them, and still it waits."""
    h, p, e = begun(client)
    def move(db): u = db.get(M.User, "usr_riya"); u.email, u.email_verified = V, True
    r = wait_for(client, lambda: client.post("/me/email/own/confirm", headers=h, json={"phoneCode": p, "emailCode": e}), move); assert r.status_code == 200, r.text
    assert row(SP.LATE) is not None

def test_the_key_gives_nothing_away():
    k = SP.address_key(V); assert k == SP.address_key(f" {V.upper()} ") != SP.address_key("v" + V) and -2**63 <= k < 2**63
    import hashlib
    assert k != int.from_bytes(hashlib.sha256(V.encode()).digest()[:8], "big", signed=True)
class Bind:
    def __init__(self, name): self.said = []; self.dialect = type("D", (), {"name": name})
    def get_bind(self): return self
    def execute(self, q, p): self.said.append((str(q), p))
def test_the_statement_holds_a_number_only():
    b = Bind("postgresql"); SP.one_at_a_time(b, V); assert b.said == [("SELECT pg_advisory_xact_lock(:k)", {"k": SP.address_key(V)})]
def test_on_sqlite_it_does_nothing():
    b = Bind("sqlite"); SP.one_at_a_time(b, V); assert b.said == []
def test_the_order_stands_in_the_code():
    """Only hold takes the address, first; who calls hold has locked nothing before. (Text: it sees a lock taken in the same function, not one in a function it calls.)"""
    app = pathlib.Path(SP.__file__).parent; callers = set()
    for p in sorted(app.rglob("*.py")):
        src = p.read_text()      # PV is skipped only where it is product_variants (bg vibeloop8)
        for f in ast.walk(ast.parse(src)):
            if not isinstance(f, ast.FunctionDef): continue
            calls = [(n.lineno, n.col_offset, getattr(n.func, "attr", getattr(n.func, "id", "")), n) for n in ast.walk(f) if isinstance(n, ast.Call)]
            if any(c[2] == "one_at_a_time" for c in calls): assert (p.name, f.name) == ("signup_proof.py", "hold")
            mine = [c for c in calls if c[2] == "hold" and c[3].args and getattr(c[3].args[0], "id", "") == "db" and getattr(getattr(c[3].func, "value", None), "id", "") not in ("ai_spam", *(("PV",) if "import product_variants as PV" in src else ()), *(("K",) if "shop_stock as K" in src else ()), *(("I",) if p.name == "routes_income.py" else ()))]      # K.hold (shop_stock): pieces of a shop order, not an address      # PV.hold (product_variants): the last pieces of a colour held for an open payment page, not an address   # ai_spam.hold (R71 comment spam hold, Mac line) is another hold
            if not mine: continue
            callers.add((p.name, f.name)); first = min(c[:2] for c in mine)
            locks = [c[:2] for c in calls if c[2] == "with_for_update" or any(k.arg == "with_for_update" for k in c[3].keywords)]
            assert not [x for x in locks if x < first], (p.name, f.name)
    assert callers == {("auth_otp.py", "register_verify"), ("google_signin.py", "google_sign_in"), ("own_email.py", "_held"), ("own_email.py", "confirm"), ("routes_identity.py", "_otp_candidates"), ("routes_recovery.py", "change_confirm"),
                       ("routes_recovery.py", "staff_recover"), ("routes_security.py", "mfa_verify")}, callers

@only_pg
@pytest.mark.parametrize("what", ["suspended", "erased", "moved", "late"])
def test_google_looks_again_after_it_waited(client, monkeypatch, what):
    go = google(client, monkeypatch)
    with SessionLocal() as db: first = db.query(M.User).filter_by(email=V).one().id
    second = made(client)["user"]["id"] if what == "late" else None
    def meanwhile(db):
        u = db.get(M.User, first)
        if what == "suspended": u.suspended = True
        elif what == "erased": u.settings = {**(u.settings or {}), "deletedAt": 1}
        elif what == "moved": u.email = "moved@example.com"
        else: db.merge(M.KV(ns=SP.LATE, key=first, value={}))
    r = wait_for(client, go, meanwhile)
    if what == "late": assert r.status_code == 200 and r.json()["user"]["id"] == second
    else: assert r.status_code in (401, 403) and "token" not in r.json(), r.text   # refused either way; develop's Google sign-in answers 403 "Account suspended" for a suspended account

# every function that gives an address to an account or calls it proved, and why it is right beside the lock
KNOWN = {("auth_otp.py", "register_verify"): "holds", ("routes_identity.py", "_otp_finish"): "holds (otp_verify calls _otp_candidates, which holds, before the code and before _otp_finish)", ("google_signin.py", "google_sign_in"): "holds", ("routes_security.py", "mfa_verify"): "holds",
         ("routes_recovery.py", "change_confirm"): "holds", ("routes_recovery.py", "staff_recover"): "holds", ("own_email.py", "confirm"): "holds (by _held)",
         ("signup_proof.py", "proved"): "called by the doors", ("signup_proof.py", "confirmed"): "called by the second step", ("routes_trust.py", "purge_user"): "an erasure: the address becomes nobody's, 2 and 3 only",
         ("auth_otp.py", "finish_phone_only"): "a number-only account (access.emailRequiredAtSignup off): it writes a placeholder nobody can receive at (<random>@phone.vibeloop.invalid), never a person's address, and never calls it proved",
         ("enterprise.py", "ask"): "a company request's own contact address (ent_requests.email), never an account's",
         **{("magic_edit.py", f): "its own done() (an edit that was paid for is finished), not an address" for f in ("bake", "clean", "fix_text", "settle_job", "sizes")}}
def test_a_new_door_is_written_down():
    """Assigned to .email or .email_verified of anything, setattr with one of them, or one of the proving calls. Not seen: an UPDATE written in SQL or with update()."""
    app = pathlib.Path(SP.__file__).parent; out = set()
    for p in sorted(app.rglob("*.py")):
        for f in ast.walk(ast.parse(p.read_text())):
            if not isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)): continue
            for n in ast.walk(f):
                ts = n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(n, (ast.AnnAssign, ast.AugAssign)) else []
                if any(isinstance(x, ast.Attribute) and x.attr in ("email", "email_verified") for t in ts for x in ast.walk(t)): out.add((p.name, f.name))
                if isinstance(n, ast.Call):
                    name = getattr(n.func, "attr", getattr(n.func, "id", ""))
                    if name in ("proved", "done", "confirmed", "joins") and (isinstance(n.func, ast.Name) or getattr(n.func.value, "id", "") == "SP"): out.add((p.name, f.name))
                    if name == "setattr" and len(n.args) > 1 and getattr(n.args[1], "value", None) in ("email", "email_verified"): out.add((p.name, f.name))
    assert out == set(KNOWN), (out - set(KNOWN), set(KNOWN) - out)
@only_pg
@pytest.mark.parametrize("door", ["otp_verify", "google", "recovery", "own_confirm", "change_confirm"])
def test_rows_held_by_somebody_else_make_no_circle(client, monkeypatch, door):
    """The other one holds the rows of the address and of the person (a sign-in, a profile change) and never asks for the address: the door holds that, waits for the rows, and both come back."""
    go = DOORS[door](client, monkeypatch); out = []; ratelimit.limiter.reset()
    with SessionLocal() as db:
        db.query(M.User).filter((M.User.email == V) | (M.User.id == "usr_riya")).order_by(M.User.id).with_for_update(key_share=True).all()
        t = threading.Thread(target=lambda: out.append(go())); t.start(); assert blocked(t) and not out, door
        db.query(M.User).filter(M.User.id == "usr_riya").update({"bio": "meanwhile"}); db.commit()
    t.join(30); assert out and out[0].status_code == 200, out and out[0].text
    with SessionLocal() as db: assert db.get(M.User, "usr_riya").bio == "meanwhile"
@pytest.mark.parametrize("bad", [[], "x", 5, {"newEmail": None}])
def test_a_damaged_change_is_no_error(client, bad):
    h = login(client, "riya@vibeloop.app")
    with SessionLocal() as db: db.merge(M.KV(ns="email_change", key="usr_riya", value=bad)); db.commit()
    ratelimit.limiter.reset(); assert client.post("/me/email/change/confirm", headers=h, json={"currentCode": "123456", "newCode": "123456"}).status_code == 400

@only_pg
@pytest.mark.parametrize("door", ["own_confirm", "change_confirm"])
def test_a_sign_in_that_was_ended_while_it_waited_opens_nothing(client, monkeypatch, door):
    go = DOORS[door](client, monkeypatch); uid = UID if door == "own_confirm" else "usr_riya"
    def ended(db): from app.session_end import end; end(db, uid)
    r = wait_for(client, go, ended); assert r.status_code == 401 and "token" not in r.json()
    with SessionLocal() as db: assert db.query(M.AuthSession).filter(M.AuthSession.user_id == uid, M.AuthSession.revoked_at.is_(None)).count() == 0
    with SessionLocal() as db: u = db.get(M.User, uid); assert (u.email, u.email_verified) == ((V, False) if door == "own_confirm" else ("riya@vibeloop.app", u.email_verified))
@only_pg
def test_google_signs_in_to_who_finished_while_it_waited(client, monkeypatch):
    """An unfinished sign-up stood there; another one of the address finished meanwhile: that one, and the other stays unfinished."""
    from tests.test_signup_proof import PW, post
    from app import google_signin as G, routes_integrations as RI
    monkeypatch.setattr(G, "verify", lambda t, ids: {"email": V, "sub": "123456789", "iat": 1}); monkeypatch.setattr(RI, "get_config", lambda db, k: {"enabled": True, "clientIds": "c"})
    old = post(client, "/auth/signup", email=V, password=PW, name="S", handle="stranger1").json()["user"]["id"]; new = "usr_finished"
    def meanwhile(db): db.add(M.User(id=new, email=V, handle="@finished1", name="F", role="creator", hue=1, password_hash="!otp-only", verified=True, email_verified=True))
    r = wait_for(client, lambda: client.post("/auth/google", json={"idToken": "x" * 30}, headers=ME), meanwhile); assert r.status_code == 200 and r.json()["user"]["id"] == new      # Google asks this phone
    with SessionLocal() as db: assert db.get(M.User, old).verified is False
def test_a_code_mailed_to_the_old_address_opens_nothing_after_the_move(client, monkeypatch):
    with SessionLocal() as db: handle = db.get(M.User, "usr_riya").handle
    c = code(client, handle); r = change_confirm(client, monkeypatch)(); assert r.status_code == 200, r.text
    ratelimit.limiter.reset(); assert client.post("/auth/otp/verify", json={"identifier": handle, "code": c}).status_code == 400

@only_pg
@pytest.mark.parametrize("ident", [PH, "@byphone1"])
def test_who_moved_while_the_code_waited_is_not_signed_in_by_it(client, ident):
    """Asked by phone or by @ID: the address it was held by isn't theirs any more."""
    phone_only(client)
    if ident != PH:
        with SessionLocal() as db: db.get(M.User, UID).email_verified = True; db.commit()
    c = code(client, ident)
    def move(db): db.get(M.User, UID).email = "moved@example.com"
    r = wait_for(client, lambda: client.post("/auth/otp/verify", json={"identifier": ident, "code": c}), move); assert r.status_code == 400 and "token" not in r.json()
@only_pg
@pytest.mark.parametrize("what", ["moved", "suspended", "recovered"])
def test_the_second_step_asks_again_after_it_waited(client, monkeypatch, what):
    go = second_step(client, monkeypatch)
    def meanwhile(db):
        u = db.query(M.User).filter_by(email=V).one()
        if what == "suspended": u.suspended = True
        else: u.email = "moved@example.com"
        if what == "recovered": u.token_version = (u.token_version or 0) + 1
    assert wait_for(client, go, meanwhile).status_code == 401

@only_pg
def test_a_code_asked_for_during_the_change_opens_nothing_after_it(client):
    """The change has used up the open codes and isn't committed: this code comes after that and is mailed to the address that is being left."""
    with SessionLocal() as db: handle = db.get(M.User, "usr_riya").handle
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); u.email, u.email_verified = V, True; db.flush(); c = code(client, handle)
        db.commit()
    with SessionLocal() as db: assert db.query(M.OtpRequest).filter_by(user_id="usr_riya").order_by(M.OtpRequest.at.desc()).first().target == "riya@vibeloop.app"
    ratelimit.limiter.reset(); r = client.post("/auth/otp/verify", json={"identifier": handle, "code": c}); assert r.status_code == 400 and "token" not in r.json()
def test_a_code_from_before_this_rule_still_opens(client):
    with SessionLocal() as db: handle = db.get(M.User, "usr_riya").handle
    c = code(client, handle)
    with SessionLocal() as db: db.query(M.OtpRequest).filter_by(user_id="usr_riya").update({"target": None}); db.commit()
    ratelimit.limiter.reset(); assert client.post("/auth/otp/verify", json={"identifier": handle, "code": c}).status_code == 200
@pytest.mark.parametrize("written", ["Riya@VibeLoop.app", None])
def test_the_address_written_otherwise_is_the_same(client, written):
    with SessionLocal() as db: handle = db.get(M.User, "usr_riya").handle
    c = code(client, handle)
    with SessionLocal() as db: db.query(M.OtpRequest).filter_by(user_id="usr_riya").update({"target": written}); db.commit()
    ratelimit.limiter.reset(); assert client.post("/auth/otp/verify", json={"identifier": handle, "code": c}).status_code == 200
