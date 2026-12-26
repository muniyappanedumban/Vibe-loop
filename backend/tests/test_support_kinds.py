"""Support by kind of request (supportKinds): OFF by default, only the person's own order, visit or ride on a ticket, times in support hours, the law's limit stays, staff see the short text."""
from datetime import datetime
from zoneinfo import ZoneInfo
import pytest
from app import models as M, models_lift as L, models_shop as S, support_kinds as K
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")
T = {"module": "glow", "category": "food", "subject": "My food was cold", "details": "The food came one hour late and it was cold."}
H = {"timezone": "Asia/Kolkata", "default": {"days": ["mon", "tue", "wed", "thu", "fri"], "open": "10:00", "close": "18:00"}, "holidays": [{"date": "2026-12-29", "name": "Closed"}], "special": [], "closure": None}
at = lambda d, h, m=0: int(datetime(2026, 12, d, h, m, tzinfo=ZoneInfo("Asia/Kolkata")).timestamp() * 1000)      # noqa: E731


@pytest.fixture
def on(client, monkeypatch):
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], "supportKinds", True); cache.clear()
    with SessionLocal() as db:
        db.merge(S.ShopStore(id="sst_sk", owner_id="usr_riya", name="Annai Tiffin", state="open", town="Dharmapuri")); db.flush(); u1 = db.query(M.User).filter_by(email="u1@demo.vibeloop.app").one().id
        db.merge(S.ShopOrder(id="sor_sk", number="LV-SK1", buyer_id=u1, key="sk1")); db.flush(); db.merge(S.ShopOrderPart(id="sop_sk", order_id="sor_sk", store_id="sst_sk", seller_id="usr_riya", state="placed", service="delivery"))
        db.merge(S.ShopBooking(id="sbk_sk", store_id="sst_sk", user_id=u1, what="Table for four", from_at=M.now_ms() + 90_000_000, key="sk2")); db.commit()
    yield u1
    cache.clear()

def make(client, h, **k): return client.post("/support/tickets", headers=h, json={**T, **k})


def test_off_is_as_before(client, admin):
    u = login(client, "u1@demo.vibeloop.app"); assert BASE["features"]["supportKinds"] is False
    assert client.get("/support/kinds", headers=u).status_code == 404 and client.get("/admin/support/kinds", headers=admin).status_code == 404 and make(client, u).status_code == 422
    r = make(client, u, category="technical", about={"type": "order", "id": "sor_sk"}); assert r.status_code == 200 and "about" not in r.json() and "short" not in client.get(f"/admin/support/tickets/{r.json()['id']}/view", headers=admin).json()


def test_a_ticket_about_ones_own_things_only(client, admin, riya, on):
    u, other = login(client, "u1@demo.vibeloop.app"), login(client, "u4@demo.vibeloop.app"); r = client.get("/support/kinds", headers=u).json()
    assert len(r["items"]) == 13 and {(x["type"], x["id"]) for x in r["things"]} >= {("order", "sor_sk"), ("booking", "sbk_sk")}
    for kind, i in (("order", "sor_sk"), ("booking", "sbk_sk"), ("sale", "sop_sk")): assert make(client, other, about={"type": kind, "id": i}).status_code == 404
    assert ("sale", "sop_sk") in {(x["type"], x["id"]) for x in client.get("/support/kinds", headers=riya).json()["things"]}
    t = make(client, u, about={"type": "order", "id": "sor_sk"}).json(); assert t["about"]["title"] == "Order LV-SK1" and t["about"]["sub"] == "Annai Tiffin" and "short" not in t
    v = client.get(f"/admin/support/tickets/{t['id']}/view", headers=admin).json(); assert v["about"]["state"] == "placed" and v["short"][0] == "Food order: My food was cold" and "Nobody has answered yet" in v["short"]
    assert make(client, u, category="refund_help", subject="I want my money back").json()["priority"] == "high"
    m = make(client, u, category="refund_help", subject="Paid two times for one order").json(); assert any("a person decides" in x for x in client.get(f"/admin/support/tickets/{m['id']}/view", headers=admin).json()["short"])


def test_times_count_the_support_hours_only():
    assert K.due(H, at(28, 11), 120) == at(28, 13)                 # Monday
    assert K.due(H, at(28, 17), 120) == at(30, 11)                 # Tuesday is a holiday
    assert K.due(H, at(26, 12), 60) == at(28, 11)                  # Saturday
    assert K.due(H, at(28, 17), 120, "always") == at(28, 19)
    assert K.due({**H, "default": {**H["default"], "days": []}}, at(28, 17), 60) == at(28, 18)      # never open: the plain clock


