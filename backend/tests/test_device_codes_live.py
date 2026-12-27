"""A code shown or an approval given counts only while the sign-in that did it lives."""
import threading
import pytest
from app import models as M, ratelimit
from app.db import SessionLocal
from tests.test_address_lock import only_pg
from tests.test_signup_proof import V, code, enter, made
from tests.turns import blocked

UID = "usr_riya"
def handle():
    with SessionLocal() as db: return db.get(M.User, UID).handle
def show(client, h): ratelimit.limiter.reset(); return client.post("/me/device-code", headers=h).json()["code"]
def use(client, c): ratelimit.limiter.reset(); return client.post("/auth/device-code", json={"handle": handle(), "code": c})
def ask(client): ratelimit.limiter.reset(); return client.post("/auth/device-approve", json={"handle": handle()}, headers={"x-device-name": "by::0"}).json()
def approve(client, h, q): ratelimit.limiter.reset(); r = client.post(f"/me/device-approvals/{q['requestId']}", headers=h, json={"approve": True}); assert r.status_code == 200; return q
def collect(client, q): ratelimit.limiter.reset(); return client.post("/auth/device-approve/poll", json={"requestId": q["requestId"], "secret": q["secret"]})
def code_way(client, h): c = show(client, h); return lambda: use(client, c)
def approval_way(client, h): q = approve(client, h, ask(client)); return lambda: collect(client, q)
WAYS = {"code": code_way, "approval": approval_way}
def fine(r): return r.status_code == 200 and bool(r.json().get("token") or r.json().get("mfaTicket"))
def shut(r): return "token" not in r.json() and "mfaTicket" not in r.json() and (r.status_code == 400 or r.json().get("status") == "expired")
def again(client):
    from tests.conftest import login
    return login(client, "riya@vibeloop.app")

def everywhere(client, h): assert client.post("/auth/logout-all", headers=h).status_code == 200
def this_one(client, h):
    with SessionLocal() as db: from app.session_end import end; end(db, UID); db.commit()
def the_others(client, h): o = again(client); assert client.post("/me/sessions/revoke-others", headers=o).status_code == 200
def recovery(client, h):
    from tests.conftest import login
    from tests.test_staff_recover import recover
    assert recover(client, login(client, "admin@vibeloop.app")).status_code == 200
def change(client, h):
    o = again(client); ratelimit.limiter.reset(); c = client.post("/me/email/change/start", headers=o, json={"newEmail": V}).json()["demoCodes"]
    assert client.post("/me/email/change/confirm", headers=o, json={"currentCode": c["current"], "newCode": c["new"]}).status_code == 200
def version(client, h):      # a second step taken off by staff: no session is ended, the version goes up
    with SessionLocal() as db: u = db.get(M.User, UID); u.token_version = (u.token_version or 0) + 1; db.commit()
def suspended(client, h):
    with SessionLocal() as db: db.get(M.User, UID).suspended = True; db.commit()
ENDS = {f.__name__: f for f in (everywhere, this_one, the_others, recovery, change, version, suspended)}

@pytest.mark.parametrize("way", WAYS)
def test_the_normal_way_still_works_once(client, riya, way):
    go = WAYS[way](client, riya); assert fine(go()) and shut(go())
@pytest.mark.parametrize("way", WAYS)
@pytest.mark.parametrize("ends", ENDS)
def test_before_and_after(client, riya, way, ends):
    go = WAYS[way](client, riya); ENDS[ends](client, riya); assert shut(go()), ends
@pytest.mark.parametrize("way", WAYS)
def test_of_the_one_that_stays_it_stays(client, riya, way):
    """Signing out the OTHERS ends nothing of one's own."""
    go = WAYS[way](client, riya); assert client.post("/me/sessions/revoke-others", headers=riya).status_code == 200; assert fine(go())
def test_a_request_asked_before_can_be_approved_by_a_new_sign_in(client, riya):
    q = ask(client); everywhere(client, riya); approve(client, again(client), q); assert fine(collect(client, q))
@only_pg
@pytest.mark.parametrize("way", WAYS)
@pytest.mark.parametrize("ends", ["sessions", "version"])
def test_it_waits_for_a_sign_out_that_runs(client, riya, way, ends):
    go = WAYS[way](client, riya); out = []; ratelimit.limiter.reset()
    with SessionLocal() as db:
        from app.session_end import end
        end(db, UID); u = db.get(M.User, UID)
        if ends == "version": u.token_version = (u.token_version or 0) + 1
        db.flush(); t = threading.Thread(target=lambda: out.append(go())); t.start(); assert blocked(t) and not out, "it has to wait"
        db.commit()
    t.join(30); assert out and shut(out[0])
@only_pg
@pytest.mark.parametrize("way", WAYS)
def test_written_while_the_sign_out_runs(client, riya, way):
    """Shown or given by a session that is being ended, after the one that ends it has looked."""
    with SessionLocal() as db:
        from app.session_end import end
        end(db, UID); db.flush(); go = WAYS[way](client, riya) ; db.commit()
    assert shut(go())
@only_pg
@pytest.mark.parametrize("way", WAYS)
def test_two_at_once_are_one_sign_in(client, riya, way):
    go = WAYS[way](client, riya); out, gate = [], threading.Barrier(2)
    def one(): gate.wait(10); out.append(go())
    ts = [threading.Thread(target=one) for _ in range(2)]; [t.start() for t in ts]; [t.join(30) for t in ts]; assert len(out) == 2 and sum(fine(r) for r in out) == 1
