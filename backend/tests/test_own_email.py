"""A phone-only account proves its own address: signed in, by its phone and by the address, in one session; never in front of who proved it."""
import pytest
from app import models as M, own_email as O, ratelimit, signup_proof as SP
from app.db import SessionLocal
from tests.test_signup_proof import V, code, enter, made, phone_only, users, wrong

UID, PH = "usr_byphone", "9876500077"
def row(ns=O.NS):
    with SessionLocal() as db: k = db.get(M.KV, (ns, UID)); return k.value if k else None
def inn(client): r = enter(client, code(client, PH), PH); assert r.status_code == 200, r.text; return {"Authorization": "Bearer " + r.json()["token"]}
def start(client, h): ratelimit.limiter.reset(); return client.post("/me/email/own/start", headers=h)
def confirm(client, h, p, e, **k): ratelimit.limiter.reset(); return client.post("/me/email/own/confirm", headers=h, json={"phoneCode": p, "emailCode": e, **k})
def begun(client):
    phone_only(client); h = inn(client); r = start(client, h); assert r.status_code == 200, r.text; c = r.json()["demoCodes"]; return h, c["phone"], c["email"]

def test_both_codes_prove_it(client):
    h, p, e = begun(client); r = confirm(client, h, p, e); assert r.status_code == 200 and r.json()["emailVerified"] is True
    assert users()[UID] == (True, True, True) and r.json()["payoutsPausedUntil"] > M.now_ms() and "e" not in row()
    assert client.get("/me", headers=h).status_code == 401 and client.get("/me", headers={"Authorization": "Bearer " + r.json()["token"]}).status_code == 200
    assert enter(client, code(client)).json()["user"]["id"] == UID
def test_the_password_stays(client):
    h, p, e = begun(client)
    with SessionLocal() as db: db.get(M.User, UID).password_hash = "hash"; db.commit()
    assert confirm(client, h, p, e).status_code == 200
    with SessionLocal() as db: assert db.get(M.User, UID).password_hash == "hash"
@pytest.mark.parametrize("bad", ["phone", "email", "both"])
def test_one_code_is_never_enough(client, bad):
    h, p, e = begun(client); a, b = (wrong(p) if bad != "email" else p), (wrong(e) if bad != "phone" else e)
    assert confirm(client, h, a, b).status_code == 400 and users()[UID] == (True, False, True) and row()["tries"] == 1
    assert confirm(client, h, p, e).status_code == 200
def test_five_wrong_ones_shut_it(client):
    h, p, e = begun(client)
    for _ in range(O.TRIES): assert confirm(client, h, p, wrong(e)).status_code == 400
    assert confirm(client, h, p, e).status_code == 400 and users()[UID] == (True, False, True)
def test_another_session_cannot_enter_them_and_costs_no_try(client):
    h, p, e = begun(client); other = inn(client)
    assert confirm(client, other, p, e).status_code == 400 and row()["tries"] == 0 and users()[UID] == (True, False, True)
    assert confirm(client, h, p, e).status_code == 200
@pytest.mark.parametrize("what", ["exp", "email", "phone"])
def test_too_late_or_moved(client, what):
    h, p, e = begun(client)
    with SessionLocal() as db:
        if what == "exp": k = db.get(M.KV, (O.NS, UID)); k.value = {**k.value, "exp": 1}
        else: setattr(db.get(M.User, UID), what, {"email": "else@example.com", "phone": "+919876500099"}[what])
        db.commit()
    assert confirm(client, h, p, e).status_code == 400
    with SessionLocal() as db: assert db.get(M.User, UID).email_verified is False
def test_they_are_no_sign_in_codes_and_used_once(client):
    h, p, e = begun(client); assert enter(client, e).status_code == 400 and enter(client, p, PH).status_code == 400
    r = confirm(client, h, p, e); n = {"Authorization": "Bearer " + r.json()["token"]}; assert confirm(client, n, p, e).status_code == 409 and start(client, n).status_code == 409
