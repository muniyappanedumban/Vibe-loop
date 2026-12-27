"""Something of mine as a card in a chat (chatThings, OFF): only my own things, how they stand now, nothing secret, and nothing once forwarded, gone or switched off."""
import pytest
from sqlalchemy import select
from app import chat_things as X, models as M, models_shop as S
from app.db import SessionLocal
from app.models_lift import LiftOrder
from tests.test_shop_tables import ID, book, flags, shop, times, u  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")


@pytest.fixture
def two(client, riya, shop, monkeypatch):  # noqa: F811
    """[me, a friend, our chat, my booking]"""
    flags(monkeypatch, X.KEY); a, b = u(client, 1), u(client, 2)
    k = book(client, a, shop, times(client, a, shop, "&people=2")["items"][0]["at"], people=2, note="my secret note").json()
    c = client.post("/conv", headers=a, json={"members": ["u2"]}); assert c.status_code == 200, c.text
    return a, b, c.json()["id"], k["id"]

def items(client, h): r = client.get("/me/chat-things", headers=h); assert r.status_code == 200, r.text; return r.json()["items"]
def send(client, h, cid, i): return client.post("/bridge/share", headers=h, json={"convId": cid, "type": "thing", "id": i})
def ref(client, h, cid, mid): r = client.get(f"/conv/{cid}/messages", headers=h).json(); return next(m for m in (r["messages"] if isinstance(r, dict) else r) if m["id"] == mid)["ref"]


def test_off_is_off(client, two, monkeypatch):
    a, b, cid, k = two; m = send(client, a, cid, f"booking:{k}").json(); flags(monkeypatch, X.KEY, on=False)
    assert client.get("/me/chat-things", headers=a).status_code == 404 and send(client, a, cid, f"booking:{k}").status_code == 403
    r = ref(client, b, cid, m["id"]); assert r["gone"] and "store" not in r and "id" not in r


def test_a_booking_as_it_stands(client, two, monkeypatch):
    a, b, cid, k = two; mine = next(x for x in items(client, a) if x["kind"] == "booking"); assert mine["id"] == f"booking:{k}" and mine["line"] == "Hill View Hotel"
    assert not [x for x in items(client, b) if x["kind"] == "booking"] and send(client, b, cid, mine["id"]).status_code == 404      # somebody else's
    for bad in ("booking:nope", "wallet:x", "booking", "event:x"): assert send(client, a, cid, bad).status_code == 404
    m = send(client, a, cid, mine["id"]).json(); assert m["ref"]["mine"] and m["ref"]["id"] == k
    assert next(c for c in client.get("/conv", headers=b).json() if c["id"] == cid)["last"]["what"] == "thing"      # the chat list says "Shared a card", not "a post"
    r = ref(client, b, cid, m["id"]); assert (r["state"], r["people"], r["store"]) == (mine["state"], 2, ID) and not {"id", "mine", "by"} & set(r) and "secret" not in str(r) and "code" not in r and "price" not in r
    with SessionLocal() as db: x = db.get(S.ShopBooking, k); x.state = "cancelled"; db.commit(); assert "Hill" not in str(db.get(M.ChatMsg, m["id"]).ref)      # nothing of it is kept in the chat
    assert ref(client, b, cid, m["id"])["state"] == "cancelled"
    f = client.post(f"/messages/{m['id']}/forward", headers=b, json={"convId": cid}).json(); assert f["ref"]["gone"] and "title" in f["ref"] and "Hill" not in str(f["ref"])      # only its owner sends it
    flags(monkeypatch, "shopBookings", on=False); assert ref(client, b, cid, m["id"])["gone"]


def test_order_ride_ticket_and_offer(client, two, monkeypatch):
    a, b, cid, _ = two; now = M.now_ms(); monkeypatch.setattr("app.lift.on", lambda *k: True); flags(monkeypatch, "travel", "travelTrips", "travelTickets", "shopOffers")
    with SessionLocal() as db:
        db.merge(S.ShopOrder(id="sor_ct", number="LV-SECR-ET22", buyer_id="u1", key="ct", total=99900, address="sealed")); db.flush()
        db.merge(S.ShopOrderPart(id="sop_ct", order_id="sor_ct", store_id=ID, seller_id="usr_riya", state="packed", service="self", total=99900))
        db.merge(LiftOrder(id="lor_ct", number="L-SECR", person_id="u1", key="ct", service="bike", state="booked", from_name="My street", to_name="Erode", km=5, begin_at=now, end_at=now + 9, price=5000))
        db.merge(S.ShopOffer(id="sof_ct", store_id=ID, name="Pongal", text="Ten off", state="live", from_at=now - 9, code="HIDDENCT")); db.commit()
    t = client.post("/travel/tickets", headers=a, json={"mode": "train", "frm": "Salem", "to": "Chennai", "start": now + 9_000_000, "ref": "PNR 4512", "seat": "B2 11"}); assert t.status_code == 200, t.text
    got = {x["kind"]: x for x in items(client, a)}; assert {"order", "ride", "ticket"} <= set(got) and "offer" not in got
    seen = [ref(client, b, cid, send(client, a, cid, got[k]["id"]).json()["id"]) for k in ("order", "ride", "ticket")]
    assert seen[0]["parts"] == [{"store": "Hill View Hotel", "state": "packed"}] and seen[1]["title"] == "Erode" and seen[2]["title"] == "Salem → Chennai"
    assert not [w for w in ("SECR", "sealed", "999", "My street", "5000", "PNR", "B2 11") if w in str(seen)]
    from tests.conftest import login
    r = login(client, "riya@vibeloop.app"); o = next(x for x in items(client, r) if x["kind"] == "offer"); assert o["store"] == ID and "HIDDENCT" not in str(o)
    c = client.post("/conv", headers=r, json={"members": ["u2"]}).json()["id"]; m = send(client, r, c, o["id"]).json(); assert ref(client, b, c, m["id"])["text"] == "Ten off"
    with SessionLocal() as db: db.get(S.ShopOffer, "sof_ct").state = "ended"; db.commit()
    assert ref(client, b, c, m["id"])["gone"]


