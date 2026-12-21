"""leadPlus (OFF): team turns, a Hush welcome only with consent, quality, phone search, export limit + log."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.test_lead_forms import person, setup
from tests.test_trust_safety import cfg
pytestmark = pytest.mark.usefixtures("dated")


def test_lead_plus(client, admin, riya):
    f, code = setup(client, admin, riya)
    assert client.get(f"/lead-forms/{f['id']}/plus", headers=riya).status_code == 404      # leadPlus OFF
    cfg(client, admin, {"features": {"leadForms": True, "leadPlus": True}})
    assert client.put(f"/lead-forms/{f['id']}/plus", headers=riya, json={"team": ["nobody_here"]}).status_code == 400
    person("lp_t1"); person("lp_t2")
    assert client.put(f"/lead-forms/{f['id']}/plus", headers=riya, json={"team": ["lp_t1", "lp_t2"], "welcome": "Thanks, we will call you soon."}).status_code == 200
    v = {"values": {"name": "Asha", "phone": "9876543210", "guests": "40"}, "consent": True}
    client.post(f"/f/{code['web']}", json={**v, "marketingOptIn": True}, headers=person("lp_a"))
    client.post(f"/f/{code['web']}", json={**v, "values": {**v["values"], "phone": "9123456789"}}, headers=person("lp_b"))
    rows = {r["id"]: r for r in client.get(f"/lead-forms/{f['id']}/responses", headers=riya).json()}
    assert sorted(r["assignee"] for r in rows.values()) == ["lp_t1", "lp_t2"]                # in turn
    with SessionLocal() as db:
        got = {c.id for c in db.query(M.Conv).all() if set(c.members) == {"usr_riya", "lp_a"}}
        none = {c.id for c in db.query(M.Conv).all() if set(c.members) == {"usr_riya", "lp_b"}}
    assert got and not none                                                                   # only the person who consented
    q = client.get(f"/lead-forms/{f['id']}/quality", headers=riya).json()
    assert len(q["items"]) == 2 and all(0 < x["score"] <= 100 for x in q["items"])
    s = client.get(f"/lead-forms/{f['id']}/search?phone=3210", headers=riya).json()["items"]
    assert len(s) == 1
    client.put("/admin/leads/plus", headers=admin, json={"exportsPerDay": 1, "reason": "test"})
    assert client.get(f"/lead-forms/{f['id']}/export.csv", headers=riya).status_code == 200
    assert client.get(f"/lead-forms/{f['id']}/export.csv", headers=riya).status_code == 429
    assert len(client.get("/lead-forms/downloads", headers=riya).json()["items"]) == 1
    assert client.get("/admin/leads/downloads", headers=admin).json()["items"][0]["rows"] == 2
