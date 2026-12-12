"""R185 §7: an ad is served only while every gate allows it: the ads switch, the advertiser, the campaign and the place rules.
Each gate is closed on its own with the others open, and the ad stops; reopened, it comes back."""
from app.db import SessionLocal
from tests.conftest import login
from tests.test_ad_creatives import DAY, fake_provider, go_live, setup  # noqa: F401  (fake_provider: the autouse payment stand-in)
import pytest
pytestmark = pytest.mark.usefixtures("dated")


def _ad(client, v):
    r = client.get("/ads/slot?place=feed", headers=v)
    return r.status_code, (r.json().get("ad") if r.status_code == 200 else None)


def test_every_gate_stops_the_ad(client, admin, riya):
    a, cp = setup(client, admin, riya); go_live(client, admin, riya, cp); v = login(client, "u5@demo.vibeloop.app")
    from app.routes_advertisers import A
    with SessionLocal() as db: was = db.get(A.Campaign, cp["id"]).targeting
    try:
        assert _ad(client, v)[1] is not None                                                                     # all open: it serves

        client.put("/admin/money/settings", json={"ads": False, "reason": "gate test"}, headers=admin)           # 1. the ads switch
        assert _ad(client, v) == (403, None)
        client.put("/admin/money/settings", json={"ads": True, "reason": "gate test"}, headers=admin)
        assert _ad(client, v)[1] is not None

        with SessionLocal() as db: c = db.get(A.Campaign, cp["id"]); c.targeting = {**(c.targeting or {}), "countries": ["US"]}; db.commit()
        assert _ad(client, v)[1] is None                                                                         # 2. the campaign's place rule (India viewer)
        with SessionLocal() as db: db.get(A.Campaign, cp["id"]).targeting = was; db.commit()
        assert _ad(client, v)[1] is not None

        assert client.post(f"/business/campaigns/{cp['id']}/pause", headers=riya).status_code == 200            # 3. the campaign
        assert _ad(client, v)[1] is None
        assert client.post(f"/business/campaigns/{cp['id']}/resume", headers=riya).status_code == 200
        assert _ad(client, v)[1] is not None

        assert client.post(f"/admin/advertisers/{a['id']}/verify", json={"status": "suspended", "note": "gate test"}, headers=admin).status_code == 200
        assert _ad(client, v)[1] is None                                                                         # 4. the advertiser
    finally:      # nothing this test changed stays for the next file in the same database
        client.put("/admin/money/settings", json={"ads": True, "reason": "gate test cleanup"}, headers=admin)
        with SessionLocal() as db: db.get(A.Campaign, cp["id"]).targeting = was; db.commit()
        client.post(f"/admin/advertisers/{a['id']}/verify", json={"status": "verified", "note": "gate test cleanup"}, headers=admin)
        client.post(f"/business/campaigns/{cp['id']}/resume", headers=riya)
