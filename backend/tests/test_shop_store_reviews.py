"""Stars for a store, a visit and a delivery; the written reasons for taking a review down, the second look, and what a review said before."""
import pytest
from sqlalchemy import select
from app import models as M, models_shop as S
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import buy, do, ok, photo, put, shop  # noqa: F401  shop is the fixture
from tests.test_shop_reviews import got

@pytest.fixture
def x(shop, monkeypatch):  # noqa: F811
    for p in ("shopReviews", "storeReviews", "reviewRules"): monkeypatch.setitem(BASE["features"], p, True)
    return shop
def rate(x, about, ref, h=None, **b): return x.c.post("/shop/ratings", headers=h or x.buyer, json={"about": about, "id": ref, "stars": 5, **b})
def page(x, of="store", h=None): return ok(x.c.get(f"/shop/stores/{x.sid}/ratings?of={of}", headers=h or x.other))
def visit(x, h=None, state="came"):
    with SessionLocal() as db:
        uid = db.scalar(select(S.ShopAddress.user_id).order_by(S.ShopAddress.at)) if h is None else h
        b = S.ShopBooking(store_id=x.sid, user_id=uid, key="visit-key-1", what="Table", from_at=M.now_ms() - 9_000_000, until_at=M.now_ms() - 5_000_000, people=2, state=state, data={}); db.add(b); db.commit(); return b.id

def test_only_after_it_happened_and_once_for_each(x):
    ok(put(x, x.rice, 1)); p = buy(x)["parts"][0]["id"]; assert rate(x, "store", p).status_code == 404      # still on its way
    do(x, p, "accept"); do(x, p, "packed", media=[photo(x.c, x.seller)]); code = ok(x.c.get("/shop/orders", headers=x.buyer))["items"][0]["parts"][0]["doorCode"]; do(x, p, "picked_up"); do(x, p, "delivered", code=code)
    assert rate(x, "store", p, x.other).status_code == 404 and rate(x, "store", p, x.seller).status_code == 404      # somebody else's order
    assert ok(x.c.get(f"/shop/ratings/store/{p}", headers=x.buyer)) == {"store": {"id": x.sid, "name": "Selvi Foods"}, "canWrite": True, "own": None}
    r = ok(rate(x, "store", p, text="Kind people")); assert ok(rate(x, "store", p, stars=3, text="Slow today"))["id"] == r["id"]
    own = ok(x.c.get(f"/shop/ratings/store/{p}", headers=x.buyer))["own"]; assert own["stars"] == 3 and [(b["stars"], b["text"]) for b in own["before"]] == [(5, "Kind people")]
    ok(rate(x, "delivery", p, stars=2, text="Left at the wrong door")); d = page(x)
    assert (d["name"], d["items"][0]["text"]) == ("Selvi Foods", "Slow today") and d["delivery"]["stars"] == 2 and d["visit"]["stars"] is None
    assert page(x, "delivery")["items"] == [] and page(x, "delivery", x.seller)["items"][0]["text"] == "Left at the wrong door"      # the words about a delivery: store and staff only

def test_a_visit_after_the_store_checked_the_code(x):
    b = visit(x, state="yes"); assert rate(x, "visit", b).status_code == 404
    with SessionLocal() as db: db.get(S.ShopBooking, b).state = "came"; db.commit()
    r = ok(rate(x, "visit", b, stars=4, text="Good table")); assert page(x, "visit")["visit"]["count"] == 1
    ok(x.c.put(f"/shop/stores/{x.sid}/reviews/{r['id']}/answer", headers=x.seller, json={"text": "Come again"})); assert page(x, "visit")["items"][0]["answer"]["text"] == "Come again"
    with SessionLocal() as db: assert db.scalar(select(M.Notice).where(M.Notice.route == "ShopRatings")).params == {"id": x.sid}

def test_taken_down_for_a_written_reason_and_a_second_look(x):
    p = got(x, x.rice); r = ok(rate(x, "store", p, text="Call me on my number")); ok(rate(x, "store", p, text="Call my number now")); desk = f"/admin/shop/desks/store-reviews/{r['id']}"
    d = ok(x.c.get(desk, headers=x.admin)); assert "hide" not in {a["key"] for a in d["actions"]} and "hide-private" in {a["key"] for a in d["actions"]} and any(f[0] == "It said before" for f in d["facts"])
    ok(x.c.get("/admin/shop/desks/store-reviews?tab=all", headers=x.admin)); ok(x.c.post(desk, headers=x.admin, json={"action": "hide-private", "reason": "a phone number"}))
    assert page(x)["items"] == [] and rate(x, "store", p).status_code == 409
    with SessionLocal() as db: assert "private details" in db.scalar(select(M.Notice).where(M.Notice.route == "AccountStanding")).body
    st = ok(x.c.get("/me/standing", headers=x.buyer)); assert [v["id"] for v in st["removedReviews"]] == [r["id"]]
    ask = {"kind": "review", "target": r["id"], "reason": "It was the number of the store"}
    assert x.c.post("/appeals", headers=x.other, json=ask).status_code == 404
    a = ok(x.c.post("/appeals", headers=x.buyer, json=ask)); ok(x.c.post(f"/admin/appeals/{a['id']}/decide", headers=x.admin, json={"decision": "reverse"})); assert len(page(x)["items"]) == 1
    ok(x.c.put("/admin/shop/desks/store-reviews", headers=x.admin, json={"values": {"words": "Be fair."}, "reason": "read by our lawyer"})); assert ok(x.c.get("/shop/review-rules", headers=x.buyer))["words"] == "Be fair."
    ok(x.c.get("/admin/shop/desks/false-reviews", headers=x.admin))

def test_leaving_and_deleting_take_the_history_too(x):
    from app.shop_erase import erase
    p = got(x, x.rice); r = ok(rate(x, "store", p, text="One")); ok(rate(x, "store", p, text="Two"))
    with SessionLocal() as db:
        assert db.get(M.KV, ("review_was", r["id"])); erase(db, db.get(M.Review, r["id"]).author_id); db.commit(); assert not db.get(M.KV, ("review_was", r["id"]))
    ok(rate(x, "store", p, text="Three")); ok(x.c.delete(f"/me/reviews/{r['id']}", headers=x.buyer))
    with SessionLocal() as db: assert not db.get(M.Review, r["id"]) and not db.get(M.KV, ("review_was", r["id"]))

def test_off_is_as_before(x, monkeypatch):
    p = got(x, x.rice); r = ok(x.c.post(f"/shop/products/{x.rice}/reviews", headers=x.buyer, json={"stars": 5, "text": "Soft"}))
    for f in ("storeReviews", "reviewRules"): monkeypatch.setitem(BASE["features"], f, False)
    assert rate(x, "store", p).status_code == 404 and x.c.get(f"/shop/stores/{x.sid}/ratings", headers=x.buyer).status_code == 404 and x.c.get("/shop/review-rules", headers=x.buyer).status_code == 404
    assert "removedReviews" not in ok(x.c.get("/me/standing", headers=x.buyer)) and x.c.post("/appeals", headers=x.buyer, json={"kind": "review", "target": r["id"], "reason": "please look again"}).status_code == 404
    assert "hide" in {a["key"] for a in ok(x.c.get(f"/admin/shop/desks/reviews/{r['id']}", headers=x.admin))["actions"]}
    ok(x.c.post(f"/shop/products/{x.rice}/reviews", headers=x.buyer, json={"stars": 4, "text": "Soft"}))
    with SessionLocal() as db: assert not db.get(M.KV, ("review_was", r["id"]))