@only_pg
@pytest.mark.parametrize("way", WAYS)
def test_beside_an_erasure_no_circle(client, riya, way):
    go = WAYS[way](client, riya); out = []
    with SessionLocal() as db:
        u = db.get(M.User, UID, with_for_update=True); t = threading.Thread(target=lambda: out.append(go())); t.start(); assert blocked(t) and not out
        db.query(M.OtpRequest).filter_by(user_id=UID).delete(); u.settings = {**(u.settings or {}), "deletedAt": 1}; db.commit()
    t.join(30); assert out and shut(out[0])
@pytest.mark.parametrize("mark", [None, "", "Pixel 9", "by", "by:x", "by::x", "by:nobody:0", "by:::0", "BY::0"])
def test_a_mark_that_cannot_be_read_opens_nothing(client, riya, mark):
    for way, find in (("code", "device"), ("approval", "push")):
        go = WAYS[way](client, riya)
        with SessionLocal() as db: r = db.query(M.OtpRequest).filter_by(user_id=UID, channel=find).order_by(M.OtpRequest.at.desc(), M.OtpRequest.id.desc()).first(); r.target = mark; db.commit()
        assert shut(go()), (way, mark)
def test_a_session_of_somebody_else_is_no_mark(client, riya, admin):
    from tests.conftest import login
    login(client, "admin@vibeloop.app")
    with SessionLocal() as db: sid = db.query(M.AuthSession).filter(M.AuthSession.user_id != UID, M.AuthSession.revoked_at.is_(None)).first().id; tv = db.get(M.User, UID).token_version or 0
    go = code_way(client, riya)
    with SessionLocal() as db: db.query(M.OtpRequest).filter_by(user_id=UID, channel="device").update({"target": f"by:{sid}:{tv}"}); db.commit()
    assert shut(go())
def test_the_name_of_a_phone_is_no_mark(client, riya):
    """ask() names the new phone "by::0" on purpose: not approved, it opens nothing, and the owner sees the name as it is."""
    q = ask(client); assert client.get("/me/device-approvals", headers=riya).json()["items"][0]["device"] == "by::0" and collect(client, q).json()["status"] == "pending"
# ---- owed from the address-lock layer: the second account of an address, by its @ID
@pytest.mark.parametrize("which", [0, 1])
def test_a_mailed_code_opens_either_account_of_an_address(client, which):
    two = [made(client)["user"], made(client)["user"]]; assert two[0]["id"] != two[1]["id"]; me = two[which]
    r = enter(client, code(client, me["handle"]), me["handle"]); assert r.status_code == 200 and r.json()["user"]["id"] == me["id"]

def old_token():
    """A token from before sessions: no sid."""
    from app.security import make_access
    with SessionLocal() as db: return {"Authorization": "Bearer " + make_access(db.get(M.User, UID), None, None)}
@pytest.mark.parametrize("way", WAYS)
def test_a_token_without_a_session_counts_by_its_version(client, riya, way):
    from app.security import decode_access
    h = old_token(); assert not decode_access(h["Authorization"][7:]).get("sid")
    assert fine(WAYS[way](client, h)()); go = WAYS[way](client, h); version(client, riya); assert shut(go())
@only_pg
@pytest.mark.parametrize("token", ["old", "with a session"])
def test_an_approval_that_waited_through_a_sign_out_is_none(client, riya, token):
    """It was let in before, waits for the row, and the person is read again after everybody was signed out: the new version must not become its mark."""
    h = old_token() if token == "old" else riya; q = ask(client); out = []; ratelimit.limiter.reset()
    with SessionLocal() as db:
        db.query(M.OtpRequest).filter_by(id=q["requestId"]).with_for_update().one()
        t = threading.Thread(target=lambda: out.append(client.post(f"/me/device-approvals/{q['requestId']}", headers=h, json={"approve": True}))); t.start(); assert blocked(t) and not out
        version(client, riya); db.rollback()
    t.join(30); assert out and out[0].status_code == 401
    r = collect(client, q).json(); assert r["status"] == "pending" and "token" not in r
    with SessionLocal() as db: x = db.get(M.OtpRequest, q["requestId"]); assert x.verified is False and x.target == "by::0"      # the phone's own name, as ask() gave it
def test_the_mark_of_the_code_that_is_used(client, riya, monkeypatch):
    """Between looking for the row and the check another code is shown, by a sign-in that is ended then: its digits don't go by the first one's mark, and it isn't used up."""
    from app import auth_otp, routes_device_login as D
    from tests.conftest import login
    show(client, riya); other = login(client, "riya@vibeloop.app"); real, second = D._held, []
    def held(db, *w):
        x = real(db, *w)
        if not second:
            db.commit(); second.append(show(client, other)); client.post("/auth/logout", headers=other)
        return x
    monkeypatch.setattr(D, "_held", held); monkeypatch.setattr(D, "_lives", lambda db, r, u: True)
    h = handle(); ratelimit.limiter.reset()
    real_check = auth_otp.check
    monkeypatch.setattr(auth_otp, "check", lambda db, u, **k: real_check(db, u, **{**k, "code": second[0]}))
    assert shut(client.post("/auth/device-code", json={"handle": h, "code": "000000"}))
    with SessionLocal() as db: assert db.query(M.OtpRequest).filter_by(user_id=UID, channel="device").order_by(M.OtpRequest.at.desc(), M.OtpRequest.id.desc()).first().used_at is None
