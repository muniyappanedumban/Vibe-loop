"""EM-16-001/049/054/061: Vibe Reach overview reads Adworks + promotions + notify; revenue only from valid ad delivery."""
from app.db import SessionLocal
from app import models as M, models_ads as A
from app.promotions import Promotion, PromotionEvent
from tests.conftest import login


def seed_rows():
    now = M.now_ms()
    with SessionLocal() as db:
        owner = db.query(M.User).filter(M.User.email == "riya@vibeloop.app").first().id
        adv = A.Advertiser(owner_id=owner, business_name="Sweets Co", legal_name="", email="s@x.co", phone="", category="food", website="", address="", tax_id="", representative="")
        db.add(adv); db.flush()
        c = A.Campaign(advertiser_id=adv.id, name="Diwali", type="profile_promotion", objective="reach", creative={}, pricing="cpm", budget=100000,
                       start_at=now, end_at=now + 86_400_000, targeting={}, placements=["feed"], status="active", spent=450)
        db.add(c); db.flush()
        for i, (u, k, cost) in enumerate([("a", "impression", 150), ("b", "impression", 150), ("a", "impression", 150), ("a", "click", 0)]):
            db.add(A.AdEvent(campaign_id=c.id, user_id=u, kind=k, dedupe=f"d{i}{c.id}", cost=cost, day="2026-11-28", at=now))
        db.add(A.AdEvent(campaign_id=c.id, user_id="z", kind="impression", dedupe=f"old{c.id}", cost=999, day="2025-01-01", at=now - 400 * 86_400_000))
        p = Promotion(brand_id="brand_x", title="Hush tips", format="card", status="live", created_by="s", created_handle="@s", edited_by="s", edited_handle="@s")
        db.add(p); db.flush()
        for i, (u, t) in enumerate([("a", "serve"), ("a", "render"), ("b", "render"), ("b", "click"), ("a", "dismiss"), ("a", "w5"), ("b", "w5")]):
            db.add(PromotionEvent(event_id=f"e{i}{p.id}", promotion_id=p.id, user_id=u, type=t, day="2026-11-28", at=now))
        db.commit(); return c.id, p.id


def test_overview_merges_three_systems(client, admin):
    cid, pid = seed_rows()
    r = client.get("/admin/reach/overview?days=30", headers=admin); assert r.status_code == 200, r.text
    d = r.json()
    ad = next(x for x in d["adworks"] if x["id"] == cid)
    assert (ad["impressions"], ad["uniqueReach"], ad["clicks"], ad["revenue"]) == (3, 2, 1, 450)  # 400-day-old event excluded
    assert ad["ctr"] == round(1 / 3, 4) and ad["brand"] == "Sweets Co"
    pr = next(x for x in d["promotions"] if x["id"] == pid)
    assert (pr["impressions"], pr["uniqueReach"], pr["clicks"], pr["dismissals"], pr["revenue"]) == (2, 2, 1, 1, None)
    assert pr["watchSec"] == 10
    assert d["totals"]["adRevenue"] >= 450 and "revenue" in d["definitions"] and isinstance(d["notifications"], list)


def test_overview_needs_marketing_permission(client, riya):
    assert client.get("/admin/reach/overview", headers=riya).status_code == 403
    assert client.get("/admin/reach/overview").status_code == 401
