"""Sending by courier or post: no "sent" without the slip, the time to send, the days, the number on a slip, late, and who may see it."""
import datetime as dt
import pytest
from app import models as M, models_shop as S, shop_base as B, shop_send as SE
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import buy, do, ok, photo, put, shop  # noqa: F401  (shop is the fixture)

SLIP = "EA123456785IN"
def at(*a): return int(dt.datetime(*a, tzinfo=B.IST).timestamp() * 1000)

def test_when_it_must_go():
    f = lambda t, closed=(): SE.send_by(t, 120, 1080, 660, set(closed))  # noqa: E731
    assert f(at(2026, 12, 16, 10, 0)) == at(2026, 12, 16, 12, 0) and f(at(2026, 12, 16, 18, 0)) == at(2026, 12, 16, 20, 0)
    assert f(at(2026, 12, 16, 18, 1)) == at(2026, 12, 17, 11, 0) and f(at(2026, 12, 19, 19, 0)) == at(2026, 12, 21, 11, 0)      # Saturday evening: Monday
    assert f(at(2026, 12, 20, 9, 0)) == at(2026, 12, 21, 11, 0) and f(at(2026, 12, 24, 20, 0), ["2026-12-25"]) == at(2026, 12, 26, 11, 0)

def test_the_check_digit(): assert SE.post_ok(SLIP) and not SE.post_ok("EA123456784IN")

@pytest.fixture
def sent(shop):
    from app.kvutil import kv_put
    x = shop
    with SessionLocal() as db:
        s = db.get(S.ShopStore, x.sid); s.services = [*s.services, "courier"]
        kv_put(db, "shop", "courierList", {"post": {"name": "India Post", "form": "AA999999999AA", "page": "https://www.indiapost.gov.in/?n={number}", "stateFrom": 2, "stateTo": 4, "indiaFrom": 3, "indiaTo": 6, "rules": {"IN": True}}, "shut": {"name": "Shut", "rules": {"IN": False}}}); db.commit()
    ok(put(x, x.dal, 1)); o = buy(x); x.oid, x.p = o["id"], o["parts"][0]["id"]
    with SessionLocal() as db: db.get(S.ShopOrderPart, x.p).service = "courier"; db.commit()
    do(x, x.p, "accept"); return x
def get(x, h=None, code=200): return ok(x.c.get(f"/shop/sends/{x.p}", headers=h or x.buyer), code)
def post(x, what, h=None, code=200, **b): return ok(x.c.post(f"/shop/sends/{x.p}/{what}", headers=h or x.seller, json=b), code)
def edit(x, **v):
    with SessionLocal() as db: r = db.get(M.KV, ("shopsend", x.p)); r.value = {**r.value, **v}; db.commit()
def tick():
    with SessionLocal() as db: return SE.sweep(db)

def test_no_sent_without_the_slip(sent):
    x = sent; b = get(x); assert b["sendBy"] and not b["late"] and "companies" not in b; get(x, x.other, 404)
    post(x, "sent", code=409, company="post", number=SLIP)      # not packed
    do(x, x.p, "packed", media=[photo(x.c, x.seller)]); do(x, x.p, "picked_up", 409)
    post(x, "sent", code=422, company="post"); post(x, "sent", code=409, company="shut", number=SLIP); post(x, "sent", code=422, company="post", number="12345"); post(x, "sent", x.buyer, 404, company="post", number=SLIP)
    assert post(x, "sent", code=409, company="post", number="EA123456784IN")["detail"]["code"] == "check"
    v = post(x, "sent", company="post", number="ea 123456785 in"); assert v["state"] == "picked_up" and v["number"] == SLIP and v["days"] == [1, 2]      # the same city
    b = get(x); assert b["page"].endswith(SLIP) and b["day"] == 0 and b["step"] is None and not b["late"] and b["canGot"]
    edit(x, until=1); post(x, "sent", company="post", number=SLIP); assert get(x)["until"] == 1      # the promised day stays (SAFETY_23 no. 6)
    with SessionLocal() as db:
        p = db.get(S.ShopOrderPart, x.p); a = SE.parcel(db, db.get(S.ShopOrder, p.order_id), p); assert SLIP in a["say"] and a["host"] == "www.indiapost.gov.in"
    assert post(x, "got", x.buyer)["state"] == "delivered"

