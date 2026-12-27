"""Organisation invitations (port of 6aa5566ed): only one's own are listed, the answer reads "accepted"/"declined",
the notice says what to do. biz() calls /business/account, so conftest turns the Ads Manager on for this file."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.conftest import login
from tests.test_org import biz, me
pytestmark = pytest.mark.usefixtures("dated")

def _ws(client, admin, riya):
    biz(client, admin, riya); u1 = login(client, "u1@demo.vibeloop.app")
    r = client.post("/org/members", headers=riya, json={"handle": me(client, u1)["handle"], "role": "member"}); assert r.status_code == 200, r.text
    return r.json()["orgId"], u1

def test_an_invitation_is_the_invited_persons_only(client):
    # riya's id is usr_riya; "_" is a LIKE wildcard, so a "%:usr_riya" pattern also matches usrXriya
    with SessionLocal() as db:
        db.add(M.KV(ns="org_invite", key="adv_x:usrXriya", value={"orgId": "adv_x", "orgName": "B", "userId": "usrXriya", "role": "member", "by": "b"})); db.commit()
    assert client.get("/org/invites", headers=login(client, "riya@vibeloop.app")).json()["items"] == []

def test_decline_says_declined(client, admin, riya):
    oid, u1 = _ws(client, admin, riya)
    r = client.post(f"/org/invites/{oid}/decline", headers=u1); assert r.status_code == 200, r.text
    assert r.json()["status"] == "declined"
    assert client.get("/org/invites", headers=u1).json()["items"] == []

def test_the_invite_notice_says_accept_or_decline(client, admin, riya):
    _ws(client, admin, riya)
    with SessionLocal() as db:
        n = db.query(M.Notice).filter(M.Notice.user_id == "u1", M.Notice.route == "OrgInvites").order_by(M.Notice.at.desc()).first()
    assert n and "Accept or decline" in n.body

# ---- port of 96a646a1b: every writer of the one workspace value waits for the others; seats are for known adults, also on accept
import threading
from app import routes_org as O
from tests.turns import blocked

@pytest.mark.parametrize("write", ["departments", "seats", "answer"])
def test_every_writer_of_a_workspace_waits_for_the_other(client, admin, riya, write):
    oid, u1 = _ws(client, admin, riya); out = []
    go = {"departments": lambda: client.put("/org/departments", headers=riya, json={"departments": ["Sales"]}),
          "seats": lambda: client.put(f"/admin/orgs/{oid}/seats", headers=admin, json={"seats": 9, "reason": "more people"}),
          "answer": lambda: client.post(f"/org/invites/{oid}/accept", headers=u1)}[write]
    with SessionLocal() as db:
        O.lock(db, oid); t = threading.Thread(target=lambda: out.append(go())); t.start(); assert blocked(t)
        org = O._org(db, oid); org["members"]["u9"] = {"role": "member", "addedAt": 1, "invitedBy": "x"}; O._save(db, oid, org); db.commit()
    t.join(20); assert out[0].status_code == 200, out[0].text
    with SessionLocal() as db:
        v = O._org(db, oid); assert "u9" in v["members"]
        assert {"departments": v["departments"] == ["Sales"], "seats": v["seats"] == 9, "answer": "u1" in v["members"]}[write]

@pytest.mark.parametrize("birth", [None, "2012-01-01"])
def test_only_a_known_adult_accepts(client, admin, riya, birth):
    oid, u1 = _ws(client, admin, riya)
    with SessionLocal() as db: u = db.get(M.User, "u1"); u.profile = {**(u.profile or {}), "birthDate": birth}; db.commit()
    assert client.post(f"/org/invites/{oid}/accept", headers=u1).status_code == 403
    assert len(client.get("/org/invites", headers=u1).json()["items"]) == 1      # still there, to decline
    assert client.post(f"/org/invites/{oid}/decline", headers=u1).json()["status"] == "declined"

def test_who_owns_a_business_cannot_join_another(client, admin, riya):
    """They would only ever see their own workspace, and could never leave this one."""
    from app import models_ads as A
    oid, u1 = _ws(client, admin, riya)
    with SessionLocal() as db: db.add(A.Advertiser(owner_id="u1", business_name="Own", email="o@o.test", category="food", phone="9876500002")); db.commit()
    r = client.post(f"/org/invites/{oid}/accept", headers=u1); assert r.status_code == 409 and "own business" in r.text
    with SessionLocal() as db: assert "u1" not in O._org(db, oid)["members"]
    assert client.post(f"/org/invites/{oid}/decline", headers=u1).json()["status"] == "declined"      # still there, to decline

OWN = {"businessName": "Own", "email": "o@o.test", "category": "food"}

def test_a_member_leaves_before_opening_their_own_business(client, admin, riya):
    oid, u1 = _ws(client, admin, riya); new = lambda: client.post("/business/account", headers=u1, json=OWN)  # noqa: E731
    assert client.post(f"/org/invites/{oid}/accept", headers=u1).status_code == 200
    r = new(); assert r.status_code == 409 and "Leave" in r.text
    assert client.delete("/org/members/u1", headers=u1).status_code == 200 and new().status_code == 200

def test_a_stale_seat_does_not_stop_a_new_business(client, admin, riya):
    oid, u1 = _ws(client, admin, riya)
    with SessionLocal() as db: db.merge(M.KV(ns="org_seat", key="u1", value={"orgId": oid})); db.commit()
    assert client.post("/business/account", headers=u1, json=OWN).status_code == 200

def test_who_is_in_both_can_still_leave(client, admin, riya):
    from app import models_ads as A
    oid, u1 = _ws(client, admin, riya); assert client.post(f"/org/invites/{oid}/accept", headers=u1).status_code == 200
    with SessionLocal() as db: db.add(A.Advertiser(owner_id="u1", business_name="Own", email="o@o.test", category="food", phone="9876500002")); db.commit()
    assert client.delete("/org/members/u1", headers=u1).status_code == 200
    with SessionLocal() as db: assert "u1" not in O._org(db, oid)["members"]
    assert client.get("/org", headers=u1).json()["myRole"] == "owner"

def test_a_stale_seat_does_not_take_the_workspace_lock(client, admin, riya):
    # vibeloop2 nit: membership is checked before the lock, so someone whose seat points at a workspace they are not in gets 404 at once
    oid, _ = _ws(client, admin, riya); u2 = login(client, "u2@demo.vibeloop.app")
    with SessionLocal() as db:
        db.merge(M.KV(ns="org_seat", key="u2", value={"orgId": oid})); db.commit()
    out = []
    with SessionLocal() as db:
        O.lock(db, oid); t = threading.Thread(target=lambda: out.append(client.put("/org/departments", headers=u2, json={"departments": ["X"]}))); t.start(); t.join(5)
        assert not t.is_alive(), "a non-member waited on the workspace lock"
        db.rollback()
    assert out[0].status_code == 404
