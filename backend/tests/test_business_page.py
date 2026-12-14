"""R153 business profile: a page without papers, its own @ID, followers, staff take-down, erasure."""
from datetime import datetime
from app import models as M, models_ads as A, erase_extra
from app.business_page import open_now, IST
from app.db import SessionLocal
from tests.conftest import login
from tests.test_hiring import verified_employer, _ads_manager  # noqa: F401
from tests.test_org import biz, PNG
from tests.test_v4 import upload
from tests.test_v5 import set_features
import pytest
pytestmark = pytest.mark.usefixtures("dated")
P = {"handle": "shopkart.in", "about": "Phones and repairs", "showPhone": True, "showAddress": True}


def test_open_now():
    h = [{"open": "09:00", "close": "18:00"}, {"open": "20:00", "close": "02:00"}, None, None, None, None, None]
    at = lambda day, hh, mm=0: datetime(2026, 12, day, hh, mm, tzinfo=IST)      # 7 Dec 2026 is a Monday
    assert open_now(h, at(7, 9)) and not open_now(h, at(7, 18))
    assert open_now(h, at(8, 23)) and open_now(h, at(9, 1, 59)) and not open_now(h, at(9, 2))
    assert open_now(None) is None and open_now([None] * 7) is None

def test_page(client, admin, riya):
    biz(client, admin, riya); u1 = login(client, "u1@demo.vibeloop.app")
    assert client.put("/org/page", headers=riya, json=P).status_code == 403      # switch off
    set_features(client, admin, businessPage=True)
    assert client.put("/org/page", headers=u1, json=P).status_code == 404
    assert client.put("/org/page", headers=riya, json={**P, "handle": client.get("/me", headers=u1).json()["handle"]}).status_code == 409
    assert client.put("/org/page", headers=riya, json={**P, "about": "Official LoopVib support"}).status_code == 400
    theirs = upload(client, u1, "a.png", PNG)["url"]
    assert client.put("/org/page", headers=riya, json={**P, "logo": theirs}).status_code == 400
    logo = upload(client, riya, "logo.png", PNG)["url"]
    r = client.put("/org/page", headers=riya, json={**P, "logo": logo}); assert r.status_code == 200, r.text
    oid = r.json()["orgId"]; c = client.get("/companies/@shopkart.in", headers=u1).json()      # no GST, no FSSAI, nothing: still a page
    assert c["id"] == oid and c["verified"] is False and c["page"]["logo"] == logo and c["page"]["phone"] is None and c["page"]["address"] is None
    with SessionLocal() as db:      # the owner's own account is private: the business's logo is still for everybody
        from app.media_scope import is_open
        o = db.get(M.User, client.get("/me", headers=riya).json()["id"]); o.profile = {**(o.profile or {}), "social_private": True}; db.commit()
        assert is_open(db, db.get(M.MediaFile, logo[7:].split(".")[0]))
        o.profile = {**o.profile, "social_private": False}; db.commit()
    assert client.post("/me/handle", headers=u1, json={"handle": "shopkart.in"}).status_code >= 400      # the @ID is taken for people too
    assert client.put(f"/companies/{oid}/follow", headers=u1, json={"on": True}).json() == {"following": True}
    assert client.put(f"/companies/{oid}/follow", headers=u1, json={"on": True}).status_code == 200
    assert client.get(f"/companies/{oid}", headers=u1).json()["page"]["followers"] == 1
    assert client.put(f"/companies/{oid}/follow", headers=riya, json={"on": True}).status_code == 400
    assert client.put("/org/page", headers=riya, json={**P, "handle": "shopkart2"}).status_code == 200
    assert client.get("/companies/@shopkart.in", headers=u1).status_code == 404
    assert client.put("/org/page", headers=riya, json={**P, "handle": "shopkart3"}).status_code == 409      # once in 30 days
    client.put("/org/page", headers=riya, json={**P, "handle": "shopkart2", "live": False, "logo": logo})
    assert client.get(f"/companies/{oid}", headers=u1).status_code == 404      # the business switched it off itself
    client.put("/org/page", headers=riya, json={**P, "handle": "shopkart2", "logo": logo})
    with SessionLocal() as db: db.get(A.Advertiser, oid).status = "rejected"; db.commit()
    assert client.get(f"/companies/{oid}", headers=u1).status_code == 404
    with SessionLocal() as db: db.get(A.Advertiser, oid).status = "pending"; db.commit()
    # a report keeps the page's words, and staff who work in the business don't see or decide it
    from app.routes_speakup import saved_target, sealed_for
    r = client.post("/speakup", headers=u1, json={"category": "scam", "targetType": "biz_prof", "targetId": oid, "details": "Not a real shop"}); assert r.status_code == 200, r.text
    with SessionLocal() as db:
        t = db.query(M.Ticket).filter_by(target_type="biz_prof", target_id=oid).one(); owner = db.get(M.User, db.get(A.Advertiser, oid).owner_id); boss = db.query(M.User).filter_by(email="admin@vibeloop.app").one()
        assert P["about"] in saved_target(t)["label"] and owner.id in saved_target(t)["insiders"] and sealed_for(db, t, owner) and not sealed_for(db, t, boss)
    assert client.post(f"/admin/orgs/{oid}/page/remove", headers=riya, json={"reason": "mine"}).status_code == 403
    assert client.post(f"/admin/orgs/{oid}/page/remove", headers=admin, json={"reason": "copied pictures"}).status_code == 200
    assert client.get(f"/companies/{oid}", headers=u1).status_code == 404
    kept = next(o for o in client.get("/admin/orgs?status=all", headers=admin).json()["items"] if o["orgId"] == oid)["page"]["taken"]
    assert kept["about"] == P["about"] and kept["logo"] == logo and client.get(f"/admin/case-files/org/{oid}/{logo[7:]}", headers=admin).status_code == 200
    with SessionLocal() as db: assert db.get(M.MediaFile, logo[7:].split(".")[0]).public is False
    assert client.put("/org/page", headers=riya, json={**P, "handle": "shopkart2"}).status_code == 403
    client.post(f"/admin/orgs/{oid}/page/remove", headers=admin, json={"reason": "settled", "hold": False})
    assert client.put("/org/page", headers=riya, json={**P, "handle": "shopkart2"}).status_code == 200
    with SessionLocal() as db:
        erase_extra.run(db, client.get("/me", headers=riya).json()["id"]); db.commit()
        assert db.get(M.KV, ("biz_prof", oid)) is None and not db.query(M.Edge).filter_by(kind="bizfollow").count() and db.get(M.KV, ("biz_handle", "shopkart2")) is None

