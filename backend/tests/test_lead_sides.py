"""Audit F3: the lead inbox shows Hush and Glow leads apart."""
import pytest
from app.db import SessionLocal
from app.routes_leadforms import LeadPlacement
from tests.test_lead_billing import answer
from tests.test_lead_forms import setup
pytestmark = pytest.mark.usefixtures("dated")


def test_sides(client, admin, riya):
    f, code = setup(client, admin, riya)
    with SessionLocal() as db: db.query(LeadPlacement).filter_by(code=code["qr"]).one().kind = "group"; db.commit()
    for i, k in enumerate(("web", "qr", "post")): assert answer(client, code[k], i).status_code == 200
    got = lambda q="": sorted(x["source"] for x in client.get(f"/lead-forms/{f['id']}/responses{q}", headers=riya).json())
    assert got() == ["group", "post", "web"] and got("?side=hush") == ["group"] and got("?side=glow") == ["post"]
    assert client.get(f"/lead-forms/{f['id']}/responses?side=x", headers=riya).status_code == 422
