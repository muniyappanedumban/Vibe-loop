"""What staff may do to other staff: nothing that only the owner may do (routes_security)."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.conftest import login


def _set(uid, **k):
    with SessionLocal() as db:
        u = db.get(M.User, uid)
        for f, v in k.items(): setattr(u, f, v)
        db.commit(); return u.email

def _state(uid):
    with SessionLocal() as db: u = db.get(M.User, uid); return u.totp_secret, u.token_version


@pytest.mark.parametrize("what", ["2fa-reset", "sessions/revoke"])
def test_security_staff_cannot_touch_the_owner_or_other_staff(client, admin, what):
    _set("u4", role="moderator", totp_secret="kept"); h = login(client, _set("u5", role="security_admin"))
    _set("usr_admin", totp_secret="kept")
    for uid in ("usr_admin", "u4"):
        before = _state(uid)
        assert client.post(f"/admin/users/{uid}/{what}", headers=h).status_code == 403
        assert _state(uid) == before
    assert client.post(f"/admin/users/usr_riya/{what}", headers=h).status_code == 200     # what they are there for
    assert client.post(f"/admin/users/u4/{what}", headers=admin).status_code == 200       # the owner may


def test_nobody_drops_their_own_second_factor_without_a_code(client, admin):
    assert client.post("/admin/users/usr_admin/2fa-reset", headers=admin).status_code == 403


@pytest.mark.parametrize("what", ["2fa-reset", "sessions/revoke"])
def test_staff_confirm_it_is_them_first(client, admin, monkeypatch, what):
    """A stolen staff session that is older than a few minutes is not enough."""
    from app import stepup
    monkeypatch.setattr(stepup, "fresh", lambda authorization: False)
    r = client.post(f"/admin/users/usr_riya/{what}", headers=admin); assert r.status_code == 401 and "step_up_required" in r.text


def _flag(uid):
    with SessionLocal() as db:
        f = M.SpamFlag(user_id=uid, kind="test", detail="x"); db.add(f); db.commit(); return f.id

def _appeal(uid):
    with SessionLocal() as db:
        a = M.Appeal(user_id=uid, kind="restrict", target="", reason="please look again"); db.add(a); db.commit(); return a.id


def test_nobody_decides_a_case_about_themselves(client, admin):
    h = login(client, _set("u5", role="moderator")); p = lambda path, b, who=h: client.post(path, headers=who, json=b).status_code
    assert p(f"/admin/spam/{_flag('u5')}", {"action": "clear"}) == 403 and p(f"/admin/appeals/{_appeal('u5')}/decide", {"decision": "reverse"}) == 403
    assert p(f"/admin/spam/{_flag('u1')}", {"action": "clear"}) == 200 and p(f"/admin/appeals/{_appeal('u1')}/decide", {"decision": "reverse"}) == 200


def test_only_the_owner_decides_about_staff(client, admin):
    _set("u4", role="analyst"); h = login(client, _set("u5", role="moderator")); p = lambda path, b, who=h: client.post(path, headers=who, json=b).status_code
    for uid in ("u4", "usr_admin"):
        assert p(f"/admin/spam/{_flag(uid)}", {"action": "suspend"}) == 403 and p(f"/admin/appeals/{_appeal(uid)}/decide", {"decision": "reverse"}) == 403
        with SessionLocal() as db: assert not db.get(M.User, uid).suspended
    assert p(f"/admin/spam/{_flag('u4')}", {"action": "restrict"}, admin) == 200


def test_finance_staff_cannot_pay_themselves(client, admin):
    h = login(client, _set("u5", role="finance_admin"))
    b = lambda uid: {"creatorId": uid, "amount": 500, "reason": "goodwill for a test", "idempotencyKey": f"self-{uid}-0001"}
    assert client.post("/admin/ledger/adjustments", headers=h, json=b("u5")).status_code == 403
    assert client.post("/admin/ledger/adjustments", headers=h, json=b("u1")).status_code in (200, 202)
    with SessionLocal() as db:
        db.add(M.Order(id="or_self", user_id="u5", kind="plan", amount=100, status="paid", provider="razorpay")); db.commit()
    assert client.post("/admin/money/refunds", headers=h, json={"orderId": "or_self", "reason": "changed my mind"}).status_code == 403


def test_a_child_safety_report_never_locks_the_owner_out(client, admin):
    _set("u5", role="moderator")
    with SessionLocal() as db:
        from app.child_safety import KINDS
        i = M.Incident(id="in_boss", kind=sorted(KINDS)[0], user_id="usr_admin", severity="high", title="t", detail="x"); db.add(i); db.commit()
    h = login(client, _set("u5"))
    from app.child_safety import AGENCIES
    assert client.post("/admin/child-safety/cases/in_boss/hold", headers=h, json={"reason": "evidence"}).status_code == 200
    assert client.post("/admin/child-safety/cases/in_boss/report", headers=h, json={"agency": sorted(AGENCIES)[0], "reference": "R-1234", "reason": "reported"}).status_code == 200
    with SessionLocal() as db: assert not db.get(M.User, "usr_admin").suspended


def test_no_setting_turns_off_the_second_step_of_staff(client, monkeypatch):
    from app import routes_security as S
    monkeypatch.setattr(S, "ua", lambda db, k: False if k == "security.twoFactor" else True)
    with SessionLocal() as db:
        one = lambda role: S.mfa_on(db, M.User(role=role, totp_secret="x"))
        assert one("owner") and one("moderator") and not one("creator")
