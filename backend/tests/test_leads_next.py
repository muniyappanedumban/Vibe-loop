"""Leads group (leads_next.py): OFF hides each part; on: call-back pick, waiting, quote, board, league, consent, festival words, cost."""
import pytest
from tests.test_lead_forms import person, setup
from tests.test_trust_safety import cfg
from app.leads_next import KEYS
pytestmark = pytest.mark.usefixtures("dated")


def test_leads_next(client, admin, riya):
    f, code = setup(client, admin, riya); fid = f["id"]
    assert client.get(f"/lead-forms/{fid}/board", headers=riya).status_code == 404
    cfg(client, admin, {"features": {"leadForms": True, **{k: True for k in KEYS}}})
    assert client.put(f"/lead-forms/{fid}/callback", headers=riya, json={"slots": ["Morning", "Evening"]}).json()["slots"] == ["Morning", "Evening"]
    h = person("ln_a")
    client.post(f"/f/{code['web']}", json={"values": {"name": "Asha", "phone": "9876543210", "guests": "40"}, "consent": True, "marketingOptIn": True}, headers=h)
    rid = client.get(f"/lead-forms/{fid}/responses", headers=riya).json()[0]["id"]
    assert client.post(f"/lead-responses/{rid}/callback", headers=h, json={"slot": "Noon"}).status_code == 400
    assert client.post(f"/lead-responses/{rid}/callback", headers=riya, json={"slot": "Morning"}).status_code == 404     # only the person who answered
    assert client.post(f"/lead-responses/{rid}/callback", headers=h, json={"slot": "Morning"}).status_code == 200
    b = client.get(f"/lead-forms/{fid}/board", headers=riya).json(); assert sum(c["count"] for c in b["columns"]) == 1
    q = client.post(f"/lead-forms/{fid}/responses/{rid}/quote", headers=riya, json={"items": [{"name": "Plate", "qty": 2, "price": 10000}], "gstPct": 5}).json()
    assert q["total"] == 21000 and "Total" in q["text"]
    c = client.get(f"/lead-forms/{fid}/responses/{rid}/consent", headers=riya).json(); assert c["canMessage"] is True and len(c["events"]) == 3
    assert client.get("/business/leads/waiting", headers=riya).json()["items"] == []
    assert client.get("/business/leads/league", headers=riya).status_code == 200
    assert len(client.get("/lead-templates/festival", headers=riya).json()["items"]) == 6
    assert client.put(f"/lead-forms/{fid}/cost-alert", headers=riya, json={"maxPaise": 500}).json()["leads"] == 1
