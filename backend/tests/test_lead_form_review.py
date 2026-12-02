"""R114 (vibeloop1/vibeloop3): with features.leadFormReview on, a new or edited lead form is held — not shown, not answerable —
until staff approve it; a refusal carries a reason to the owner (no staff name); everything audited. OFF by default."""
from tests.test_lead_forms import FORM, setup, person
import pytest
pytestmark = pytest.mark.usefixtures("dated")

def review_on(c, admin): assert c.put("/admin/config/base", headers=admin, json={"features": {"leadForms": True, "leadFormReview": True}}).status_code == 200

def test_off_by_default_forms_go_live(client, admin, riya):
    f, codes = setup(client, admin, riya)
    assert f["status"] == "active" and f["refused"] is None and client.get(f"/f/{codes['web']}").status_code == 200

def test_held_until_approved_refuse_with_reason_and_edit_rereviews(client, admin, riya):
    review_on(client, admin)
    f = client.post("/lead-forms", json=FORM, headers=riya).json()
    pl = client.post(f"/lead-forms/{f['id']}/placements", json=[{"kind": "web"}], headers=riya).json(); codes = {"web": pl[0]["code"]}
    assert f["status"] == "held"
    assert client.get(f"/f/{codes['web']}").status_code == 410                                   # not shown
    assert client.post(f"/f/{codes['web']}", json={"values": {"name": "A", "phone": "9876543210", "guests": "5"}, "consent": True}, headers=person("lfr_v")).status_code == 410
    assert client.get("/admin/lead-forms/review", headers=riya).status_code == 403              # staff only
    assert client.post(f"/admin/lead-forms/{f['id']}/review", headers=riya, json={"action": "approve", "seen": 1}).status_code == 403
    q = client.get("/admin/lead-forms/review", headers=admin).json()
    seen = next(x["seen"] for x in q["items"] if x["id"] == f["id"])
    assert client.post(f"/admin/lead-forms/{f['id']}/review", headers=admin, json={"action": "refuse", "seen": seen}).status_code == 400   # a reason is required
    r = client.post(f"/admin/lead-forms/{f['id']}/review", headers=admin, json={"action": "refuse", "reason": "Asks for more than it needs", "seen": seen}).json()
    assert r["status"] == "refused" and r["refused"] == "Asks for more than it needs"
    mine = next(x for x in client.get("/lead-forms", headers=riya).json() if x["id"] == f["id"])
    assert mine["refused"] == "Asks for more than it needs" and "admin" not in str(mine).lower()
    assert client.post(f"/admin/lead-forms/{f['id']}/review", headers=admin, json={"action": "approve", "seen": seen}).status_code == 409   # only held forms
    e = client.put(f"/lead-forms/{f['id']}", headers=riya, json={**FORM, "name": "Chai catering"}).json()
    assert e["status"] == "held" and e["refused"] is None                                         # fixed → back in the queue
    seen = next(x["seen"] for x in client.get("/admin/lead-forms/review", headers=admin).json()["items"] if x["id"] == f["id"])
    client.put(f"/lead-forms/{f['id']}", headers=riya, json={**FORM, "name": "Changed while staff read it"})
    assert client.post(f"/admin/lead-forms/{f['id']}/review", headers=admin, json={"action": "approve", "seen": seen}).status_code == 409   # TOCTOU
    assert client.post(f"/admin/lead-forms/{f['id']}/review", headers=admin, json={"action": "approve", "seen": seen + 1}).json()["status"] == "active"
    assert client.get(f"/f/{codes['web']}").status_code == 200
    assert client.put(f"/lead-forms/{f['id']}", headers=riya, json={**FORM, "name": "Swapped after approval"}).json()["status"] == "held"   # no bait-and-switch
    from app.db import SessionLocal
    from app import models as M
    from sqlalchemy import select
    with SessionLocal() as db:
        acts = set(db.scalars(select(M.Audit.action).where(M.Audit.detail.like(f"{f['id']}%"))).all())
    assert {"leadform.refuse", "leadform.approve"} <= acts
