"""All my bookings (my_bookings.py, myBookings OFF): every kind of one person with the common words, never somebody else's, and each opens its own page."""
import pytest
from app import models_shop as S
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_bookings_all import desk, ok, shop      # noqa: F401

def get(x, q="", h=None, code=200): return ok(x.c.get(f"/me/bookings{q}", headers=h or x.buyer), code)

@pytest.fixture
def mine(desk, monkeypatch):      # noqa: F811
    monkeypatch.setitem(BASE["features"], "bookingDesk", False); assert BASE["features"]["myBookings"] is False; get(desk, code=404); monkeypatch.setitem(BASE["features"], "myBookings", True); return desk

def everything(x, q):
    out, after = [], 0
    while after is not None: r = get(x, f"{q}&after={after}"); out += r["items"]; after = r["next"]
    return out

def test_every_kind_opens_its_own_page(mine):
    x = mine; got = {i["id"]: i for i in everything(x, "?when=coming")}; part = next(i for i in got.values() if i["number"] == x.order["number"])
    assert part["open"] == {"route": "ShopOrder", "params": {"id": x.order["id"]}} and part["word"] == "pending" and part["store"] == "Selvi Foods" and not part["later"]
    t, r, p = got[x.table], got[x.ride], got[f"{x.bid}:pcTEST"]
    assert (t["kind"], t["word"], t["store"], t["later"], t["open"]) == ("table", "confirmed", "Ponni Mess", True, {"route": "ShopBookings", "params": {"id": x.table}})
    assert (r["kind"], r["word"], r["amount"], r["open"]["route"]) == ("ride", "assigned", 9000, "LiftOrder") and (p["word"], p["open"]) == ("transit", {"route": "ShopParcel", "params": {"id": "pcTEST"}})
    begins = [i["begins"] for i in everything(x, "?when=coming")]; assert begins == sorted(begins)

def test_nobody_elses_and_filters(mine):
    x = mine; ids = lambda q, h=None: {i["id"] for i in get(x, q, h)["items"]}      # noqa: E731
    assert not {x.table, x.ride, f"{x.bid}:pcTEST"} & (ids("", x.seller) | ids("?when=past", x.seller)) and "Ponni" not in str(get(x, "?q=ponni", x.seller)["items"])
    assert ids("?kind=table&q=ponni") == {x.table} and ids("?kind=ride&q=ponni") == set() and {"table", "ride", "post", "shop"} <= set(get(x)["kinds"]) and get(x)["coming"] >= 4
    get(x, "?kind=nothing", code=422); get(x, "?when=nothing", code=422)
    with SessionLocal() as db: db.get(S.ShopBooking, x.table).state = "came"; db.commit()
    assert x.table not in ids("?kind=table&q=ponni") and [i["word"] for i in get(x, "?when=past&q=ponni")["items"]] == ["completed"]