def test_an_event_of_a_closed_hood_stays_inside(client, two, monkeypatch):
    a, b, cid, _ = two; flags(monkeypatch, "hoodPlus")
    t = client.post("/towns", headers=a, json={"name": "Closed lab", "open": False}).json()["id"]; e = client.post(f"/towns/{t}/events", headers=a, json={"title": "Tea evening", "at": M.now_ms() + 9_000_000, "place": "Hall"}).json()
    x = next(x for x in items(client, a) if x["kind"] == "event"); assert x["id"] == f"event:{t}:{e['id']}" and x["hood"] == t
    m = send(client, a, cid, x["id"]).json(); assert m["ref"]["title"] == "Tea evening" and ref(client, b, cid, m["id"])["gone"] and "Tea" not in str(ref(client, b, cid, m["id"]))


def test_a_parcel_says_only_the_way_and_the_state(client, two, monkeypatch):
    from app import shop_parcels as P
    a, b, cid, _ = two; flags(monkeypatch, "shopParcels"); v = {"at": M.now_ms(), "way": "post", "name": "Post", "courier": True, "size": "small", "grams": 900, "fragile": False, "price": 77700, "body": "SEALEDCT", "steps": []}
    with SessionLocal() as db:
        for i, s in (("pcct1", "sent"), ("pcct2", "got")): db.merge(M.KV(ns=P.NS, key=f"u1:{i}", value={**v, "state": s}))
        db.commit()
    l = [x for x in items(client, a) if x["kind"] == "parcel"]; assert [x["id"] for x in l] == ["parcel:pcct1"] and not [x for x in items(client, b) if x["kind"] == "parcel"]      # an ended one isn't offered
    assert send(client, b, cid, "parcel:pcct1").status_code == 404      # somebody else's
    m = send(client, a, cid, "parcel:pcct1").json(); assert m["ref"]["id"] == "pcct1"
    r = ref(client, b, cid, m["id"]); assert (r["title"], r["state"]) == ("Post", "sent") and "id" not in r and not [w for w in ("SEALED", "777", "900", "small") if w in str(r)]
    with SessionLocal() as db: x = db.get(M.KV, (P.NS, "u1:pcct1")); x.value = {**x.value, "state": "got"}; db.commit()
    assert ref(client, b, cid, m["id"])["state"] == "got"      # the card follows to the end
    flags(monkeypatch, "shopParcels", on=False); assert ref(client, b, cid, m["id"])["gone"]


def test_a_visit_at_home_names_no_helper_and_a_door_only_where_one_may_go(client, two, monkeypatch):
    a, b, cid, k = two; m = send(client, a, cid, f"booking:{k}").json(); assert ref(client, b, cid, m["id"])["store"] == ID
    with SessionLocal() as db: db.get(S.ShopStore, ID).state = "closed"; db.commit()
    try: assert ref(client, b, cid, m["id"])["store"] is None      # the store closed: the card stays, its door goes
    finally:
        with SessionLocal() as db: db.get(S.ShopStore, ID).state = "open"; x = db.get(S.ShopBooking, k); x.data = {**(x.data or {}), "home": {"kind": "home_cook", "pin": "636001"}}; db.commit()
    r = ref(client, b, cid, m["id"]); assert r["store"] is None and "home" not in r and "Hill" not in str(r) and "636001" not in str(r); assert ref(client, a, cid, m["id"])["home"] is True


def test_the_notice_the_group_and_one_who_left(client, two, monkeypatch):
    a, b, cid, k = two; say = lambda: client.get("/notices", headers=b).text
    m = send(client, a, cid, f"booking:{k}").json(); t = say(); assert "Sent a card" in t and "Hill View" not in t
    g = client.post("/conv", headers=a, json={"members": ["u2", "u3"], "group": True, "title": "Three"}); assert g.status_code == 200, g.text
    g = g.json()["id"]; n = send(client, a, g, f"booking:{k}").json(); r = ref(client, u(client, 3), g, n["id"]); assert r["state"] and not {"id", "mine"} & set(r)
    with SessionLocal() as db: c = db.get(M.Conv, g); c.state = {**c.state, "_g": {**(c.state.get("_g") or {}), "sealedAt": 1}}; db.commit()
    assert send(client, a, g, f"booking:{k}").status_code == 409      # a sealed group
    with SessionLocal() as db: db.get(S.ShopBooking, k).user_id = "u3"; db.commit()
    try: assert ref(client, b, cid, m["id"])["gone"]      # it isn't the sender's any more
    finally:
        with SessionLocal() as db: db.get(S.ShopBooking, k).user_id = "u1"; db.get(M.User, "u1").suspended = True; db.commit()
    try: assert ref(client, b, cid, m["id"])["gone"]
    finally:
        with SessionLocal() as db: db.get(M.User, "u1").suspended = False; db.commit()
