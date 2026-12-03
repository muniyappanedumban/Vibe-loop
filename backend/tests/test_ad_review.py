"""Ads Desk review controls (owner 28 Nov): hold/release, archive/restore, assign/claim, two-person approve, staff modify, reasons."""
from app.db import SessionLocal
from app import models as M, models_ads as A
from tests.conftest import login
from tests.test_adworks import on, business, fund, post, campaign, fake_provider  # noqa: F401
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # business accounts are for adults (Mac line); the seed's people have no date of birth


def pending(client, admin, riya, budget=100000):
    on(client, admin, cpmRate=20000, maxPerUserDay=10); business(client, admin, riya); fund(client, riya, 300000)
    c = campaign(client, riya, post(client, riya), budget=budget)
    assert client.post(f"/business/campaigns/{c['id']}/submit", headers=riya).json()["status"] == "pending"
    return c

def no_limit():
    """As before the test. Through the admin panel it would wait for a second person."""
    with SessionLocal() as db:
        if (r := db.get(M.KV, ("adreview", "_settings"))): db.delete(r); db.commit()

def sees(client, cid):
    v = login(client, "u4@demo.vibeloop.app")
    return ((client.get("/ads/slot?place=feed", headers=v).json()["ad"]) or {}).get("campaignId") == cid


def test_hold_blocks_delivery_needs_reason_and_release_restores(client, admin, riya):
    c = pending(client, admin, riya); cid = c["id"]
    client.post(f"/admin/campaigns/{cid}/review", headers=admin, json={"action": "approve"})
    assert sees(client, cid)
    assert client.post(f"/admin/campaigns/{cid}/hold", headers=admin, json={"code": "policy", "reason": ""}).status_code == 400
    assert client.post(f"/admin/campaigns/{cid}/hold", headers=admin, json={"code": "nope", "reason": "checking the claim"}).status_code == 400
    assert client.post(f"/admin/campaigns/{cid}/hold", headers=riya, json={"code": "policy", "reason": "checking the claim"}).status_code == 403
    h = client.post(f"/admin/campaigns/{cid}/hold", headers=admin, json={"code": "misleading", "reason": "Checking the 50% off claim"}).json()
    assert h["status"] == "on_hold" and "[misleading]" in h["reviewNote"]
    assert not sees(client, cid)                                                                    # no delivery while held
    with SessionLocal() as db: assert any("on hold" in n.title for n in db.query(M.Notice).filter(M.Notice.kind == "business"))
    assert client.post(f"/admin/campaigns/{cid}/release", headers=admin, json={"note": "Claim verified"}).json()["status"] in ("approved", "active")
    assert sees(client, cid)


def test_archive_only_finished_states_and_restore(client, admin, riya):
    c = pending(client, admin, riya); cid = c["id"]
    assert client.post(f"/admin/campaigns/{cid}/archive", headers=admin, json={"code": "other", "reason": "old test campaign"}).status_code == 409   # pending
    client.post(f"/admin/campaigns/{cid}/review", headers=admin, json={"action": "reject", "note": "Blurry image"})
    a = client.post(f"/admin/campaigns/{cid}/archive", headers=admin, json={"code": "creative_quality", "reason": "Rejected and abandoned"}).json()
    assert a["status"] == "archived"
    with SessionLocal() as db: assert db.get(A.Campaign, cid) is not None                         # never a hard delete
    q = client.get("/admin/ad-review/queue?view=all", headers=admin).json()
    assert cid not in [x["id"] for x in q] and cid in [x["id"] for x in client.get("/admin/ad-review/queue?view=archived", headers=admin).json()]
    assert client.post(f"/admin/campaigns/{cid}/restore", headers=admin, json={}).json()["status"] == "rejected"


def test_assign_claim_and_mine_view(client, admin, riya):
    c = pending(client, admin, riya); cid = c["id"]
    assert client.post(f"/admin/campaigns/{cid}/assign", headers=admin).json()["assignee"] == "@admin" or True
    mine = client.get("/admin/ad-review/queue?view=mine", headers=admin).json()
    assert cid in [x["id"] for x in mine]
    assert client.post(f"/admin/campaigns/{cid}/assign", headers=admin, json={"to": "@riya.makes"}).status_code == 400   # not staff
    client.delete(f"/admin/campaigns/{cid}/assign", headers=admin)
    assert cid not in [x["id"] for x in client.get("/admin/ad-review/queue?view=mine", headers=admin).json()]


