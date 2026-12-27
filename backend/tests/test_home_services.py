"""Home services: OFF by default; a wish hides nobody; the bill is worked out on the server and frozen; one time is sold once; the address only after yes; the steps in their order; the code; money is only what people say; staff say yes to new prices."""
from datetime import datetime, timedelta
import pytest
from app import home_services as H, models as M, models_shop as S, shop_base as B, shop_book as K, shop_pay as SP
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")
A, C = "sst_homea", "sst_homec"; HOURS = {d: [["08:00", "20:00"]] for d in B.DAYS}; N = iter(range(10_000)); DAY = (datetime.now(B.IST) + timedelta(days=3)).date()
ON = ("shop", H.HOME, *H.PART.values(), *H.EXTRA.values()); PLACE = {"line": "12, Gandhi Street", "pin": "636701"}
at = lambda h, d=0, m=0: int(datetime(DAY.year, DAY.month, DAY.day, h, m, tzinfo=B.IST).timestamp() * 1000) + d * B.DAY

@pytest.fixture
def home(client, riya, admin, monkeypatch):
    from app.cache import cache
    for k in (*ON, "payments", "cashHelper"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()
    with SessionLocal() as db:
        db.merge(M.KV(ns="money", key="cash", value={"helper": 10_000_000}))      # the most that may be paid in cash
        for x in (A, C): db.execute(S.ShopBooking.__table__.delete().where(S.ShopBooking.store_id == x))
        db.execute(S.ShopFeeRule.__table__.delete().where(S.ShopFeeRule.kind.like("home_%"))); db.execute(M.KV.__table__.delete().where(M.KV.ns == H.NS)); db.execute(S.ShopWalletLine.__table__.delete().where(S.ShopWalletLine.owner_id == "usr_riya"))
        db.execute(M.KV.__table__.delete().where(M.KV.ns == "shop_area")); db.merge(M.KV(ns="shop_area", key="IN", value={p: True for p in H.PART.values()}))
        for i, n, o in ((A, "Meena", "usr_riya"), (C, "Ravi", "u3")): db.merge(S.ShopStore(id=i, owner_id=o, name=n, kind="home_help", state="open", town="Dharmapuri", district="TN:dharmapuri", state_code="TN", pin="636701", lat=12.12, lng=78.15, hours=HOURS, settings={}, services=["collect"], order_ways=["loopvib"], decided_at=1))
        db.commit()
    assert page(client, riya, sex="woman", rates={"cleaning": {"hour": 20_000, "day": 90_000, "month": 800_000}}).status_code == 200; yes_prices(client, admin, A)
    h3 = login(client, "u3@demo.vibeloop.app"); assert page(client, h3, C, sex="man", rates={"cleaning": {"hour": 15_000}}).status_code == 200; yes_prices(client, admin, C)
    yield
    with SessionLocal() as db: db.execute(M.KV.__table__.delete().where(M.KV.ns.in_((H.NS, "shop_area")))); db.execute(M.KV.__table__.delete().where(M.KV.ns == "money", M.KV.key == "cash")); db.execute(S.ShopFeeRule.__table__.delete().where(S.ShopFeeRule.kind.like("home_%"))); db.commit()

def page(client, h, sid=A, **k): return client.put(f"/home/stores/{sid}", headers=h, json={"on": True, "kinds": ["cleaning"], "offers": True, "km": 20, **k})
def yes_prices(client, admin, sid): r = client.post(f"/admin/shop/desks/home-helpers/{sid}", headers=admin, json={"action": "yes", "reason": "looked at it"}); assert r.status_code == 200, r.text
def fee(kind, **r):
    with SessionLocal() as db: db.add(S.ShopFeeRule(kind=kind, rule={"on": True, "scope": {}, **r}, from_at=1, by_id="x")); db.commit()
def ask(client, h, when, sid=A, **k):
    b = {"kind": "cleaning", "by": "hour", "minutes": 120, "at": when if isinstance(when, list) else [when], **k}; need = {x: b[x] for x in ("kind", "by", "minutes", "at", "people", "shopping", "code", "offer") if x in b}
    p = client.post(f"/home/helpers/{sid}/price", headers=h, json=need); t = p.json().get("total", 0) if p.status_code == 200 else 0
    return client.post(f"/home/helpers/{sid}/book", headers=h, json={"key": f"home-{next(N):08d}", "total": t, "place": PLACE, **b})
def go(client, h, bid, step, **k): return client.post(f"/home/bookings/{bid}/{step}", headers=h, json=k)
def begin(bid, ago=1):
    with SessionLocal() as db: r = db.get(S.ShopBooking, bid); n = r.until_at - r.from_at; r.from_at = M.now_ms() - ago * B.MIN; r.until_at = r.from_at + n; db.commit()
@pytest.fixture
def me(client): return login(client, "u1@demo.vibeloop.app")


def test_off_is_off(client, me):
    for p in ("/home/start", "/home/helpers?kind=cleaning&pin=636701", f"/home/helpers/{A}"): assert client.get(p, headers=me).status_code == 404
    assert not any(BASE["features"][k] for k in ON)

def test_a_wish_hides_nobody_and_a_closed_place_does(client, me, home):
    l = lambda q="": [x["id"] for x in client.get(f"/home/helpers?kind=cleaning&pin=636701{q}", headers=me).json()["items"] if x["id"] in (A, C)]      # noqa: E731
    assert l("&wish=man") == [C, A] and l("&wish=woman") == [A, C]
    with SessionLocal() as db: db.merge(M.KV(ns="shop_area", key="TN:dharmapuri", value={"shopHomeHelp": False})); db.commit()
    assert l() == [] and client.get(f"/home/helpers/{A}", headers=me).status_code == 404

def test_the_bill_comes_from_the_server_and_an_empty_fee_is_not_charged(client, me, home):
    p = lambda **k: client.post(f"/home/helpers/{A}/price", headers=me, json={"kind": "cleaning", "minutes": 90, "at": [at(9)], **k}).json()      # noqa: E731
    assert p()["total"] == 30_000 and [x["key"] for x in p()["lines"]] == ["work"] and p(by="month", at=[at(9, i) for i in range(5)])["total"] == 800_000
    fee("home_travel", amount=5_000); fee("home_fee", amount=1_000); fee("home_night", amount=2_000); fee("home_advance", bps=2_000)
    q = p(at=[at(19), at(9, 1)], minutes=180); assert q["total"] == 2 * 60_000 + 2 * 5_000 + 1_000 + 2_000 and q["first"] + q["rest"] == q["total"] and q["first"] == 26_600      # one of the two visits reaches 21:00
    assert ask(client, me, at(9), total=1).json()["detail"]["code"] == "price_changed"

def test_one_time_is_sold_once_and_the_same_key_once(client, me, home):
    u2 = login(client, "u2@demo.vibeloop.app"); a = ask(client, me, at(9), key="same-key-99"); assert a.status_code == 200, a.text
    assert ask(client, me, at(9), key="same-key-99").json()["id"] == a.json()["id"] and ask(client, u2, at(10)).status_code == 409 and ask(client, u2, at(11)).status_code == 200
    assert client.get(f"/home/bookings/{a.json()['id']}", headers=u2).status_code == 404 and client.post(f"/shop/bookings/{a.json()['id']}/yes", headers=u2, json={}).status_code == 404

def test_the_whole_visit(client, riya, me, home):
    fee("home_share", bps=1_000); fee("home_fee", amount=1_000); b = ask(client, me, at(9), gate={"society": "Green Park", "tower": "B"}).json(); i = b["id"]; v = client.get(f"/home/bookings/{i}", headers=riya).json()
    assert v["place"] is None and v["gate"] is None and set(v["can"]) == {"yes", "no", "offer"} and b["can"] == ["change", "cancel"] and go(client, me, i, "yes").status_code == 409 and client.post(f"/shop/bookings/{i}/yes", headers=riya, json={}).status_code == 409
    v = go(client, riya, i, "yes").json(); assert v["place"]["line"] == PLACE["line"] and v["code"] is None and v["chat"]; g = client.get(f"/home/bookings/{i}/pass", headers=me).json(); assert g["code"] == client.get(f"/home/bookings/{i}/pass", headers=riya).json()["code"]
    assert go(client, riya, i, "start").status_code == 409 and go(client, riya, i, "way").json()["step"] == "way" and go(client, riya, i, "way").status_code == 200 and go(client, riya, i, "here").status_code == 200 and go(client, riya, i, "start").status_code == 409      # days too early
    begin(i); assert go(client, riya, i, "start").status_code == 200; code = client.get(f"/home/bookings/{i}", headers=me).json()["code"]; assert len(code) == 6 and client.get(f"/home/bookings/{i}", headers=riya).json()["code"] is None
    assert go(client, me, i, "more", minutes=60).status_code == 200 and go(client, me, i, "moreYes").status_code == 409; v = go(client, riya, i, "moreYes").json(); assert v["bill"]["total"] == 40_000 + 1_000 + 20_000 and go(client, riya, i, "cancel", note="no time").status_code == 409
    assert go(client, riya, i, "finish", code="000000" if code != "000000" else "111111").status_code == 400; v = go(client, riya, i, "finish", code=code).json(); assert v["state"] == "came" and v["place"] is None and "problem" in v["can"]
    with SessionLocal() as db:
        assert sorted(x.amount for x in db.query(S.ShopWalletLine).filter(S.ShopWalletLine.owner_id == "usr_riya")) == [-6_000, -1_000]
        assert client.get(f"/home/helpers/{A}", headers=me).status_code == 404; SP.put(db, "usr_riya", "store", "add", 50_000, "test-add"); db.commit()      # an empty wallet hides the helper until it is filled
    v = go(client, me, i, "paid", which="rest").json(); assert v["paid"]["rest"] and not v["got"] and go(client, riya, i, "got", which="rest").json()["got"]["rest"] and go(client, me, i, "got", which="rest").status_code == 409
    assert go(client, me, i, "tip", amount=2_000).json()["tip"] == 2_000 and go(client, me, i, "stars", stars=5, note="Very good").status_code == 200 and client.get(f"/home/helpers/{A}", headers=me).json()["stars"] == 5
    assert client.get(f"/home/bookings/{i}/receipt", headers=me).json()["total"] == 61_000 and client.get(f"/home/bookings/{i}/receipt?format=pdf", headers=riya).content[:4] == b"%PDF" and go(client, me, i, "problem", note="A cup is broken").json()["ticket"]

def test_the_price_is_talked_about(client, riya, me, home):
    i = ask(client, me, at(9), offer=30_000).json()["id"]; assert go(client, riya, i, "offer", amount=35_000).json()["can"] == ["no"] and go(client, riya, i, "yes").status_code == 409
    v = go(client, me, i, "agree").json(); assert v["state"] == "yes" and v["bill"]["total"] == 35_000 and go(client, me, i, "offer", amount=1).status_code == 409
    assert page(client, riya, offers=False, rates={"cleaning": {"hour": 20_000}}).status_code == 200 and ask(client, me, at(15), offer=30_000).status_code == 404

def test_several_days_one_called_off_and_late(client, riya, me, home):
    fee("home_cancel", amount=9_900); v = ask(client, me, [at(9), at(9, 1), at(9, 2)]).json(); assert [d["state"] for d in v["days"]] == ["asked"] * 3 and v["bill"]["total"] == 120_000
    assert {d["state"] for d in go(client, riya, v["id"], "yes").json()["days"]} == {"yes"}; two = v["days"][1]["id"]; x = go(client, me, two, "cancel").json(); assert x["owes"] == 0 and [d["state"] for d in x["days"]] == ["yes", "cancelled", "yes"]
    begin(v["days"][2]["id"], -60); assert go(client, me, v["days"][2]["id"], "cancel").json()["owes"] == 9_900
    begin(v["id"], 40); x = go(client, me, v["id"], "absent").json(); assert x["state"] == "cancelled" and x["owes"] == 0

def test_new_prices_wait_for_staff_and_one_price_for_all(client, riya, admin, me, home):
    r = page(client, riya, rates={"cleaning": {"hour": 99_000}}).json(); assert r["wait"] and r["rates"]["cleaning"]["hour"] == 20_000; yes_prices(client, admin, A); assert client.get(f"/home/helpers/{A}", headers=me).json()["prices"][0]["rates"] == {"hour": 99_000}
    k = {"name": "House cleaning", "mode": "admin", "by_hour": True, "price_hour": 25_000}; assert client.post("/admin/shop/desks/home-kinds/cleaning", headers=admin, json={"action": "change", "reason": "one price", "values": k}).status_code == 200
    assert client.get(f"/home/helpers/{A}", headers=me).json()["prices"][0]["rates"] == {"hour": 25_000} and client.get("/admin/shop/desks/home-kinds/cleaning", headers=admin).json()["table"]["rows"][-1] == ["Total", {"paise": 25_000}]

def test_desks_show_no_address_and_the_clock_ends_what_nobody_answered(client, riya, admin, me, home):
    i = ask(client, me, at(9)).json()["id"]
    for k in ("home", "home-kinds", "home-helpers", "home-visits"): r = client.get(f"/admin/shop/desks/{k}", headers=admin); assert r.status_code == 200, r.text
    assert "Gandhi" not in client.get(f"/admin/shop/desks/home-visits/{i}", headers=admin).text and client.get("/admin/shop/desks/home", headers=riya).status_code == 403
    begin(i)
    with SessionLocal() as db: K.sweep(db)
    assert client.get(f"/home/bookings/{i}", headers=me).json()["state"] == "cancelled"
    with SessionLocal() as db: assert "Gandhi" not in str(db.get(S.ShopBooking, i).data)

def test_raji_shows_and_never_books(client, me, home):
    with SessionLocal() as db: r = H.raji(db, db.get(M.User, "u1"), "i need a maid for cleaning"); assert r["rows"][0]["to"] == "HomeServices" and "yourself" in r["say"] and H.raji(db, db.get(M.User, "u1"), "buy rice") is None


# ---------------------------------------------------------------- the owner's additions (17 Dec): the number is the scenario of the written list
from app import home_more as X      # noqa: E402
def row(bid):
    with SessionLocal() as db: r = db.get(S.ShopBooking, bid); return r.store_id, r.state, H.h_of(r)
def reqs(client, h, sid=C): return client.get(f"/home/requests?storeId={sid}", headers=h).json()["items"]
def say(client, h, bid, word, sid=C): return client.post(f"/home/requests/{bid}/{word}", headers=h, json={"storeId": sid})
def rule_set(**k):
    with SessionLocal() as db: db.merge(M.KV(ns="shop", key="times", value={"IN": k})); db.commit()
@pytest.fixture
def h3(client): return login(client, "u3@demo.vibeloop.app")

def test_another_helper_at_the_same_price_and_the_first_loses_the_address(client, riya, me, h3, home):      # 51, 52, 41, 33, 81
    fee("home_fee", amount=1_000); i = ask(client, me, at(9)).json()["id"]; go(client, riya, i, "yes"); v = go(client, riya, i, "cancel", note="I am ill today", emergency=True).json()
    assert v["state"] == "cancelled" and v["place"] is None and v["can"] == [] and v["bill"] is None and go(client, riya, i, "cancel", note="I am ill today").status_code == 409
    r = reqs(client, h3); assert [x["id"] for x in r] == [i] and "Gandhi" not in str(r) and r[0]["gets"] == 40_000 and client.get(f"/home/bookings/{i}", headers=h3).status_code == 404
    m = client.get(f"/home/bookings/{i}", headers=me).json(); assert m["state"] == "search" and m["search"]["state"] == "asking" and m["can"] == ["swapStop"]
    assert say(client, h3, i, "yes").json()["waits"] and say(client, h3, i, "yes").json()["waits"]; m = client.get(f"/home/bookings/{i}", headers=me).json(); assert m["search"]["found"]["name"] == "Ravi" and m["search"]["found"]["total"] == 41_000
    assert go(client, h3, i, "swapYes").status_code == 404; m = go(client, me, i, "swapYes").json(); assert m["state"] == "yes" and m["bill"]["total"] == 41_000 and m["store"]["name"] == "Ravi" and go(client, me, i, "swapYes").status_code == 409
    assert client.get(f"/home/bookings/{i}", headers=h3).json()["place"]["line"] == PLACE["line"] and client.get(f"/home/bookings/{i}", headers=riya).status_code == 404 and client.get(f"/home/bookings/{i}/pass", headers=riya).status_code == 404
    with SessionLocal() as db: assert db.get(M.KV, (X.OFFS, "usr_riya")).value["l"][-1]["emergency"] is True and db.get(M.Conv, m["chat"]).members == ["u1", "u3"]

def test_nobody_found_then_again_then_stopped_without_a_fee(client, riya, me, h3, home):
    fee("home_cancel", amount=9_900); i = ask(client, me, at(9)).json()["id"]; go(client, riya, i, "no", note="I am away"); assert say(client, h3, i, "no").json()["ok"]
    m = client.get(f"/home/bookings/{i}", headers=me).json(); assert m["search"]["state"] == "none" and set(m["can"]) == {"swapAgain", "swapStop"}; assert go(client, me, i, "swapAgain").json()["search"]["asked"] == 1
    m = go(client, me, i, "swapStop").json(); assert m["state"] == "cancelled" and m["owes"] == 0 and say(client, h3, i, "yes").status_code == 409

def test_one_of_three_days_moves_with_its_part_of_the_price(client, riya, me, h3, home):
    fee("home_fee", amount=1_000); v = ask(client, me, [at(9), at(9, 1), at(9, 2)]).json(); go(client, riya, v["id"], "yes"); go(client, riya, v["id"], "cancel", note="Only the first day")
    a, b = client.get(f"/home/bookings/{v['id']}", headers=me).json(), client.get(f"/home/bookings/{v['days'][1]['id']}", headers=me).json()
    assert a["bill"]["total"] == 40_000 and b["bill"]["total"] == 81_000 and [d["state"] for d in b["days"]] == ["yes", "yes"] and a["state"] == "search"

def test_the_clock_asks_the_next_ones_and_ends_it(client, riya, me, h3, home):      # 43
    i = ask(client, me, at(9)).json()["id"]
    with SessionLocal() as db: db.get(S.ShopBooking, i).at = M.now_ms() - 13 * B.HOUR; db.get(S.ShopBooking, i).state_at = 1; db.commit(); X.sweep(db)
    assert row(i)[1] == "search" and [x["id"] for x in reqs(client, h3)] == [i]
    with SessionLocal() as db: r = db.get(S.ShopBooking, i); H.put(r, search={**X.search_of(r), "until": 1}); db.commit(); X.sweep(db)
    assert row(i)[2]["search"]["state"] == "none"; assert reqs(client, h3) == [] and say(client, h3, i, "yes").status_code == 409
    begin(i)
    with SessionLocal() as db: X.sweep(db)
    assert row(i)[1] == "cancelled" and "place" in row(i)[2]

def test_find_somebody_for_me_keeps_to_the_most(client, riya, me, h3, home):      # 42
    need = {"kind": "cleaning", "minutes": 120, "at": [at(9)], "pin": "636701"}; p = client.post("/home/any/price", headers=me, json=need).json(); assert (p["helpers"], p["from"], p["to"]) == (2, 30_000, 40_000)
    book = lambda most: client.post("/home/any", headers=me, json={**need, "key": f"any-{next(N):08d}", "most": most, "place": PLACE})      # noqa: E731
    assert book(10_000).status_code == 409; i = book(35_000).json()["id"]; assert reqs(client, riya, A) == [] and len(reqs(client, h3)) == 1 and say(client, riya, i, "yes", A).status_code == 409
    say(client, h3, i, "yes"); assert go(client, me, i, "swapYes").json()["bill"]["total"] == 30_000; assert book(35_000).status_code == 409

def test_a_new_time_needs_both(client, riya, me, home):      # 75, 76, 62, 63
    fee("home_night", amount=5_000)
    i = ask(client, me, at(13)).json()["id"]; go(client, riya, i, "yes"); rule_set(homeNightFrom=18 * 60)
    r = go(client, me, i, "change", at=at(17)); assert r.status_code == 409 and r.json()["detail"]["price"]["total"] == 45_000
    v = go(client, me, i, "change", at=at(17), amount=45_000).json(); assert v["at"] == at(13) and v["shift"]["at"] == at(17) and v["bill"]["total"] == 40_000 and "change" not in v["can"]
    assert go(client, riya, i, "changeNo").json()["at"] == at(13); go(client, me, i, "change", at=at(17), amount=45_000); v = go(client, riya, i, "changeYes").json(); assert v["at"] == at(17) and v["bill"]["total"] == 45_000 and go(client, riya, i, "changeYes").status_code == 409
    with SessionLocal() as db: db.execute(M.KV.__table__.delete().where(M.KV.ns == "shop", M.KV.key == "times")); db.commit()

def test_arrival_far_from_the_door_and_by_word(client, riya, me, home):      # 45, 46, 47, 48
    i = ask(client, me, at(9), lat=12.12, lng=78.16).json()["id"]; go(client, riya, i, "yes"); assert go(client, riya, i, "way", lat=12.17, lng=78.16).json()["about"] > 5
    with SessionLocal() as db: c = H.chat_id(row(i)[2]["group"]); db.merge(M.KV(ns="liveloc", key="usr_riya:t1", value={"conv": c, "from": "usr_riya", "to": ["u1"], "until": M.now_ms() + 9 ** 9, "lat": 12.1, "lng": 78.1, "at": 1})); db.commit()
    v = go(client, riya, i, "here", lat=12.17, lng=78.16).json(); assert v["arrive"]["far"] and v["arrive"]["metres"] > 5_000 and "12.17" not in str(row(i)[2]["arrive"])
    with SessionLocal() as db: assert "lat" not in db.get(M.KV, ("liveloc", "usr_riya:t1")).value
    assert go(client, me, i, "seen").json()["seen"] and go(client, me, i, "seen").status_code == 409
    j = ask(client, me, at(15)).json()["id"]; go(client, riya, j, "yes"); go(client, riya, j, "way"); assert go(client, riya, j, "here").json()["arrive"] == {"metres": None, "far": False}

def test_shopping_has_a_limit_a_receipt_and_things_nobody_buys(client, riya, me, home, monkeypatch):      # 68, 69, 70, 71, 72, 73, 60
    e = lambda *items, most=50_000: ask(client, me, at(9), errand={"items": list(items), "most": most})      # noqa: E731
    for bad in ("2 beer", "one packet cigarettes", "மது"): assert e(bad).status_code == 422, bad
    monkeypatch.setitem(BASE["features"], "shopHomePharmacy", False); monkeypatch.setattr(B, "files", lambda *a, **k: []); from app.cache import cache; cache.clear(); assert e("cough syrup").status_code == 422
    r = e("5 kg rice", "Milk"); assert r.status_code == 200, r.text; i = r.json()["id"]; go(client, riya, i, "yes"); go(client, riya, i, "way"); pic = ["https://x.test/media/r1.jpg"]
    assert go(client, riya, i, "cost", what="goods", amount=10_000).status_code == 422 and go(client, riya, i, "cost", what="goods", amount=60_000, photos=pic).status_code == 409 and go(client, riya, i, "cost", what="goods", amount=100, note="rum", photos=pic).status_code == 422
    monkeypatch.setattr(B, "private_files", lambda db, u, urls, most, ref: urls); monkeypatch.setattr(B, "shown", lambda db, u, x: x)
    v = go(client, riya, i, "cost", what="goods", amount=30_000, note="Rice and milk", photos=pic).json(); assert v["bill"]["total"] == 40_000 and go(client, riya, i, "costYes").status_code == 409
    v = go(client, me, i, "costYes", n=1).json(); assert v["bill"]["total"] == 70_000 and v["budgetLeft"] == 20_000 and v["bill"]["lines"][-1]["to"] == "store" and go(client, me, i, "costYes", n=1).status_code == 409
    assert go(client, riya, i, "cost", what="goods", amount=25_000, photos=pic).status_code == 409 and go(client, me, i, "budget", amount=60_000).json()["budgetLeft"] == 30_000 and go(client, riya, i, "cost", what="goods", amount=25_000, photos=pic).status_code == 200
    assert go(client, me, i, "costNo").json()["bill"]["total"] == 70_000; v = go(client, riya, i, "cost", what="travel", amount=2_000).json(); assert v["bill"]["total"] == 70_000

def test_money_is_what_each_of_them_says(client, riya, me, home):      # 83, 85, 34
    i = ask(client, me, at(9)).json()["id"]; v = go(client, riya, i, "yes").json(); assert v["pays"][0]["state"] == "open"
    v = go(client, riya, i, "got", which="rest", how="cash").json(); assert v["pays"] == [{"which": "rest", "amount": 40_000, "state": "helper", "how": "cash"}] and go(client, riya, i, "got", which="rest").status_code == 409
    v = go(client, me, i, "paidNo", which="rest").json(); assert v["pays"][0]["state"] == "disputed" and v["ticket"]; assert go(client, me, i, "paid", which="rest").json()["pays"][0]["state"] == "both"

def test_far_away_shows_the_way_there_and_back(client, riya, admin, me, home):      # 57, 58, 61
    fee("home_far", steps=[{"from": 0, "upTo": 30_000, "amount": 10_000}, {"from": 0, "upTo": None, "amount": 25_000}]); fee("home_back", amount=5_000)
    p = lambda lat: client.post(f"/home/helpers/{A}/price", headers=me, json={"kind": "cleaning", "minutes": 60, "at": [at(9)], "lat": lat, "lng": 78.16})      # noqa: E731
    assert p(12.35).status_code == 409 and p(12.13).json()["total"] == 20_000; assert page(client, riya, sex="woman", far=60, rates={"cleaning": {"hour": 20_000, "day": 90_000, "month": 800_000}}).status_code == 200
    assert p(12.35).json()["total"] == 35_000 and p(12.50).json()["total"] == 50_000 and p(13.2).status_code == 409 and p(12.13).json()["total"] == 20_000

def test_a_stopped_or_unchecked_helper_gets_nothing(client, riya, me, h3, home):      # 38, 39
    i = ask(client, me, at(9)).json()["id"]; go(client, riya, i, "no", note="I am away")
    with SessionLocal() as db: s = db.get(S.ShopStore, C); s.settings = {**s.settings, "paperEnded": "Police check"}; db.commit()
    assert say(client, h3, i, "yes").status_code == 404 and client.get(f"/home/helpers/{C}", headers=me).status_code == 404
    with SessionLocal() as db: s = db.get(S.ShopStore, C); s.settings = {**s.settings, "paperEnded": None}; db.commit()

def test_staff_see_the_search_and_who_calls_off(client, riya, admin, me, h3, home):      # 80
    with SessionLocal() as db: db.execute(M.KV.__table__.delete().where(M.KV.ns == X.OFFS)); db.commit()
    for k in range(3): i = ask(client, me, at(9 + 3 * k)).json()["id"]; go(client, riya, i, "yes"); assert go(client, riya, i, "cancel", note="No time").status_code == 200
    r = client.get("/admin/shop/desks/home-offs", headers=admin).json(); assert next(x for x in r["rows"] if x["id"] == A)["cells"][2:4] == [3, 0]
    t = client.get(f"/admin/shop/desks/home-swap/{i}", headers=admin); assert t.status_code == 200 and "Gandhi" not in t.text and client.get("/admin/shop/desks/home-swap", headers=me).status_code == 403
    with SessionLocal() as db:
        assert db.query(S.ShopCase).filter(S.ShopCase.about_id == A, S.ShopCase.state == "noted").count() >= 1


def wallets():
    with SessionLocal() as db: return db.query(S.ShopWalletLine).filter(S.ShopWalletLine.owner_id == "usr_riya").count()
def till(client, riya, i, step):      # yes, on the way, at the door, started
    for x in ("yes", "way", "here", "start")[:("yes", "way", "here", "start").index(step) + 1]:
        if x == "start": begin(i)
        assert (r := go(client, riya, i, x)).status_code == 200, r.text

def test_the_helper_calls_off_on_the_way_and_at_the_door_but_not_during_the_work(client, riya, me, h3, home):      # 3, 4, 5
    for k, step in enumerate(("way", "here")):
        i = ask(client, me, at(9 + 3 * k)).json()["id"]; till(client, riya, i, step); assert go(client, riya, i, "cancel").status_code == 400 and go(client, riya, i, "cancel", note="My scooter broke").status_code == 200
        m = client.get(f"/home/bookings/{i}", headers=me).json(); assert m["state"] == "search" and m["owes"] == 0 and m["step"] is None
    i = ask(client, me, at(15)).json()["id"]; till(client, riya, i, "start"); assert go(client, riya, i, "cancel", note="No more").status_code == 409 and go(client, riya, i, "problem", note="I have to stop the work").json()["ticket"]

def test_the_customer_calls_off_early_late_on_the_way_and_at_the_door(client, riya, me, home):      # 15, 16, 17, 33
    fee("home_cancel", amount=9_900); owes = []
    for k, step in enumerate((None, "yes", "way", "here")):
        i = ask(client, me, at(9, k)).json()["id"]
        if step: till(client, riya, i, step)
        r = go(client, me, i, "cancel"); assert r.status_code == 200, r.text; owes.append(r.json()["owes"]); assert r.json()["state"] == "cancelled" and go(client, me, i, "cancel").status_code == 409 and go(client, me, i, "swapAgain").status_code == 409
    assert owes == [0, 0, 9_900, 9_900] and wallets() == 0      # nothing is taken from anybody: it is only written down
    i = ask(client, me, at(9, 5)).json()["id"]; till(client, riya, i, "way"); begin(i, 5); assert go(client, me, i, "cancel").json()["owes"] == 0      # here the helper is the one who is late
    i = ask(client, me, at(15, 5)).json()["id"]; till(client, riya, i, "start"); assert go(client, me, i, "cancel").status_code == 409

def test_a_cost_is_answered_and_what_was_called_paid_is_open_again(client, riya, me, home):      # 13, 14, 60, 81
    i = ask(client, me, at(9)).json()["id"]; go(client, riya, i, "yes"); assert go(client, riya, i, "cost", what="travel", amount=3_000).status_code == 409
    go(client, riya, i, "way"); go(client, me, i, "paid", which="rest"); assert go(client, riya, i, "got", which="rest").json()["pays"][0]["state"] == "both"
    go(client, riya, i, "cost", what="travel", amount=3_000, note="Auto"); assert go(client, me, i, "costNo", n=1).json()["pays"] == [{"which": "rest", "amount": 40_000, "state": "both", "how": None}]
    go(client, riya, i, "cost", what="parking", amount=2_000); v = go(client, me, i, "costYes", n=2).json(); assert v["pays"] == [{"which": "rest", "amount": 42_000, "state": "open", "how": None}] and go(client, me, i, "costYes", n=2).status_code == 409
    assert row(i)[2]["saidBefore"][0]["amount"] == 40_000 and go(client, riya, i, "gotNo", which="rest").status_code == 409

def test_money_given_to_the_first_helper_is_shown_to_the_customer(client, riya, me, h3, home):
    i = ask(client, me, at(9)).json()["id"]; go(client, riya, i, "yes"); go(client, me, i, "paid", which="rest"); go(client, riya, i, "cancel", note="I am ill")
    m = client.get(f"/home/bookings/{i}", headers=me).json(); assert m["back"] == 40_000; say(client, h3, i, "yes"); m = go(client, me, i, "swapYes").json(); assert m["back"] == 40_000 and m["pays"][0]["state"] == "open" and client.get(f"/home/bookings/{i}", headers=h3).json()["back"] is None

def test_strangers_and_other_stores_see_and_do_nothing(client, riya, me, h3, home):      # 49, 50, 80
    i = ask(client, me, at(9)).json()["id"]; till(client, riya, i, "way"); u2 = login(client, "u2@demo.vibeloop.app")
    for h in (h3, u2):
        for p in (f"/home/bookings/{i}", f"/home/bookings/{i}/pass", f"/home/bookings/{i}/receipt"): assert client.get(p, headers=h).status_code == 404, p
        for s in ("yes", "cancel", "here", "paid", "costYes", "problem"): assert go(client, h, i, s, note="let me in").status_code == 404, s
    c = client.get(f"/home/bookings/{i}", headers=me).json()["chat"]; assert all(client.get(f"/conv/{c}/messages", headers=h).status_code in (403, 404) for h in (h3, u2))
    assert client.get("/home/requests", params={"storeId": A}, headers=h3).status_code in (403, 404) and say(client, u2, i, "yes", A).status_code in (403, 404)

def test_a_step_is_written_once_in_the_chat_and_the_list_does_not_need_a_notice(client, riya, me, home):      # 53, 54, 55, 82
    i = ask(client, me, at(9)).json()["id"]; go(client, riya, i, "yes")
    for _ in range(3): assert go(client, riya, i, "way").status_code == 200      # the phone sends it again after it was offline
    with SessionLocal() as db:
        c = H.chat_id(row(i)[2]["group"]); t = [m.text for m in db.query(M.ChatMsg).filter(M.ChatMsg.conv_id == c)]; assert len(t) == 2, t      # both said yes; on the way
        db.execute(M.Notice.__table__.delete().where(M.Notice.user_id == "u1", M.Notice.route == "HomeBooking")); db.commit()
    v = client.get(f"/home/bookings/{i}", headers=me).json(); assert v["step"] == "way" and v["times"]["way"]; assert go(client, riya, i, "start").status_code == 409 and go(client, riya, i, "here").json()["step"] == "here"

def test_medicine_needs_its_own_switch(client, me, home, monkeypatch):      # 30, 31
    e = lambda: ask(client, me, at(9), errand={"items": ["One strip of tablets from my prescription"], "most": 20_000})      # noqa: E731
    assert e().status_code == 200
    monkeypatch.setitem(BASE["features"], "shopHomePharmacy", False); from app.cache import cache; cache.clear(); assert ask(client, me, at(15), errand={"items": ["One strip of tablets"], "most": 20_000}).status_code == 422

def test_two_at_the_same_moment(client, me, home):      # 35
    from concurrent.futures import ThreadPoolExecutor
    u2 = login(client, "u2@demo.vibeloop.app")
    with ThreadPoolExecutor(2) as p: r = [x.status_code for x in p.map(lambda h: ask(client, h, at(9)), (me, u2))]
    assert sorted(r) == [200, 409]

def test_the_late_fee_once_the_steps_and_the_tax(client, admin, me, home):      # 64, 65, 66
    from app import shop_money as MO
    fee("home_night", amount=2_000); p = lambda a, m=120: client.post(f"/home/helpers/{A}/price", headers=me, json={"kind": "cleaning", "minutes": m, "at": a}).json()      # noqa: E731
    q = p([at(19)], 180); assert [x["amount"] for x in q["lines"] if x["key"] == "home_night"] == [2_000] and q["total"] == 62_000
    with pytest.raises(Exception): MO.check_steps([{"from": 0, "upTo": 5_000, "amount": 1}, {"from": 0, "upTo": 5_000, "amount": 2}])
    assert all(x["tax"] == 0 for x in q["lines"])      # no tax number, no tax


def test_no_way_to_pay_means_nothing_new_and_a_booked_visit_goes_on(client, riya, me, home, monkeypatch):      # REST_23 Z4
    from app import money_pauses as MP
    b = ask(client, me, at(9)).json()["id"]; go(client, riya, b, "yes"); off = lambda v: monkeypatch.setattr(MP, "cash", lambda db, u, what, amount=0: v and what == "helper")      # noqa: E731
    need = {"kind": "cleaning", "by": "hour", "minutes": 120, "at": [at(15)]}; body = {**need, "key": f"home-{next(N):08d}", "total": 40_000, "place": PLACE}
    off(False)
    for m, p, j in (("GET", "/home/helpers?kind=cleaning&pin=636701", None), ("GET", f"/home/helpers/{A}", None), ("POST", f"/home/helpers/{A}/price", need), ("POST", f"/home/helpers/{A}/book", body), ("POST", "/home/any/price", {**need, "pin": "636701"}), ("POST", "/home/any", {**body, "pin": "636701", "most": 90_000})): assert client.request(m, p, headers=me, json=j).status_code == 404, p      # an old app sends the same
    s = client.get("/home/start", headers=riya).json(); assert s["sides"] == [] and s["mine"]      # the helper still reaches the own page
    begin(b); go(client, riya, b, "way"); go(client, riya, b, "here"); assert go(client, riya, b, "start").status_code == 200; code = client.get(f"/home/bookings/{b}", headers=me).json()["code"]
    assert go(client, riya, b, "finish", code=code).json()["state"] == "came" and go(client, me, b, "paid", which="rest").status_code == 200 and client.get(f"/home/bookings/{b}/receipt", headers=me).json()["total"] == 40_000
    off(True); assert client.get(f"/home/helpers/{A}", headers=me).status_code == 200

def test_the_most_that_is_paid_straight_and_a_closed_wallet(client, riya, me, home, monkeypatch):
    from app import money_pauses as MP
    monkeypatch.setattr(MP, "cash", lambda db, u, what, amount=0: amount <= 50_000); assert ask(client, me, at(9)).status_code == 200 and ask(client, me, at(13), minutes=180).status_code == 409
    fee("home_fee", amount=1_000); p = lambda: client.post(f"/home/helpers/{A}/price", headers=me, json={"kind": "cleaning", "minutes": 60, "at": [at(15)]}).json()["total"]      # noqa: E731
    monkeypatch.setattr(MP, "shown", lambda db, u, kind: True); assert p() == 21_000
    monkeypatch.setattr(MP, "shown", lambda db, u, kind: kind != "shop_wallet"); assert p() == 20_000      # no top-up possible: nothing is asked of the helper
    with SessionLocal() as db: SP.put(db, "usr_riya", "store", "fee", 100, "test-owes"); db.commit()
    assert p() == 20_000

def test_the_admins_own_switches_for_cash(client, me, home, monkeypatch):      # the real ones: main, cash to the helper, highest amount
    from app.cache import cache
    url = f"/home/helpers/{A}"; ok = lambda: client.get(url, headers=me).status_code      # noqa: E731
    assert ok() == 200
    for k in ("payments", "cashHelper"): monkeypatch.setitem(BASE["features"], k, False); cache.clear(); assert ok() == 404 and client.get("/home/start", headers=me).status_code == 404; monkeypatch.setitem(BASE["features"], k, True); cache.clear()
    with SessionLocal() as db: db.merge(M.KV(ns="money", key="cash", value={"helper": 30_000})); db.commit()
    assert ask(client, me, at(9)).status_code == 409 and ask(client, me, at(9), minutes=90).status_code == 200      # 400 rupees, 300 rupees
    with SessionLocal() as db: db.merge(M.KV(ns="money", key="cash", value={"helper": 0})); db.commit()
    assert ok() == 404

def test_now_and_within_the_hour(client, riya, me, home, monkeypatch):      # 10, 11, 12
    monkeypatch.setattr(M, "now_ms", lambda: at(10)); l = client.get("/home/now?kind=cleaning&pin=636701", headers=me).json()["items"]; x = next(x for x in l if x["id"] == A)
    assert at(10) < x["at"] <= at(11); v = ask(client, me, x["at"]).json(); assert v["state"] == "asked" and v["at"] == x["at"] and go(client, riya, v["id"], "yes").json()["state"] == "yes"
    assert ask(client, me, at(9)).status_code in (409, 422) and ask(client, me, at(14, 5)).json()["at"] == at(14, 5)      # gone by; later

def test_another_helper_is_refused_and_nobody_is_booked(client, riya, me, h3, home):      # 9
    i = ask(client, me, at(9)).json()["id"]; go(client, riya, i, "yes"); go(client, riya, i, "cancel", note="I am ill"); say(client, h3, i, "yes"); m = go(client, me, i, "swapNo").json()
    assert m["state"] == "search" and not m["search"].get("found") and client.get(f"/home/bookings/{i}", headers=h3).status_code == 404 and go(client, me, i, "swapYes").status_code == 409

def test_a_customer_who_calls_off_again_and_again_is_seen_by_staff(client, riya, admin, me, home):      # 18
    ShopCase = S.ShopCase
    with SessionLocal() as db: db.execute(S.ShopBooking.__table__.delete().where(S.ShopBooking.user_id == "u1")); db.execute(ShopCase.__table__.delete().where(ShopCase.about == "buyer", ShopCase.about_id == "u1")); db.commit()
    i = ask(client, me, at(9, 6)).json()["id"]; go(client, me, i, "cancel")      # before the helper's yes: not counted
    notes = lambda: SessionLocal().query(ShopCase).filter(ShopCase.about == "buyer", ShopCase.about_id == "u1", ShopCase.state == "noted").count()      # noqa: E731
    for k in range(3):
        assert notes() == 0; i = ask(client, me, at(9 + 3 * k)).json()["id"]; go(client, riya, i, "yes"); assert go(client, me, i, "cancel", note="Guests came").status_code == 200
    assert notes() == 1; r = client.get("/admin/shop/desks/home-offs?tab=customers", headers=admin).json(); x = next(x for x in r["rows"] if x["id"] == "c:u1"); assert x["cells"][1] == 3
    t = client.get("/admin/shop/desks/home-offs/c:u1", headers=admin); assert t.status_code == 200 and len(t.json()["table"]["rows"]) == 3 and "Gandhi" not in t.text and client.get("/admin/shop/desks/home-offs/c:u1", headers=me).status_code == 403
    assert ask(client, me, at(9)).status_code == 200      # counted, not stopped

def test_paid_outside_stays_what_they_say(client, riya, me, home):      # 22, 23, 32, 67, 84
    i = ask(client, me, at(9)).json()["id"]; till(client, riya, i, "start"); code = client.get(f"/home/bookings/{i}", headers=me).json()["code"]; go(client, riya, i, "finish", code=code)
    r = client.get(f"/home/bookings/{i}/receipt", headers=me).json(); assert r["paid"] == {"customer": {}, "helper": {}} and "not a tax invoice" in r["note"]      # finished is not paid; without tax details no tax invoice is made
    v = go(client, me, i, "paid", which="rest", how="upi").json(); assert v["pays"][0]["state"] == "customer" and v["pays"][0]["how"] == "upi" and not v["got"]; assert go(client, me, i, "problem", note="They asked for money outside the app").json()["ticket"]
    with SessionLocal() as db: assert not db.query(M.Order).filter(M.Order.ref_id == i).count()      # LoopVib took nothing

def test_the_way_back_and_a_receipt_that_does_not_fit_need_a_yes(client, riya, me, home, monkeypatch):      # 27, 28, 29, 59, 74
    monkeypatch.setattr(B, "private_files", lambda db, u, urls, most, ref: urls); monkeypatch.setattr(B, "shown", lambda db, u, x: x); pic = ["https://x.test/media/r1.jpg"]
    i = ask(client, me, at(9), errand={"items": ["5 kg rice"], "most": 50_000}).json()["id"]; go(client, riya, i, "yes"); go(client, riya, i, "way"); fee("home_back", amount=9_000)
    assert client.get(f"/home/bookings/{i}", headers=me).json()["bill"]["total"] == 40_000      # a new fee never changes a booked visit
    v = go(client, riya, i, "cost", what="travel", amount=9_000, note="The way back").json(); assert v["bill"]["total"] == 40_000 and go(client, me, i, "costNo", n=1).json()["bill"]["total"] == 40_000
    go(client, riya, i, "cost", what="goods", amount=30_000, note="Rice", photos=pic); v = go(client, me, i, "costNo", n=2).json(); assert v["bill"]["total"] == 40_000 and v["budgetLeft"] == 50_000 and v["costs"][1]["photos"] == pic      # the customer sees the photo and says no: not added

def test_a_page_says_papers_were_checked_only_when_that_is_so(client, me, home, monkeypatch):
    monkeypatch.setitem(BASE["features"], "homeCard", True); from app.cache import cache; cache.clear()
    row = lambda: next(x for x in client.get("/home/helpers?kind=cleaning&pin=636701", headers=me).json()["items"] if x["id"] == A)      # noqa: E731
    card = lambda: client.get(f"/home/helpers/{A}/card", headers=me).json()      # noqa: E731
    assert row()["checked"] is False and card()["checked"] is False and "No papers were asked for" in card()["raji"]      # a helper needs no paper unless the admin says so
    with SessionLocal() as db: old = db.get(S.ShopKind, "home_help"); had = old is not None; k = old or S.ShopKind(id="home_help", name="Home helper"); was = k.needs; k.needs = [{"paper": "idcard", "how": "needed"}]; db.add(k); db.commit()
    try:
        assert row()["checked"] is True and "checked this helper's papers" in card()["raji"]
        with SessionLocal() as db: s = db.get(S.ShopStore, A); s.settings = {**(s.settings or {}), "paperEnded": True}; db.commit()
        assert client.get(f"/home/helpers/{A}/card", headers=me).json().get("checked") is not True
        with SessionLocal() as db: s = db.get(S.ShopStore, A); s.settings = {x: y for x, y in s.settings.items() if x != "paperEnded"}; s.decided_at = None; db.commit()
        assert row()["checked"] is False and "haven't looked" in card()["raji"]
    finally:
        with SessionLocal() as db:
            k = db.get(S.ShopKind, "home_help")
            if had: k.needs = was
            else: db.delete(k)
            db.commit()
