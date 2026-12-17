"""A complaint about a business without an order, and asking for a review: OFF by default, private, everybody asked the same."""
import pytest
from app import models as M, models_shop as S, shop_ask as Q, shop_base as B
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_business_more import shop as business
from tests.test_hiring import verified_employer, _ads_manager  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")
SAID = "The fan stopped after two days and nobody answers"


def test_off_is_gone(client, admin, riya):
    assert BASE["features"]["bizCases"] is False and BASE["features"]["shopReviewAsk"] is False
    oid, u1 = business(client, admin, riya)
    assert client.post(f"/companies/{oid}/cases", headers=u1, json={"text": SAID}).status_code == 404 and client.get("/org/cases", headers=riya).status_code == 404


def test_a_complaint_stays_between_the_two(client, admin, riya):
    oid, u1 = business(client, admin, riya, bizCases=True); u2 = login(client, "u2@demo.vibeloop.app"); url = f"/companies/{oid}/cases"
    assert client.post(url, headers=riya, json={"text": SAID}).status_code == 400 and client.post(url, headers=u1, json={"text": " " * 12}).status_code == 422
    r = client.post(url, headers=u1, json={"text": SAID}); assert r.status_code == 200, r.text
    cid = r.json()["id"]; assert client.post(url, headers=u1, json={"text": SAID}).status_code == 409
    got = client.get("/org/cases", headers=riya).json()["items"]; me = client.get("/me", headers=u1).json()
    assert [x["id"] for x in got] == [cid] and got[0]["name"] is None and me["id"] not in str(got) and me["name"] not in str(got)
    assert client.get("/org/cases", headers=u1).status_code == 404 and client.get(url, headers=u2).json()["items"] == []
    assert client.post(f"/org/cases/{cid}/answer", headers=riya, json={"text": "Bring it to us, we repair it."}).status_code == 200
    assert client.post(f"/org/cases/{cid}/answer", headers=u2, json={"text": "x"}).status_code == 404 and client.post(f"{url}/{cid}/say", headers=u2, json={"text": "x"}).status_code == 404
    # what the person writes to our team does not reach the business
    assert client.post(f"/support/tickets/{cid}/reply", headers=u1, json={"text": "Only for LoopVib"}).status_code == 200
    assert "Only for LoopVib" not in client.get("/org/cases", headers=riya).text and "Only for LoopVib" in client.get(url, headers=u1).text
    assert client.post(f"{url}/{cid}/solved", headers=riya).status_code == 404      # only the person ends it
    assert client.post(f"{url}/{cid}/solved", headers=u1).json()["open"] is False and client.post(f"/org/cases/{cid}/answer", headers=riya, json={"text": "Hello"}).status_code == 409
    assert [x["id"] for x in client.get("/org/cases?state=solved", headers=riya).json()["items"]] == [cid]
    named = client.post(url, headers=u1, json={"text": SAID, "showName": True}); assert named.status_code == 200 and client.get("/org/cases", headers=riya).json()["items"][0]["name"] == me["name"]


def test_speak_up_cannot_put_a_report_there(client, admin, riya):
    oid, u1 = business(client, admin, riya, bizCases=True, speakUp=True)
    r = client.post("/speakup", headers=u1, json={"category": "complaint", "targetType": "biz_case", "targetId": oid, "details": "for staff only"}); assert r.status_code >= 400, r.text
    assert client.get("/org/cases", headers=riya).json()["items"] == []


def test_everybody_is_asked_once(client, riya, monkeypatch):
    from app.cache import cache
    for k in ("shop", "shopReviews", "shopReviewAsk"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear(); who = [client.get("/me", headers=login(client, f"u{n}@demo.vibeloop.app")).json()["id"] for n in (1, 2, 3)]; now = M.now_ms(); done = now - 25 * B.HOUR
    def asked(uid):
        with SessionLocal() as db: return [n.title for n in db.query(M.Notice).filter(M.Notice.user_id == uid, M.Notice.title == "How was it at Ask Store?")]
    with SessionLocal() as db:
        db.merge(S.ShopStore(id="sst_ask", owner_id="usr_riya", name="Ask Store", state="open")); db.flush()
        for n, uid in enumerate(who):
            db.merge(S.ShopOrder(id=f"sor_ask{n}", number=f"ASK{n}", buyer_id=uid, key=f"ask{n}", pay_state="none")); db.flush()
            db.merge(S.ShopOrderPart(id=f"sop_ask{n}", order_id=f"sor_ask{n}", store_id="sst_ask", seller_id="usr_riya", state="delivered", state_at=done, service="standard")); db.flush()
            db.merge(S.ShopOrderLine(id=f"sol_ask{n}", part_id=f"sop_ask{n}", product_id="prd_ask", name="Fan", qty=1, price=100))
        db.add(S.ShopProblem(part_id="sop_ask0", buyer_id=who[0], what="broken", text="It broke", want="money"))      # not happy: asked all the same
        u = db.get(M.User, who[2]); u.settings = {**(u.settings or {}), "shop": {"off": ["ask"]}}
        db.merge(M.KV(ns="shop", key="reviewAsk", value={})); db.commit()
        assert Q.sweep(db) == 0      # the first run only notes the moment
        db.merge(M.KV(ns="shop", key="reviewAsk", value={"until": done - 1})); db.commit(); assert Q.sweep(db) == 2 and Q.sweep(db) == 0
    assert len(asked(who[0])) == 1 and len(asked(who[1])) == 1 and asked(who[2]) == []
    with SessionLocal() as db: u = db.get(M.User, who[2]); u.settings = {k: v for k, v in u.settings.items() if k != "shop"}; db.commit()