def test_a_photo_is_enough(sent):
    x = sent; do(x, x.p, "packed", media=[photo(x.c, x.seller)]); v = post(x, "sent", company="post", photo=photo(x.c, x.seller)); assert v["number"] is None and v["page"] is None and "vsig=" in get(x)["slip"]
    assert post(x, "sent", company="post", number=SLIP)["number"] == SLIP and get(x)["slip"]

def test_late_to_send(sent):
    x = sent; assert tick() == 0; post(x, "choice", x.buyer, 409, choice="money"); now = M.now_ms()
    edit(x, by=now + 60_000); assert tick() == 1 and tick() == 0
    edit(x, by=now - 1); assert tick() == 1 and tick() == 0 and get(x)["canChoose"]
    assert post(x, "choice", x.buyer, choice="wait")["canChoose"]; assert post(x, "choice", x.buyer, choice="money")["state"] == "cancelled"

def test_late_to_arrive_opens_a_ticket(sent):
    x = sent; do(x, x.p, "packed", media=[photo(x.c, x.seller)]); post(x, "sent", company="post", number=SLIP); day = 86_400_000
    edit(x, until=M.now_ms() - 1); assert tick() == 1 and get(x)["late"] and not get(x)["ticket"]
    edit(x, until=M.now_ms() - 3 * day); assert tick() == 1 and get(x)["ticket"] and tick() == 0
    post(x, "choice", x.buyer, choice="person")
    with SessionLocal() as db: assert [(r.state, r.want) for r in db.query(S.ShopProblem).filter_by(part_id=x.p)] == [("staff", "money")]

def test_the_desk_of_late_parcels(sent, admin):
    x = sent; now = M.now_ms(); u = "/admin/shop/desks/late-parcels"; rows = lambda t="send": ok(x.c.get(f"{u}?tab={t}", headers=admin))["rows"]      # noqa: E731
    assert rows() == [] and rows("way") == []; edit(x, by=now - 2 * 86_400_000 - 1); r = rows(); assert [i["id"] for i in r] == [x.p] and r[0]["cells"][5] == 2 and r[0]["cells"][3] == "Not sent yet" and rows("way") == []
    edit(x, sentAt=now - 1, until=now - 1, company={"id": "post", "name": "India Post"}, number=SLIP, choice="money"); assert rows() == [] and rows("way")[0]["cells"][6] == "Wants the money back"
    one = x.c.get(f"{u}/{x.p}", headers=admin); assert ok(one)["actions"] == [] and SLIP in one.text and "address" not in one.text; ok(x.c.get(u, headers=x.buyer), 403)

def test_days_and_offices(sent, monkeypatch):
    x = sent; u = f"/shop/stores/{x.sid}/send-days"
    assert ok(x.c.get(u, headers=x.seller))["items"][0]["india"] == [3, 6]; ok(x.c.put(u, headers=x.seller, json={"company": "post", "india": [5, 99]}), 422)
    r = ok(x.c.put(u, headers=x.seller, json={"company": "post", "india": [5, 9]}))["items"][0]; assert r["own"] and r["india"] == [5, 9] and r["state"] == [2, 4]
    assert not ok(x.c.put(u, headers=x.seller, json={"company": "post"}))["items"][0]["own"]; ok(x.c.get(u, headers=x.buyer), 404)
    c = ok(x.c.get(f"/shop/stores/{x.sid}/counters", headers=x.seller)); assert c["hours"] is None and all(i["metres"] <= 10_000 for i in c["items"])

def test_the_company_is_asked_rarely(sent, monkeypatch):
    x = sent; do(x, x.p, "packed", media=[photo(x.c, x.seller)]); post(x, "sent", company="post", number=SLIP); n = []
    monkeypatch.setitem(SE.ASK, "post", lambda db, k: n.append(k) or {"step": "At the sorting office", "place": "Salem"})
    assert get(x)["step"]["place"] == "Salem" and get(x)["step"] and n == [SLIP]; edit(x, asked=0); get(x); assert len(n) == 2

def test_a_second_slip_never_moves_the_promised_day(sent):
    x = sent; do(x, x.p, "packed", media=[photo(x.c, x.seller)]); post(x, "sent", company="post", number=SLIP); a = get(x)
    r = x.c.put(f"/shop/stores/{x.sid}/send-days", headers=x.seller, json={"company": "post", "town": [10, 15]}); assert r.status_code == 200, r.text
    post(x, "sent", company="post", number=SLIP); b = get(x); assert (b["until"], b["sentAt"]) == (a["until"], a["sentAt"])