@pytest.mark.parametrize("late_first", [True, False])
def test_never_in_front_of_who_proved_it(client, late_first):
    """Older than the owner's account. If nobody had proved the address, it is simply the first."""
    phone_only(client); mine = None if late_first is False else made(client)["user"]["id"]
    h = inn(client); c = start(client, h).json()["demoCodes"]; assert confirm(client, h, c["phone"], c["email"]).status_code == 200
    assert (row(SP.LATE) is not None) is late_first
    mine = mine or UID
    r = enter(client, code(client)); assert r.json()["user"]["id"] == mine
    if late_first:
        assert {a["id"] for a in r.json()["accounts"]} == {mine, UID}
        with SessionLocal() as db: assert db.query(M.Notice).filter(M.Notice.user_id == mine, M.Notice.title.like("Another account%")).count() == 1
def test_google_takes_the_one_that_proved_it_first(client, monkeypatch):
    from app import google_signin as G, routes_integrations as RI
    monkeypatch.setattr(G, "verify", lambda t, ids: {"email": V, "sub": "123456789", "iat": 1}); monkeypatch.setattr(RI, "get_config", lambda db, k: {"enabled": True, "clientIds": "c"})
    phone_only(client); mine = made(client)["user"]["id"]; h = inn(client); c = start(client, h).json()["demoCodes"]; assert confirm(client, h, c["phone"], c["email"]).status_code == 200
    ratelimit.limiter.reset(); assert client.post("/auth/google", json={"idToken": "x" * 30}).json()["user"]["id"] == mine
def test_only_for_an_account_finished_by_phone(client, riya):
    assert start(client, riya).status_code == 409 and confirm(client, riya, "123456", "123456").status_code == 409
    assert client.post("/me/email/own/start").status_code == 401
@pytest.mark.parametrize("kw", [{"email_verified": True}, {"phone_verified": False}, {"role": "moderator"}])
def test_not_for_these(client, kw):
    phone_only(client); h = inn(client)
    with SessionLocal() as db:
        for k, v in kw.items(): setattr(db.get(M.User, UID), k, v)
        db.commit()
    assert start(client, h).status_code == 409
def test_three_tries_a_day(client):
    phone_only(client); h = inn(client)
    for _ in range(O.STARTS): assert start(client, h).status_code == 200
    assert start(client, h).status_code == 429
def test_a_full_address_takes_no_more_and_says_so_only_to_who_has_both(client):
    from tests.conftest import login
    from tests.test_user_app import put
    h, p, e = begun(client); made(client); ratelimit.limiter.reset()
    assert put(client, login(client, "admin@vibeloop.app"), "base", {"limits": {"maxAccounts": 1}}).status_code == 200
    assert confirm(client, h, p, wrong(e)).status_code == 400 and confirm(client, h, p, e).status_code == 409 and users()[UID] == (True, False, True) and row(SP.LATE) is None
def test_the_second_step_is_asked_too(client):
    phone_only(client); h = inn(client)
    with SessionLocal() as db: db.get(M.User, UID).totp_secret = "JBSWY3DPEHPK3PXP"; db.commit()
    c = start(client, h).json(); assert c["needsTotp"] is True and confirm(client, h, c["demoCodes"]["phone"], c["demoCodes"]["email"]).status_code == 400 and users()[UID][1] is False
def test_the_codes_are_kept_hashed(client):
    _, p, e = begun(client); assert p != row()["p"] and e != row()["e"] and set(row()) == {"sid", "email", "phone", "p", "e", "exp", "tries", "starts"} and len(row()["e"]) == 64
def test_changing_the_address_takes_the_late_mark_away(client):
    with SessionLocal() as db: db.merge(M.KV(ns=SP.LATE, key="usr_riya", value={})); db.commit()
    from tests.conftest import login
    h = login(client, "riya@vibeloop.app"); ratelimit.limiter.reset(); c = client.post("/me/email/change/start", headers=h, json={"newEmail": "r2@example.com"}).json()["demoCodes"]
    assert client.post("/me/email/change/confirm", headers=h, json={"currentCode": c["current"], "newCode": c["new"]}).status_code == 200
    with SessionLocal() as db: assert db.get(M.KV, (SP.LATE, "usr_riya")) is None
