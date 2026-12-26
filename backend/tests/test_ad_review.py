"""Ads Desk review controls: hold, archive, assign, two-person approval, staff edit of words. (The word "/business/" turns the Ads Manager on here: conftest.)"""
import time
import pytest
from app import ad_review as R, models as M, models_ads as A
from app.db import SessionLocal
from tests.test_ad_hold import biz, run, slot, st, staff  # noqa: F401
from tests.test_adworks import campaign, fake_provider, post  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")

WHY = {"code": "misleading", "reason": "Checking the claim"}
def do(client, h, cid, what, b=None): return client.post(f"/admin/campaigns/{cid}/{what}", json=b or {}, headers=h)
def rows(client, h, v="pending"):
    r = client.get(f"/admin/ad-review/queue?view={v}", headers=h); assert r.status_code == 200, r.text; return {x["id"]: x for x in r.json()}
def ok(client, h, cid): return client.post(f"/admin/campaigns/{cid}/review", json={"action": "approve", "seen": (rows(client, h).get(cid) or {}).get("seen")}, headers=h)
def edit(client, h, cid, **kw): return client.put(f"/admin/campaigns/{cid}/modify", json={**kw, **WHY}, headers=h)
def person(uid, role="campaign_reviewer"):
    from app.security import make_access
    with SessionLocal() as db:
        db.merge(M.User(id=uid, email=f"{uid}@vibeloop.app", handle=f"@{uid}", name=uid, role=role, password_hash="!x", suspended=False, hue=1, settings={})); db.commit(); return {"Authorization": "Bearer " + make_access(db.get(M.User, uid), auth=int(time.time()))}

@pytest.fixture()
def sent(run): return run(approve=False)
@pytest.fixture()
def two(client, admin, sent):
    assert client.put("/admin/ad-review/settings", json={"secondApprovalAbove": 100}, headers=admin).status_code == 200; yield sent
    with SessionLocal() as db: db.query(M.KV).filter_by(ns=R.NS, key=R.SET).delete(); db.commit()

def test_held_isnt_shown_and_staff_end_it(client, admin, riya, run):
    c = run()["id"]; assert slot(client) == c and do(client, admin, c, "hold", {**WHY, "reason": "       "}).status_code == 400 and do(client, riya, c, "hold", WHY).status_code == 403
    r = do(client, admin, c, "hold", WHY).json(); assert r["status"] == "paused" and "Checking the claim" in r["reviewNote"] and slot(client) is None and c in rows(client, admin, "held")
    assert biz(client, riya, c, "resume").status_code == 403 and staff(client, admin, c, "resume").json()["status"] == "approved" and slot(client) == c
    biz(client, riya, c, "pause"); assert c not in rows(client, admin, "held")

def test_held_before_its_review_it_is_still_not_reviewed(client, admin, sent):
    c = sent["id"]; do(client, admin, c, "hold", WHY); assert staff(client, admin, c, "resume").json()["status"] == "pending"

def test_archived_keeps_its_status_and_comes_back(client, admin, riya, sent):
    c = sent["id"]; assert do(client, admin, c, "archive", WHY).status_code == 409; staff(client, admin, c, "reject")
    assert do(client, admin, c, "archive", WHY).json()["status"] == "rejected" and c in rows(client, admin, "archived") and c not in rows(client, admin, "all")
    assert do(client, admin, c, "restore").status_code == 200 and c in rows(client, admin, "all") and do(client, admin, c, "restore").status_code == 409
    do(client, admin, c, "archive", WHY); assert biz(client, riya, c, "submit").status_code == 200 and c in rows(client, admin)      # sent in again

def test_its_wait_counts_from_when_it_was_sent(client, admin, sent):
    c = sent["id"]
    with SessionLocal() as db: db.get(A.Campaign, c).at = 1_000; db.commit()      # an old draft, sent today
    assert rows(client, admin)[c]["sentAt"] > M.now_ms() - 600_000 and rows(client, admin)[c]["at"] == 1_000
    staff(client, admin, c, "reject"); assert rows(client, admin, "rejected")[c]["sentAt"] is None

def test_assigned_only_to_who_may_review(client, admin, sent):
    c = sent["id"]; assert do(client, admin, c, "assign").status_code == 200 and c in rows(client, admin, "mine"); h = person("ar_rev"); person("ar_supp", "support")
    assert all(do(client, admin, c, "assign", {"to": t}).status_code == 400 for t in ("@riya.makes", "@nobody.here", "@ar_supp"))
    assert do(client, admin, c, "assign", {"to": "@ar_rev"}).json()["assignee"] == "@ar_rev" and c not in rows(client, admin, "mine") and c in rows(client, h, "mine")
    do(client, admin, c, "unassign"); assert c not in rows(client, h, "mine") and client.get("/admin/ad-review/creatives", headers=h).status_code == 200

