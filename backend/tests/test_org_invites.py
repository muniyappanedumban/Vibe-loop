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
