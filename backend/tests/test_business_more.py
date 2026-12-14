"""LoopVib Business step 4: numbers are counts and never people, a business is reviewed once per person and answers in public,
the customers list never carries words; each part is gone while its switch is off."""
from app import models as M
from app.db import SessionLocal
from tests.test_v5 import set_features
from tests.conftest import login
import pytest
from tests.test_business_page import P
from tests.test_hiring import verified_employer, _ads_manager  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")

ALL = dict(businessPage=True, reviews=True, bizNumbers=True, bizReviews=True, bizCustomers=True)

def shop(client, admin, riya, **f):
    oid = verified_employer(client, admin, riya); set_features(client, admin, **{"businessPage": True, **f})
    assert client.put("/org/page", headers=riya, json={**P, "handle": "shopkart7"}).status_code == 200
    return oid, login(client, "u1@demo.vibeloop.app")

def test_off_is_gone(client, admin, riya):
    oid, u1 = shop(client, admin, riya)
    assert client.post(f"/companies/{oid}/tap", headers=u1, json={"what": "visit"}).status_code == 404
    assert client.get("/org/numbers", headers=riya).status_code == 404 and client.get("/org/customers", headers=riya).status_code == 404
    assert client.get(f"/companies/{oid}/reviews", headers=u1).status_code == 404
    assert client.post(f"/companies/{oid}/reviews", headers=u1, json={"rating": 5}).status_code == 404

def test_numbers_count_taps_not_people(client, admin, riya):
    oid, u1 = shop(client, admin, riya, **ALL)
    for what in ("visit", "visit", "call"): assert client.post(f"/companies/{oid}/tap", headers=u1, json={"what": what}).json()["counted"] is True
    assert client.post(f"/companies/{oid}/tap", headers=riya, json={"what": "visit"}).json()["counted"] is False      # the owner's own look
    assert client.post(f"/companies/{oid}/tap", headers=u1, json={"what": "buy"}).status_code == 422
    n = client.get("/org/numbers?days=7", headers=riya).json()
    assert n["total"] == {"visit": 2, "call": 1, "directions": 0, "message": 0} and len(n["perDay"]) == 7 and n["perDay"][-1]["visit"] == 2
    assert client.get("/org/numbers", headers=u1).status_code == 404 and client.get("/org/numbers?days=5", headers=riya).status_code == 422
    with SessionLocal() as db:
        rows = db.query(M.KV).filter(M.KV.ns == "biznum").all(); me = client.get("/me", headers=u1).json()["id"]
        assert len(rows) == 1 and me not in str(rows[0].value) and me not in rows[0].key

def test_review_once_and_the_owner_answers(client, admin, riya):
    oid, u1 = shop(client, admin, riya, **ALL)
    assert client.post(f"/companies/{oid}/reviews", headers=riya, json={"rating": 5, "text": "we are great"}).status_code == 400
    r = client.post(f"/companies/{oid}/reviews", headers=u1, json={"rating": 2, "text": "Slow service"}); assert r.status_code == 200, r.text
    rid = r.json()["id"]
    assert client.post(f"/companies/{oid}/reviews", headers=u1, json={"rating": 4, "text": "Better now"}).json()["id"] == rid      # again = changed
    got = client.get(f"/companies/{oid}/reviews", headers=riya).json()
    assert got["count"] == 1 and got["avg"] == 4 and got["items"][0]["reply"] is None
    assert client.put(f"/org/reviews/{rid}/reply", headers=u1, json={"text": "no"}).status_code == 404      # only the business answers
    assert client.put(f"/org/reviews/{rid}/reply", headers=riya, json={"text": "Thank you, we added a second counter."}).status_code == 200
    seen = client.get(f"/companies/{oid}/reviews", headers=u1).json()
    assert seen["items"][0]["reply"]["text"].startswith("Thank you") and seen["mine"]["rating"] == 4
    gone = client.delete(f"/me/reviews/{rid}", headers=u1); assert gone.status_code == 200
    with SessionLocal() as db: assert db.get(M.KV, ("bizrev_reply", rid)) is None      # the answer went with its review
    assert client.get(f"/companies/{oid}/reviews", headers=u1).json()["count"] == 0

def test_customers_are_counts_and_times(client, admin, riya):
    oid, u1 = shop(client, admin, riya, **ALL)
    me, them = client.get("/me", headers=riya).json()["id"], client.get("/me", headers=u1).json()["id"]
    with SessionLocal() as db:
        c = M.Conv(group=False, members=[me, them]); db.add(c); db.flush()
        db.add(M.ChatMsg(conv_id=c.id, sender=them, text="Do you have size 8 in stock?")); db.add(M.ChatMsg(conv_id=c.id, sender=them, text="hello?")); db.commit(); cid = c.id
    r = client.get("/org/customers?days=30", headers=riya).json()
    x = next(i for i in r["items"] if i["id"] == them); w = r["waiting"]      # the demo account has other chats too
    assert r["count"] == len(r["items"]) and x["messages"] == 2 and x["answered"] is False and x["convId"] == cid
    assert "size 8" not in str(r) and "text" not in x
    with SessionLocal() as db: db.add(M.ChatMsg(conv_id=cid, sender=me, text="Yes")); db.commit()
    assert client.get("/org/customers", headers=riya).json()["waiting"] == w - 1
    with SessionLocal() as db: c = db.get(M.Conv, cid); c.state = {**(c.state or {}), me: {"locked": True}}; db.commit()
    assert all(i["convId"] != cid for i in client.get("/org/customers", headers=riya).json()["items"])      # a locked chat's name stays behind its PIN
    assert client.get("/org/customers", headers=u1).status_code == 403 and client.get("/org/customers?days=5", headers=riya).status_code == 422


def test_message_button_opens_the_chat_and_only_when_shown(client, admin, riya):
    oid, u1 = shop(client, admin, riya, **ALL)
    assert client.post(f"/companies/{oid}/message", headers=u1).status_code == 404            # the shop has not switched the button on
    assert client.put("/org/page", headers=riya, json={**P, "handle": "shopkart7", "buttons": {"message": True}}).status_code == 200
    assert "message" in client.get(f"/companies/{oid}", headers=u1).json()["page"]["buttons"]
    r = client.post(f"/companies/{oid}/message", headers=u1); assert r.status_code == 200, r.text
    cid = r.json()["convId"]
    assert client.post(f"/companies/{oid}/message", headers=u1).json()["convId"] == cid       # one chat per pair, not a new one each tap
    assert client.post(f"/companies/{oid}/message", headers=riya).status_code == 400          # the owner cannot message their own shop
    assert client.get("/org/numbers?days=7", headers=riya).json()["total"]["message"] == 2