def test_typed_times_priority_people_and_the_laws_limit(client, admin, on):
    put = lambda **k: client.put("/admin/support/kinds", headers=admin, json=k)      # noqa: E731
    u = login(client, "u1@demo.vibeloop.app"); a = client.get("/me", headers=admin).json()["handle"]; before = make(client, u, category="vendor").json()["sla"]
    assert before["ackDueAt"] - before["resolveDueAt"] == -6 * 86_400_000      # nothing typed: 24 hours and 7 days
    assert client.get("/admin/support/kinds", headers=u).status_code in (401, 403) and put(food={"reply": 5}).status_code == 422 and put(food={"solve": 20_000}).status_code == 422
    assert put(food={"reply": 60, "solve": 30}).status_code == 422 and put(food={"who": "@nobody_here"}).status_code == 422 and put(nope={}).status_code == 422 and put(food={"who": "u1"}).status_code == 422
    r = put(food={"reply": 30, "solve": 240, "clock": "always", "priority": "high", "who": a, "higher": a}); assert r.status_code == 200 and next(x for x in r.json()["items"] if x["id"] == "food")["solve"] == 240
    t = make(client, u, subject="Another cold dinner today").json(); assert t["priority"] == "high" and t["sla"]["ackDueAt"] - t["at"] == 30 * 60_000 and t["sla"]["resolveDueAt"] - t["at"] == 240 * 60_000
    assert client.get(f"/admin/support/tickets/{t['id']}/view", headers=admin).json()["assignee"] == a
    with SessionLocal() as db: x = db.get(M.Ticket, t["id"]); x.at -= 3_600_000; x.updated_at = x.at; db.commit()
    assert t["ticket"] in [x["code"] for x in client.get("/admin/speakup/queue?overdue=true", headers=admin).json()]      # late after an hour, not after a day
    assert t["ticket"] in client.get("/admin/speakup?overdue=true", headers=admin).text
    g = next(x for x in client.get("/admin/support/kinds/report", headers=admin).json()["items"] if x["id"] == "food"); assert g["replyLate"] >= 1 and g["happy"] is None


def test_staff_correct_the_kind_and_the_hint(client, admin, on):
    u = login(client, "u1@demo.vibeloop.app"); t = make(client, u, category="technical", subject="Where is my refund", details="I am still waiting for the refund of my order.").json()
    v = client.get(f"/admin/support/tickets/{t['id']}/view", headers=admin).json(); assert v["maybeKind"] == "refund_help"
    assert client.post(f"/admin/support/tickets/{t['id']}/kind", headers=u, json={"kind": "refund_help"}).status_code in (401, 403)
    v = client.post(f"/admin/support/tickets/{t['id']}/kind", headers=admin, json={"kind": "refund_help"}).json(); assert v["category"] == "refund_help" and v["maybeKind"] is None and v["status"] == "open"
    client.post(f"/admin/support/tickets/{t['id']}/reply", headers=admin, json={"text": "note for us", "internal": True}); assert "note for us" not in client.get(f"/support/tickets/{t['id']}", headers=u).text


def test_a_ticket_made_before_stays_when_the_switch_goes_off(client, admin, on, monkeypatch):
    from app.cache import cache
    u = login(client, "u1@demo.vibeloop.app"); t = make(client, u, subject="Dinner did not arrive", about={"type": "order", "id": "sor_sk"}).json()
    monkeypatch.setitem(BASE["features"], "supportKinds", False); cache.clear()
    assert client.get(f"/support/tickets/{t['id']}", headers=u).json()["about"]["id"] == "sor_sk" and client.post(f"/support/tickets/{t['id']}/reply", headers=u, json={"text": "Any news?"}).status_code == 200


def test_a_ride_for_the_person_and_its_driver(client, on):
    u, drv, other = (login(client, f"u{n}@demo.vibeloop.app") for n in (1, 2, 4))
    with SessionLocal() as db:
        d = db.query(M.User).filter_by(email="u2@demo.vibeloop.app").one().id
        db.merge(L.LiftOrder(id="lor_sk", number="LF-SK1", person_id=on, driver_id=d, key="sk", service="auto", state="done", km=4, begin_at=M.now_ms(), end_at=M.now_ms(), from_name="Bus stand", to_name="Hospital")); db.commit()
    th = {"type": "ride", "id": "lor_sk"}; assert make(client, other, category="ride", about=th).status_code == 404 and make(client, drv, category="driver", about=th).status_code == 200
    a = make(client, u, category="ride", about=th).json()["about"]; assert a["title"] == "Ride LF-SK1" and "Hospital" not in str(a)