def test_an_older_account_that_moves_to_the_address_stays_behind(client):
    """The other door: riya is older than the owner of the new address."""
    from tests.conftest import login
    mine = made(client)["user"]["id"]
    with SessionLocal() as db: db.get(M.User, "usr_riya").created_at = 1; db.commit()
    h = login(client, "riya@vibeloop.app"); ratelimit.limiter.reset(); c = client.post("/me/email/change/start", headers=h, json={"newEmail": V}).json()["demoCodes"]
    assert client.post("/me/email/change/confirm", headers=h, json={"currentCode": c["current"], "newCode": c["new"]}).status_code == 200
    r = enter(client, code(client)); assert r.json()["user"]["id"] == mine and {a["id"] for a in r.json()["accounts"]} == {mine, "usr_riya"}
def test_the_proof_beside_a_change_of_address(client):
    """Never both: either the proof stands and the change comes after it, or the address has moved and the codes are refused."""
    import threading
    h, p, e = begun(client); ratelimit.limiter.reset(); c = client.post("/me/email/change/start", headers=h, json={"newEmail": "moved@example.com"}).json()["demoCodes"]; out, gate = {}, threading.Barrier(2); ratelimit.limiter.reset()
    def own(): gate.wait(10); out["own"] = client.post("/me/email/own/confirm", headers=h, json={"phoneCode": p, "emailCode": e}).status_code
    def move(): gate.wait(10); out["move"] = client.post("/me/email/change/confirm", headers=h, json={"currentCode": c["current"], "newCode": c["new"]}).status_code
    ts = [threading.Thread(target=f) for f in (own, move)]; [t.start() for t in ts]; [t.join(60) for t in ts]; assert not any(t.is_alive() for t in ts) and set(out) == {"own", "move"}
    with SessionLocal() as db: u = db.get(M.User, UID); at = u.email; ok = u.email_verified
    assert ok is True and at == ("moved@example.com" if out["move"] == 200 else V) and (out["own"] == 200 or out["move"] == 200) and all(x in (200, 400, 401, 409) for x in out.values()), out
def wait_for(client, go, during):
    """go() in a second connection while during(db) is done and not committed yet."""
    import threading
    from tests.test_review_account import backends, waits_for
    out = []; ratelimit.limiter.reset()
    with SessionLocal() as db:
        SP.hold(db, V); t = threading.Thread(target=lambda: out.append(go())); pid = backends(db); t.start(); assert waits_for(pid, 30) and not out, "it has to wait for the address"
        during(db); db.commit()
    t.join(30); assert out; return out[0]
@pytest.mark.parametrize("what", ["suspended", "erased"])
def test_suspended_or_erased_while_it_waited(client, what):
    h, p, e = begun(client)
    def stop(db):
        u = db.get(M.User, UID)
        if what == "suspended": u.suspended = True
        else: u.settings = {**(u.settings or {}), "deletedAt": 1}
    r = wait_for(client, lambda: client.post("/me/email/own/confirm", headers=h, json={"phoneCode": p, "emailCode": e}), stop); assert r.status_code == 403 and "token" not in r.json()
    with SessionLocal() as db: assert db.get(M.User, UID).email_verified is False
def test_expired_codes_leave_no_address_behind(client):
    h, p, e = begun(client)
    with SessionLocal() as db: k = db.get(M.KV, (O.NS, UID)); k.value = {**k.value, "exp": 1}; db.commit()
    assert confirm(client, h, p, e).status_code == 400 and set(row()) == {"starts"}
@pytest.mark.parametrize("bad", [{"e": "x"}, {"e": 5, "p": 5}, [], "x", {"p": "x"}])
def test_a_damaged_row_is_no_error(client, bad):
    h, p, e = begun(client)
    with SessionLocal() as db: db.get(M.KV, (O.NS, UID)).value = bad; db.commit()
    assert confirm(client, h, p, e).status_code == 400
