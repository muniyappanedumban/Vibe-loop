"""L1452: a lead's phone and email stay masked in the inbox and exports until the form owner reveals that one lead (audited, kept, gone with the answer)."""
from app import models as M
from app.db import SessionLocal
from tests.test_lead_forms import person, setup
import pytest
pytestmark = pytest.mark.usefixtures("dated")


def _ans(client, f, riya):
    return client.get(f"/lead-forms/{f['id']}/responses", headers=riya).json()[0]


def test_masked_until_revealed(client, admin, riya):
    f, code = setup(client, admin, riya)
    client.post(f"/f/{code['web']}", json={"values": {"name": "Asha", "phone": "98765 43210", "guests": "40"}, "consent": True}, headers=person("mc1"))
    r = _ans(client, f, riya)
    assert r["answers"]["phone"] == "9876543210" and r["contactShown"]                       # switch OFF: as before
    rid = r["id"]
    assert client.post(f"/lead-forms/{f['id']}/responses/{rid}/reveal", headers=riya).status_code == 404
    assert client.put("/admin/config/base", headers=admin, json={"features": {"leadForms": True, "maskedContact": True}}).status_code == 200
    r = _ans(client, f, riya)
    assert r["answers"]["phone"] == "••••••3210" and r["answers"]["name"] == "Asha" and not r["contactShown"]
    assert "98765" not in client.get(f"/lead-forms/{f['id']}/export.csv", headers=riya).text
    assert client.post(f"/lead-forms/{f['id']}/responses/{rid}/reveal", headers=person("mc_other")).status_code in (403, 404)
    assert client.post(f"/lead-forms/{f['id']}/responses/{rid}/reveal", headers=riya).json()["contact"] == {"phone": "9876543210"}
    r = _ans(client, f, riya)
    assert r["answers"]["phone"] == "9876543210" and r["contactShown"]
    with SessionLocal() as db:
        assert db.get(M.KV, ("leadReveal", rid)).value["by"]
    assert client.delete(f"/lead-forms/{f['id']}/responses/{rid}", headers=riya).json()["deleted"]
    with SessionLocal() as db: assert db.get(M.KV, ("leadReveal", rid)) is None


def test_mask_shapes():
    from app.routes_leadforms import _mask
    assert _mask("email", "asha@mail.in") == "a•••@mail.in"
    assert _mask("phone", "12") == "••••"


def test_admin_reveal_log(client, admin, riya):
    assert client.get("/admin/leads/reveals", headers=admin).json() == {"on": False, "items": []}
    assert client.get("/admin/leads/reveals", headers=riya).status_code == 403
    f, code = setup(client, admin, riya)
    client.post(f"/f/{code['web']}", json={"values": {"name": "Asha", "phone": "98765 43210", "guests": "40"}, "consent": True}, headers=person("mc2"))
    assert client.put("/admin/config/base", headers=admin, json={"features": {"leadForms": True, "maskedContact": True}}).status_code == 200
    rid = _ans(client, f, riya)["id"]; client.post(f"/lead-forms/{f['id']}/responses/{rid}/reveal", headers=riya)
    log = client.get("/admin/leads/reveals", headers=admin).json()
    assert log["on"] is True and len(log["items"]) == 1 and log["items"][0]["response"] == rid and log["items"][0]["by"]
    assert "9876" not in __import__("re").sub(r"\b1\d{12}\b", "", str(log))      # without the times: a clock can show 9876 too. Staff never see the contact
