"""L1547: a follow-up date on a lead answer: set, listed, filtered when due, cleared, and gone with the answer."""
from app import models as M
from app.db import SessionLocal
from tests.test_lead_forms import person, setup
import pytest
pytestmark = pytest.mark.usefixtures("dated")


def test_follow_up_dates(client, admin, riya):
    f, code = setup(client, admin, riya)
    assert client.post(f"/f/{code['web']}", json={"values": {"name": "Asha", "phone": "98765 43210", "guests": "40"}, "consent": True}, headers=person("fu1")).json()["submitted"]
    rid = client.get(f"/lead-forms/{f['id']}/responses", headers=riya).json()[0]["id"]
    later, past = M.now_ms() + 86_400_000, M.now_ms() - 1000
    assert client.patch(f"/lead-forms/{f['id']}/responses/{rid}", json={"followUpAt": later}, headers=riya).json()["followUpAt"] == later
    rows = client.get(f"/lead-forms/{f['id']}/responses", headers=riya).json()
    assert rows[0]["followUpAt"] == later
    assert client.get(f"/lead-forms/{f['id']}/responses?due=true", headers=riya).json() == []                 # not yet due
    client.patch(f"/lead-forms/{f['id']}/responses/{rid}", json={"followUpAt": past}, headers=riya)
    assert [r["id"] for r in client.get(f"/lead-forms/{f['id']}/responses?due=true", headers=riya).json()] == [rid]
    assert client.patch(f"/lead-forms/{f['id']}/responses/{rid}", json={"status": "contacted"}, headers=riya).json()["followUpAt"] == past   # kept by other edits
    assert client.patch(f"/lead-forms/{f['id']}/responses/{rid}", json={"followUpAt": 0}, headers=riya).json()["followUpAt"] is None       # 0 clears
    client.patch(f"/lead-forms/{f['id']}/responses/{rid}", json={"followUpAt": later}, headers=riya)
    assert client.delete(f"/lead-forms/{f['id']}/responses/{rid}", headers=riya).json()["deleted"]
    with SessionLocal() as db: assert db.get(M.KV, ("leadFollow", rid)) is None                                  # gone with the answer
    assert client.patch(f"/lead-forms/{f['id']}/responses/{rid}", json={"followUpAt": later}, headers=person("fu_other")).status_code in (403, 404)
