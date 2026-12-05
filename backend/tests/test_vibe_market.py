"""R167-18 VibeMarket: OFF by default and per person; lists what exists (sessions, services, items) with their own rules; nothing new is sold here."""
import pytest
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")
HOUR = 3_600_000

@pytest.fixture()
def on(client, admin, monkeypatch):
    from app.cache import cache
    from tests.test_creator_money import on as money_and_sales
    money_and_sales(client, admin)
    client.put("/admin/money/settings", json={"store": True}, headers=admin)      # the store is a money switch: set where money settings are (they write the base layer)
    monkeypatch.setitem(BASE["features"], "vibeMarket", True)
    cache.clear()

def test_off_and_own_off(client, riya, on, monkeypatch):
    u1 = login(client, "u1@demo.vibeloop.app")
    assert client.get("/market", headers=u1).status_code == 200
    assert client.put("/me/modules/vibeMarket", headers=u1, json={"on": False}).json() == {"available": True, "on": False}
    assert client.get("/market", headers=u1).status_code == 404                     # off for this person only
    assert client.get("/market", headers=riya).status_code == 200
    client.put("/me/modules/vibeMarket", headers=u1, json={"on": True})
    monkeypatch.setitem(BASE["features"], "vibeMarket", False); from app.cache import cache; cache.clear()
    assert client.get("/market", headers=u1).status_code == 404 and client.put("/me/modules/vibeMarket", headers=u1, json={"on": False}).status_code == 200

def test_lists_sessions_and_items_with_their_rules(client, riya, on):
    sid = client.post("/me/coaching/slots", json={"startAt": M.now_ms() + 48 * HOUR, "minutes": 30, "price": 50000, "title": "Song feedback"}, headers=riya).json()["id"]
    with SessionLocal() as db: db.add(M.Product(creator_id="usr_riya", title="Lyric sheet", price=0, kind="digital")); db.commit()
    u1 = login(client, "u1@demo.vibeloop.app")
    got = client.get("/market", headers=u1).json()["items"]
    assert {(x["kind"], x["title"]) for x in got} >= {("session", "Song feedback"), ("item", "Lyric sheet")} and next(x for x in got if x["id"] == sid)["price"] == 50000
    assert [x["kind"] for x in client.get("/market?kind=item", headers=u1).json()["items"]] == ["item"] * len(client.get("/market?kind=item", headers=u1).json()["items"])
    assert client.get("/market?q=lyric&maxPrice=0", headers=u1).json()["items"][0]["title"] == "Lyric sheet"
    assert not any(x["by"]["id"] == "usr_riya" for x in client.get("/market", headers=riya).json()["items"])          # never one's own
    with SessionLocal() as db: db.add(M.Edge(user_id="usr_riya", target="u1", kind="block")); db.commit()
    assert not any(x["by"]["id"] == "usr_riya" for x in client.get("/market", headers=u1).json()["items"])            # a block hides it either way
