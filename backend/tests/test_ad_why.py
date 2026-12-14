"""R170: staff see the first condition that stops one ad for one person, in the precedence order; nothing is charged or changed."""
from app import models as M, models_ads as A
from app.db import SessionLocal


def _ad(cid, status="active", category="food", end=None):
    with SessionLocal() as db:
        if not db.get(A.Advertiser, "why_a"): db.add(A.Advertiser(id="why_a", owner_id="u3", business_name="B", email="b@e.com", category="food", status="verified")); db.flush()
        db.add(A.Campaign(id=cid, advertiser_id="why_a", name=cid, placements=["feed"], targeting={"category": category}, creative={}, budget=10_000, start_at=0,
                          end_at=end if end is not None else M.now_ms() + 9_999_999, status=status)); db.commit()


def test_first_failing_step_is_named(client, admin):
    _ad("why_paused", status="paused")
    r = client.get("/admin/ads/why", params={"campaignId": "why_paused", "userId": "usr_riya"}, headers=admin).json()
    assert r["shows"] is False and r["stoppedAt"]["step"] == "campaign" and "paused" in r["stoppedAt"]["why"]
    assert [s["step"] for s in r["steps"]][:3] == ["legal", "globalStop", "campaign"]      # the R170 order
    _ad("why_over", end=1)
    assert client.get("/admin/ads/why", params={"campaignId": "why_over", "userId": "usr_riya"}, headers=admin).json()["stoppedAt"]["step"] == "schedule"
    with SessionLocal() as db:
        assert db.get(A.Campaign, "why_over").spent in (0, None)      # asked, never charged


def test_staff_only_and_unknown(client, admin, riya):
    _ad("why_x")
    assert client.get("/admin/ads/why", params={"campaignId": "why_x", "userId": "usr_riya"}, headers=riya).status_code in (401, 403)
    assert client.get("/admin/ads/why", params={"campaignId": "nope", "userId": "usr_riya"}, headers=admin).status_code == 404
