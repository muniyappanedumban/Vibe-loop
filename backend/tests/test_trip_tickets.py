"""19 Dec: My tickets and the refund tracker (travelTickets, OFF): off refuses, own list only, refunds summed, leaves with the person."""
from app import main  # noqa: F401
from app import erase_extra
from app.config_resolver import BASE
from app.feature_registry import META
from app.models import now_ms
from tests.conftest import login
from tests.test_travel import on  # noqa: F401

DAY = 86_400_000


def test_registered_off():
    assert BASE["features"]["travelTickets"] is False and "travelTickets" in META
    assert "triptix" in erase_extra.BY_PERSON


def test_off_refuses(client, riya):
    assert client.get("/travel/tickets", headers=riya).status_code == 403


def test_tickets_refunds_people(client, riya, admin, on, monkeypatch):
    [monkeypatch.setitem(BASE["features"], k, True) for k in ("travelTrips", "travelTickets", "glow.travelTrips", "glow.travelTickets")]; now = now_ms()
    t = lambda **x: {"mode": "train", "frm": "Salem", "to": "Chennai", "start": now + DAY, **x}
    r = client.post("/travel/tickets", headers=riya, json=t(ref="PNR 4512")); assert r.status_code == 200, r.text; v = r.json()
    assert len(v["ahead"]) == 1 and v["refunds"] == []
    v = client.post("/travel/tickets", headers=riya, json=t(mode="bus", start=now - 3 * DAY, refund="waiting", refund_paise=45_000, refund_by=now - DAY)).json()
    assert v["refund_waiting_paise"] == 45_000 and v["late"] == [v["refunds"][0]["id"]] and len(v["past"]) == 1
    tid = v["refunds"][0]["id"]
    v = client.put(f"/travel/tickets/{tid}", headers=riya, json=t(mode="bus", start=now - 3 * DAY, refund="got", refund_paise=45_000)).json()
    assert v["refunds"] == [] and v["refund_waiting_paise"] == 0
    assert client.post("/travel/tickets", headers=riya, json=t(mode="ship")).status_code == 422
    v = client.put("/travel/tickets/people", headers=riya, json={"people": [{"name": "Amma", "age": 58, "relation": "mother"}]}).json()
    assert v["people"][0]["name"] == "Amma" and "id_number" not in v["people"][0]
    other = login(client, "u4@demo.vibeloop.app")
    assert client.get("/travel/tickets", headers=other).json()["ahead"] == []
    no = client.delete(f"/travel/tickets/{tid}", headers=other); assert no.status_code == 404
    gone = client.delete(f"/travel/tickets/{tid}", headers=riya); assert gone.status_code == 200
