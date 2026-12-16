"""The shop's reviews, compare, other stores, prices and reports, with a real order behind them."""
import pytest
from sqlalchemy import select
from app import models as M, models_shop as S
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import buy, do, ok, photo, put, shop  # noqa: F401  shop is the fixture

@pytest.fixture
def x(shop, monkeypatch):  # noqa: F811
    for p in ("shopReviews", "shopCompare"): monkeypatch.setitem(BASE["features"], p, True)
    return shop
def got(x, pid, h=None):
    """Bought and delivered."""
    h = h or x.buyer; ok(put(x, pid, 1, h)); p = buy(x, h)["parts"][0]["id"]
    do(x, p, "accept"); do(x, p, "packed", media=[photo(x.c, x.seller)]); code = ok(x.c.get("/shop/orders", headers=h))["items"][0]["parts"][0]["doorCode"]; do(x, p, "picked_up"); do(x, p, "delivered", code=code); return p
def url(pid, end="reviews"): return f"/shop/products/{pid}/{end}"
def stars(pid):
    with SessionLocal() as db: i = db.get(S.ShopItem, pid); return i.stars_sum, i.stars_n

def test_only_who_received_it_and_the_stars_stay_right(x):
    pid = x.rice; say = {"stars": 5, "kind": "full", "text": "Soft and fresh"}
    assert x.c.post(url(pid), headers=x.buyer, json=say).status_code == 403 and ok(x.c.get(url(pid), headers=x.buyer))["canWrite"] is False
    got(x, pid); assert ok(x.c.get(url(pid), headers=x.buyer))["canWrite"] is True
    assert ok(x.c.get("/shop/orders", headers=x.buyer))["items"][0]["parts"][0]["lines"][0]["canReview"] is True
    assert x.c.post(url(pid), headers=x.buyer, json={"stars": 5, "kind": "hype", "text": "x" * 81}).status_code == 422 and x.c.post(url(pid), headers=x.buyer, json={"stars": 5, "kind": "idea"}).status_code == 422
    r = ok(x.c.post(url(pid), headers=x.buyer, json={**say, "gifted": True})); assert r["gifted"] and r["mine"] and stars(pid) == (5, 1)
    assert ok(x.c.get("/shop/orders", headers=x.buyer))["items"][0]["parts"][0]["lines"][0]["canReview"] is False
    again = ok(x.c.post(url(pid), headers=x.buyer, json={"stars": 3})); assert again["id"] == r["id"] and stars(pid) == (3, 1)
    got(x, pid, x.other); ok(x.c.post(url(pid), headers=x.other, json={"stars": 4})); assert stars(pid) == (7, 2)
    d = ok(x.c.get(url(pid), headers=x.other)); assert (d["count"], d["stars"], d["by"]["3"], d["own"]["stars"]) == (2, 3.5, 1, 4)
    ok(x.c.patch(f"/admin/reviews/{r['id']}", headers=x.admin, json={"status": "hidden"})); assert stars(pid) == (4, 1)
    assert x.c.post(url(pid), headers=x.buyer, json=say).status_code == 409      # staff hid it: not simply written again
    ok(x.c.patch(f"/admin/reviews/{r['id']}", headers=x.admin, json={"status": "visible"})); assert stars(pid) == (7, 2)
    ok(x.c.delete(f"/me/reviews/{r['id']}", headers=x.buyer)); assert stars(pid) == (4, 1) and ok(x.c.get(url(pid), headers=x.buyer))["canWrite"] is True

def test_the_store_answers_and_cannot_review_itself(x):
    got(x, x.rice); r = ok(x.c.post(url(x.rice), headers=x.buyer, json={"stars": 2, "text": "Late"})); a = f"/shop/stores/{x.sid}/reviews/{r['id']}/answer"
    assert x.c.put(a, headers=x.other, json={"text": "no"}).status_code == 404
    assert ok(x.c.put(a, headers=x.seller, json={"text": "Sorry, we hurry now"}))["answer"]["text"] and ok(x.c.get(url(x.rice), headers=x.buyer))["items"][0]["answer"]["text"] == "Sorry, we hurry now"
    with SessionLocal() as db: assert db.scalar(select(M.Notice).where(M.Notice.route == "ShopReviews")).params == {"id": x.rice}
    assert ok(x.c.get(f"/shop/stores/{x.sid}/reviews", headers=x.seller))["items"][0]["product"]["name"] == "Rice"
    no = x.c.delete(f"/me/reviews/{r['id']}", headers=x.seller); assert no.status_code == 404

def test_erasing_the_writer_takes_the_stars_back(x):
    from app.shop_erase import erase
    got(x, x.rice); ok(x.c.post(url(x.rice), headers=x.buyer, json={"stars": 5}))
    with SessionLocal() as db: erase(db, db.scalar(select(M.Review.author_id).where(M.Review.target_id == x.rice))); db.commit()
    assert stars(x.rice) == (0, 0)

def test_compare_prices_like_and_report(x):
    d = ok(x.c.get(f"/shop/compare?ids={x.rice},{x.dal}", headers=x.buyer)); assert [i["id"] for i in d["items"]] == [x.rice, x.dal] and {"In stock", "How it comes", "Returns"} <= {r["name"] for r in d["rows"]} and all(len(r["values"]) == 2 for r in d["rows"])
    assert x.c.get(f"/shop/compare?ids={x.rice}", headers=x.buyer).status_code == 422
    assert ok(x.c.get(url(x.rice, "others"), headers=x.buyer)) == [] and ok(x.c.get(url(x.rice, "like"), headers=x.buyer)) == []
    assert [p["price"] for p in ok(x.c.get(url(x.rice, "prices"), headers=x.buyer))] == [5000]
    for _ in range(2): ok(x.c.post(url(x.rice, "report"), headers=x.buyer, json={"why": "fake", "text": "Copied box"}))
    with SessionLocal() as db: assert [r.reason_code for r in db.scalars(select(M.Report).where(M.Report.target == f"product:{x.rice}"))] == ["fake"]

def test_off_is_gone(x, monkeypatch):
    monkeypatch.setitem(BASE["features"], "shopReviews", False); monkeypatch.setitem(BASE["features"], "shopCompare", False)
    for p in (url(x.rice), f"/shop/compare?ids={x.rice},{x.dal}", url(x.rice, "others"), url(x.rice, "prices"), f"/shop/stores/{x.sid}/reviews"): assert x.c.get(p, headers=x.seller if "stores" in p else x.buyer).status_code == 404, p

def test_the_waiting_payment_is_named_only_while_it_waits(x):
    ok(put(x, x.rice, 1)); assert buy(x)["payOrderId"] is None


def test_staff_taking_a_review_down_counts_the_stars_again(x):
    got(x, x.rice); r = ok(x.c.post(url(x.rice), headers=x.buyer, json={"stars": 1, "text": "bad words"})); before = stars(x.rice)
    do = lambda a: ok(x.c.post(f"/admin/shop/desks/reviews/{r['id']}", headers=x.admin, json={"action": a, "reason": "bad words", "values": {}}))      # noqa: E731
    do("hide"); assert stars(x.rice)[1] == before[1] - 1
    do("show"); assert stars(x.rice) == before
