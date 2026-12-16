"""Home services: OFF by default; a wish hides nobody; the bill is worked out on the server and frozen; one time is sold once; the address only after yes; the steps in their order; the code; money is only what people say; staff say yes to new prices."""
from datetime import datetime, timedelta
import pytest
from app import home_services as H, models as M, models_shop as S, shop_base as B, shop_book as K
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
    for k in ON: monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()
    with SessionLocal() as db:
        for x in (A, C): db.execute(S.ShopBooking.__table__.delete().where(S.ShopBooking.store_id == x))
        db.execute(S.ShopFeeRule.__table__.delete().where(S.ShopFeeRule.kind.like("home_%"))); db.execute(M.KV.__table__.delete().where(M.KV.ns == H.NS)); db.execute(S.ShopWalletLine.__table__.delete().where(S.ShopWalletLine.owner_id == "usr_riya"))
        db.execute(M.KV.__table__.delete().where(M.KV.ns == "shop_area")); db.merge(M.KV(ns="shop_area", key="IN", value={p: True for p in H.PART.values()}))
        for i, n, o in ((A, "Meena", "usr_riya"), (C, "Ravi", "u3")): db.merge(S.ShopStore(id=i, owner_id=o, name=n, kind="home_help", state="open", town="Dharmapuri", district="TN:dharmapuri", state_code="TN", pin="636701", lat=12.12, lng=78.15, hours=HOURS, settings={}, services=["collect"], order_ways=["loopvib"], decided_at=1))
        db.commit()
    assert page(client, riya, sex="woman", rates={"cleaning": {"hour": 20_000, "day": 90_000, "month": 800_000}}).status_code == 200; yes_prices(client, admin, A)
    h3 = login(client, "u3@demo.vibeloop.app"); assert page(client, h3, C, sex="man", rates={"cleaning": {"hour": 15_000}}).status_code == 200; yes_prices(client, admin, C)
    yield
    with SessionLocal() as db: db.execute(M.KV.__table__.delete().where(M.KV.ns.in_((H.NS, "shop_area")))); db.execute(S.ShopFeeRule.__table__.delete().where(S.ShopFeeRule.kind.like("home_%"))); db.commit()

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
    with SessionLocal() as db: assert sorted(x.amount for x in db.query(S.ShopWalletLine).filter(S.ShopWalletLine.owner_id == "usr_riya")) == [-6_000, -1_000]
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
