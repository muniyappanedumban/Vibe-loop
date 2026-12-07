"""R113 lead stage (vibeloop1): new → contacted / won / lost, set by the business OWNER only, audited; other businesses and other people 404/403."""
from app.db import SessionLocal
from app import models as M
from tests.conftest import login
from tests.test_ad_creatives import setup, fake_provider  # noqa: F401
import pytest
pytestmark = pytest.mark.usefixtures("dated")


def _lead(a_id: str, cid: str) -> str:
    from app.routes_ad_creatives import AdLead
    from app.crypto_store import encrypt
    with SessionLocal() as db:
        x = AdLead(creative_id="crv_x", campaign_id=cid, advertiser_id=a_id, user_id="u5", data=encrypt('{"name": "Asha"}')); db.add(x); db.commit(); return x.id


def test_owner_moves_a_lead_and_only_the_owner(client, admin, riya):
    a, cp = setup(client, admin, riya)
    lid = _lead(a["id"], cp["id"])
    assert client.get("/business/leads", headers=riya).json()["leads"][0]["stage"] == "new"
    assert client.patch(f"/business/leads/{lid}", json={"stage": "won"}, headers=riya).json() == {"id": lid, "stage": "won"}
    assert client.get("/business/leads", headers=riya).json()["leads"][0]["stage"] == "won"
    assert client.patch(f"/business/leads/{lid}", json={"stage": "paid"}, headers=riya).status_code == 422          # fixed list only
    other = login(client, "u2@demo.vibeloop.app")
    assert client.patch(f"/business/leads/{lid}", json={"stage": "lost"}, headers=other).status_code in (403, 404)  # not their business
    assert client.patch("/business/leads/lead_nope", json={"stage": "lost"}, headers=riya).status_code == 404
    with SessionLocal() as db:
        assert any(f"{lid} new->won" in (r.detail or "") for r in db.query(M.Audit).all())
