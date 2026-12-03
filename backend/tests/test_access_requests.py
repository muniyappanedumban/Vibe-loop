"""R136 item 3: asking for a feature. Off = 404; one request at a time; nobody decides their own; a yes is one grant in access.py; the checks come first."""
import pytest
from app import models as M, access as AC
from app.access_requests import AccessRequest
from app.config_resolver import BASE
from app.db import SessionLocal
pytestmark = pytest.mark.usefixtures("dated")
F = "hd_export"

@pytest.fixture
def on(monkeypatch):
    from app.cache import cache
    for k in ("access_v2", "accessRequests"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()

def ask(c, h, **k): return c.post("/me/access/requests", headers=h, json={"feature": F, "mode": "both", **k})
def decide(c, h, i, action="approve"): return c.post(f"/admin/access/requests/{i}/decide", headers=h, json={"action": action, "reason": "looks right to me"})
def policy(c, admin, f=F, **k): return c.put(f"/admin/access/policies/{f}", headers=admin, json={"reason": "test of a policy", **k})


def test_off_is_404(client, riya, admin, monkeypatch):
    assert BASE["features"]["accessRequests"] is False and ask(client, riya).status_code == 404 and client.get("/admin/access/requests", headers=admin).status_code == 404
    monkeypatch.setitem(BASE["features"], "accessRequests", True); from app.cache import cache; cache.clear(); assert ask(client, riya).status_code == 404      # needs access_v2 too

def test_ask_approve_grant(client, riya, admin, on):
    assert ask(client, riya, feature="money").status_code == 404
    i = ask(client, riya, note=" please ").json(); assert i["status"] == "pending" and i["note"] == "please" and not i["canResubmit"] and ask(client, riya).status_code == 409
    assert client.get("/admin/access/requests", headers=riya).status_code == 403
    q = client.get("/admin/access/requests", headers=admin).json()["items"]; assert [(x["id"], x["missing"], x["own"]) for x in q] == [(i["id"], [], False)]
    r = decide(client, admin, i["id"]).json(); assert r["status"] == "approved" and "decided_by" not in r and decide(client, admin, i["id"]).status_code == 409
    with SessionLocal() as db:
        a = AC.access(db, db.get(M.User, "usr_riya"), F); assert (a["allowed"], a["layer"], a["why"]) == (True, 3, "granted")
        assert db.query(AC.AccessGrant).filter_by(subject_id="usr_riya", feature=F).count() == 1 and db.query(M.Notice).filter_by(user_id="usr_riya", body="looks right to me").count() == 1
    assert ask(client, riya).status_code == 409      # has it
    with SessionLocal() as db: db.query(AC.AccessGrant).update({"revoked_at": M.now_ms()}); db.commit()
    assert client.get("/me/access/requests", headers=riya).json()[0]["canResubmit"] and ask(client, riya).status_code == 200

def test_withdraw_reject_and_again(client, riya, admin, on):
    i = ask(client, riya).json()["id"]; assert client.post(f"/me/access/requests/{i}/withdraw", headers=admin).status_code == 404
    assert client.post(f"/me/access/requests/{i}/withdraw", headers=riya).json()["status"] == "withdrawn" and client.post(f"/me/access/requests/{i}/withdraw", headers=riya).status_code == 409 and decide(client, admin, i).status_code == 409
    j = ask(client, riya).json()["id"]; x = decide(client, admin, j, "reject").json(); assert x["status"] == "rejected" and x["reason"] == "looks right to me" and x["canResubmit"]
    with SessionLocal() as db: assert db.query(AC.AccessGrant).filter_by(subject_id="usr_riya").count() == 0

def test_nobody_decides_their_own(client, admin, on):
    i = ask(client, admin).json()["id"]; assert decide(client, admin, i).status_code == 403

def test_the_checks_come_first(client, riya, admin, on):
    assert policy(client, admin, documents=["gstin"]).status_code == 400 and policy(client, admin, f="money").status_code == 404
    p = policy(client, admin, mobile=True, documents=["pan"], valid_days=30).json(); assert p["manual_review"] is True and p["pinned"]
    with SessionLocal() as db: db.get(M.User, "usr_riya").phone_verified = False; db.commit()
    assert ask(client, riya).json()["detail"]["missing"] == ["mobile", "document:pan"]
    from app.trust_models import TrustDoc
    with SessionLocal() as db: db.get(M.User, "usr_riya").phone_verified = True; db.add(TrustDoc(user_id="usr_riya", kind="pan", status="accepted")); db.commit()
    i = ask(client, riya).json()["id"]
    with SessionLocal() as db: db.query(TrustDoc).update({"status": "expired"}); db.commit()
    assert decide(client, admin, i).status_code == 409
    with SessionLocal() as db: db.query(TrustDoc).update({"status": "accepted"}); db.commit()
    assert decide(client, admin, i).status_code == 200
    with SessionLocal() as db: g = db.query(AC.AccessGrant).one(); assert g.end_at - g.start_at == 30 * 86_400_000

def test_adults_only_stays(client, riya, admin, on):
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.profile = {k: v for k, v in (u.profile or {}).items() if k != "birthDate"}; db.commit()
    from app.entitlements import keys
    f = next(k for k in keys() if k in AC.ADULT_ONLY); assert "adult" in ask(client, riya, feature=f).json()["detail"]["missing"]

def test_config_staff_cannot_give_away_what_is_sold(client, riya, admin, on):
    i = ask(client, riya).json()["id"]
    with SessionLocal() as db: db.get(M.User, "u5").role = "config_manager"; db.commit()
    from tests.conftest import login
    c = login(client, "u5@demo.vibeloop.app"); assert client.get("/admin/access/requests", headers=c).status_code == 200
    assert decide(client, c, i).status_code == 403 and client.post("/admin/access/grants", headers=c, json={"subject": "user", "subjectId": "usr_riya", "feature": F, "model": "free", "reason": "a small gift"}).status_code == 403
    with SessionLocal() as db: assert db.query(AC.AccessGrant).count() == 0 and db.get(AccessRequest, i).status == "pending"
    assert decide(client, c, i, "reject").status_code == 200

def test_the_note_is_in_the_export_and_goes_with_the_account(client, riya, on):
    from app import export_tables as X
    from app.routes_trust import PURGE_KEEP, _user_fk_columns
    ask(client, riya, note="my words"); assert "note" in X.OWN["access_requests"] and ("access_requests", "user_id") in _user_fk_columns() and "access_requests" not in PURGE_KEEP