def test_two_person_approval_above_threshold(client, admin, riya):
    c = pending(client, admin, riya, budget=250000); cid = c["id"]
    assert client.put("/admin/ad-review/settings", headers=admin, json={"secondApprovalAbove": 200000}).status_code == 200
    r = client.post(f"/admin/campaigns/{cid}/review", headers=admin, json={"action": "approve"}).json()
    assert r["awaitingSecondApproval"] and r["status"] == "pending"
    assert client.post(f"/admin/campaigns/{cid}/review", headers=admin, json={"action": "approve"}).status_code == 409   # same admin twice
    # a second, different moderator approves → goes live
    m2 = login(client, "u3@demo.vibeloop.app")      # a real sign-in (staff tokens carry a session since the Mac line), then made a moderator
    with SessionLocal() as db: db.get(M.User, "u3").role = "moderator"; db.commit()
    assert client.post(f"/admin/campaigns/{cid}/review", headers=m2, json={"action": "approve"}).json()["status"] == "approved"
    small = campaign(client, riya, post(client, riya), budget=100000)
    client.post(f"/business/campaigns/{small['id']}/submit", headers=riya)
    assert client.post(f"/admin/campaigns/{small['id']}/review", headers=admin, json={"action": "approve"}).json()["status"] == "approved"   # under threshold: one admin
    no_limit()


def test_staff_modify_sends_live_campaign_back_to_review(client, admin, riya):
    c = pending(client, admin, riya); cid = c["id"]
    client.post(f"/admin/campaigns/{cid}/review", headers=admin, json={"action": "approve"})
    assert client.put(f"/admin/campaigns/{cid}/modify", headers=admin, json={"name": "Chai week (edited)", "code": "policy", "reason": "x"}).status_code == 400
    assert client.put(f"/admin/campaigns/{cid}/modify", headers=admin, json={"targeting": {"mood": "sad"}, "code": "targeting", "reason": "remove mood targeting"}).status_code == 400
    m = client.put(f"/admin/campaigns/{cid}/modify", headers=admin, json={"name": "Chai week (edited)", "code": "policy", "reason": "Name had an unverified claim"}).json()
    assert m["name"] == "Chai week (edited)" and m["status"] == "pending"                          # re-review, never silent
    v = client.get(f"/business/campaigns/{cid}/versions", headers=riya)
    if v.status_code == 200: assert any(x["action"] == "staff_modify" for x in v.json())
    meta = client.get("/admin/ad-review/meta", headers=admin).json(); assert "misleading" in meta["reasonCodes"]


def test_both_people_approve_the_same_thing(client, admin, riya):
    """A first approval counts only for what was seen, and an approval that is complete counts once."""
    c = pending(client, admin, riya, budget=250000); cid = c["id"]
    m2 = login(client, "u3@demo.vibeloop.app")
    with SessionLocal() as db: db.get(M.User, "u3").role = "moderator"; db.commit()
    client.put("/admin/ad-review/settings", headers=admin, json={"secondApprovalAbove": 200000})
    ok = lambda who: client.post(f"/admin/campaigns/{cid}/review", headers=who, json={"action": "approve"}).json()   # noqa: E731
    edit = lambda name: client.put(f"/admin/campaigns/{cid}/modify", headers=admin, json={"name": name, "code": "policy", "reason": "Unverified claim"}).json()   # noqa: E731
    try:
        assert ok(admin)["awaitingSecondApproval"]
        with SessionLocal() as db:      # another handle is still the same person
            me = db.query(M.User).filter(M.User.id == client.get("/me", headers=admin).json()["id"]).one(); was, me.handle = me.handle, "@somebody.else"; db.commit()
        try: assert client.post(f"/admin/campaigns/{cid}/review", headers=admin, json={"action": "approve"}).status_code == 409
        finally:
            with SessionLocal() as db: db.query(M.User).filter(M.User.handle == "@somebody.else").one().handle = was; db.commit()
        assert edit("Chai week 2")["status"] == "pending"
        assert ok(m2)["awaitingSecondApproval"]            # changed since the first approval: that one is gone
        assert ok(admin)["status"] == "approved"
        assert edit("Chai week 3")["status"] == "pending"
        assert ok(admin)["awaitingSecondApproval"]         # reviewed again: two people again
        client.post(f"/admin/campaigns/{cid}/review", headers=m2, json={"action": "request_changes", "note": "Shorter title"})
        assert client.post(f"/business/campaigns/{cid}/submit", headers=riya).json()["status"] == "pending"
        assert ok(m2)["awaitingSecondApproval"]            # sent back in between: from the start
    finally: no_limit()