def test_two_people_for_the_same_thing(client, admin, two):
    c = two["id"]; other = person("ar_rev"); assert staff(client, admin, c, "approve").status_code == 409      # not from a list that doesn't say what was shown
    assert ok(client, admin, c).json()["awaitingSecondApproval"] and st(c) == "pending" and rows(client, other)[c]["firstApproval"] and ok(client, admin, c).status_code == 409
    with SessionLocal() as db: db.get(M.Post, db.get(A.Campaign, c).post_id).text = "Something else"; db.commit()
    assert ok(client, other, c).json().get("awaitingSecondApproval") and ok(client, admin, c).json()["status"] == "approved"

@pytest.mark.parametrize("how", ["suspended", "no staff", "held", "sent back"])
def test_the_first_approval_is_over(client, admin, riya, two, how):
    c = two["id"]; h = person("ar_rev"); assert ok(client, h, c).json()["awaitingSecondApproval"]
    if how == "held": do(client, admin, c, "hold", WHY); staff(client, admin, c, "resume")
    elif how == "sent back": staff(client, admin, c, "request_changes"); biz(client, riya, c, "submit")
    else:
        with SessionLocal() as db: u = db.get(M.User, "ar_rev"); u.suspended, u.role = how == "suspended", "member" if how == "no staff" else u.role; db.commit()
    assert st(c) == "pending" and ok(client, admin, c).json().get("awaitingSecondApproval")

@pytest.mark.parametrize("bad", [[], {"secondApprovalAbove": "x"}, {"secondApprovalAbove": -1}, {}])
def test_an_unreadable_limit_asks_for_two(client, admin, two, bad):
    with SessionLocal() as db: db.get(M.KV, (R.NS, R.SET)).value = bad; db.commit()
    assert ok(client, admin, two["id"]).json().get("awaitingSecondApproval")

def test_fewer_second_looks_need_two_people(client, admin, two):
    h = person("ar_conf", "ops_admin"); r = client.put("/admin/ad-review/settings", json={"secondApprovalAbove": None}, headers=h); assert r.status_code == 202 and client.get("/admin/ad-review/meta", headers=admin).json()["secondApprovalAbove"] == 100

def test_changed_between_opening_and_approving(client, admin, sent):
    c = sent["id"]; s = rows(client, admin)[c]["seen"]
    with SessionLocal() as db: db.get(M.Post, db.get(A.Campaign, c).post_id).text = "Something else"; db.commit()
    assert client.post(f"/admin/campaigns/{c}/review", json={"action": "approve", "seen": s}, headers=admin).status_code == 409 and ok(client, admin, c).json()["status"] == "approved"

def test_who_edits_it_doesnt_approve_it(client, admin, sent):
    c = sent["id"]; one, other = person("ar_rev"), person("ar_mod", "moderator"); r = edit(client, one, c, title="First", budget=1); assert r.json()["creative"]["title"] == "First" and r.json()["budget"] == sent["budget"]
    assert edit(client, other, c, title="Second").status_code == 200 and edit(client, other, c, title="Second").status_code == 400
    assert ok(client, one, c).status_code == ok(client, other, c).status_code == 409 and ok(client, admin, c).json()["status"] == "approved"

def test_edited_while_running_or_paused_it_is_reviewed_again(client, admin, riya, run):
    c, d = run()["id"], run()["id"]; slot(client); biz(client, riya, d, "pause"); assert edit(client, admin, c, name="Tea week").json()["status"] == "pending"
    assert edit(client, admin, d, name="Tea week").json()["status"] == "paused" and biz(client, riya, d, "resume").json()["status"] == "pending" and slot(client) is None

@pytest.mark.parametrize("how", ["owner", "member", "unreadable"])
def test_nobody_decides_their_own_ad(client, sent, how):
    c = sent["id"]; h = person("ar_mod", "moderator"); aid = sent["advertiserId"]
    with SessionLocal() as db:
        adv = db.get(A.Advertiser, aid); was = adv.owner_id
        if how == "owner": adv.owner_id = "ar_mod"
        else: db.merge(M.KV(ns="org", key=aid, value={"members": {"ar_mod": {"role": "analyst"}} if how == "member" else 7}))
        db.commit()
    try:
        assert {client.post(f"/admin/campaigns/{c}/review", json={"action": a, "note": "x"}, headers=h).status_code for a in ("approve", "reject", "request_changes", "cancel")} == {403}
        assert {do(client, h, c, w, WHY).status_code for w in ("hold", "assign", "archive")} == {403} and edit(client, h, c, title="Mine").status_code == 403 and st(c) == "pending"
    finally:
        with SessionLocal() as db: db.get(A.Advertiser, aid).owner_id = was; db.query(M.KV).filter_by(ns="org", key=aid).delete(); db.commit()