def test_verified_shows_contact_and_follow_feed(client, admin, riya):
    oid = verified_employer(client, admin, riya); u1 = login(client, "u1@demo.vibeloop.app")
    assert client.get(f"/companies/{oid}", headers=u1).json()["page"] is None      # switch off: the company page as before
    set_features(client, admin, businessPage=True, businessBuzz=True)
    assert client.put("/org/page", headers=riya, json={**P, "handle": "shopkart4"}).status_code == 200
    with SessionLocal() as db:
        o = db.get(M.User, client.get("/me", headers=riya).json()["id"]); o.phone, o.phone_verified = "+919876500001", False; db.commit()
    pg = lambda: client.get(f"/companies/{oid}", headers=u1).json()["page"]
    assert pg()["phone"] is None and pg()["address"].endswith("636701")      # a number not proved by code is never shown
    with SessionLocal() as db: db.get(M.User, client.get("/me", headers=riya).json()["id"]).phone_verified = True; db.commit()
    assert pg()["phone"] == "+919876500001"
    client.post("/org/updates", headers=riya, json={"text": "Grand opening this Sunday"})
    feed = lambda: client.get("/local/business-updates?following=true", headers=u1).json()["items"]
    assert feed() == []
    client.put(f"/companies/{oid}/follow", headers=u1, json={"on": True}); assert len(feed()) == 1


def test_category_buttons_and_closed_days(client, admin, riya):
    """LoopVib Business step 1: kept when an older app doesn't send them; Call and Directions show only with something real behind them."""
    oid = verified_employer(client, admin, riya); u1 = login(client, "u1@demo.vibeloop.app"); set_features(client, admin, businessPage=True)
    hrs = [{"open": "00:00", "close": "23:59"}] * 7; today = datetime.now(IST).strftime("%Y-%m-%d")
    full = {**P, "handle": "shopkart5", "hours": hrs, "showPhone": False, "showAddress": True, "category": "food",
            "buttons": {"message": True, "call": True, "directions": True}, "closed": ["2027-01-26"]}
    r = client.put("/org/page", headers=riya, json=full); assert r.status_code == 200, r.text
    assert r.json()["page"]["category"] == "food" and "food" in r.json()["categories"]
    pg = lambda: client.get(f"/companies/{oid}", headers=u1).json()["page"]
    assert pg()["buttons"] == ["message", "directions"] and pg()["openNow"] is True and pg()["closedToday"] is False      # no shown number: no Call button
    assert client.put("/org/page", headers=riya, json={**P, "handle": "shopkart5", "hours": hrs, "showAddress": True}).status_code == 200     # an older app
    assert pg()["category"] == "food" and pg()["closed"] == ["2027-01-26"]
    assert client.put("/org/page", headers=riya, json={**full, "closed": [today]}).status_code == 200
    assert pg()["openNow"] is False and pg()["closedToday"] is True
    for bad in ({"category": "weapons"}, {"buttons": {"pay": True}}, {"closed": ["25-12-2026"]}):
        assert client.put("/org/page", headers=riya, json={**full, **bad}).status_code in (400, 422)
