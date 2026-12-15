"""Owner 15 Dec: how often one person sees an ad (once, week, lifetime, close cool-down), staff counts and seen history; OFF = no change."""
import pytest
from app.db import SessionLocal
from app import models as M, models_ads as A
from app.ad_view_rules import capped

pytestmark = pytest.mark.usefixtures("dated")

def _seen(db, cid, uid, n, kind="impression"):
    at = M.nid("s")      # every show has its own key
    from app.routes_advertisers import day
    for i in range(n): db.add(A.AdEvent(campaign_id=cid, user_id=uid, kind=kind, dedupe=f"t{kind}{cid}{uid}{at}{i}", day=day(M.now_ms())))
    db.commit()

def test_rules_off_then_on(client, admin):
    with SessionLocal() as db:
        c = A.Campaign(advertiser_id="advx", name="Rules test", status="active", budget=1000, spent=0, start_at=M.now_ms(), end_at=M.now_ms() + 86_400_000); db.add(c); db.commit()
        u = db.scalars(__import__("sqlalchemy").select(M.User).limit(1)).one(); cid, uid = c.id, u.id
        _seen(db, cid, uid, 1)
    assert client.get("/admin/ads/view-rules", headers=admin).status_code == 404           # OFF: gone
    with SessionLocal() as db: assert capped(db, db.get(A.Campaign, cid), db.get(M.User, uid), M.now_ms()) is False
    assert client.put("/admin/config/base", headers=admin, json={"features": {"adViewRules": True}}).status_code == 200
    assert client.put(f"/admin/ads/view-rules/{cid}", headers=admin, json={"mode": "once"}).status_code == 200
    with SessionLocal() as db: assert capped(db, db.get(A.Campaign, cid), db.get(M.User, uid), M.now_ms()) is True     # once = one show ever
    client.put(f"/admin/ads/view-rules/{cid}", headers=admin, json={"mode": "repeat", "perWeek": 3})
    with SessionLocal() as db:
        assert capped(db, db.get(A.Campaign, cid), db.get(M.User, uid), M.now_ms()) is False
        _seen(db, cid, uid, 2); assert capped(db, db.get(A.Campaign, cid), db.get(M.User, uid), M.now_ms()) is True
    client.put(f"/admin/ads/view-rules/{cid}", headers=admin, json={"mode": "repeat"})
    with SessionLocal() as db:
        assert capped(db, db.get(A.Campaign, cid), db.get(M.User, uid), M.now_ms()) is False
        _seen(db, cid, uid, 1, "close"); assert capped(db, db.get(A.Campaign, cid), db.get(M.User, uid), M.now_ms()) is True   # closed: away 24 h
    v = client.get(f"/admin/ads/views/{cid}?days=1", headers=admin).json()
    assert v["people"] == 1 and v["days"][0]["shows"] == 3 and v["days"][0]["repeatPeople"] == 1 and v["days"][0]["closes"] == 1
    h = client.get(f"/admin/ads/seen/{uid}", headers=admin).json()["events"]
    assert {e["kind"] for e in h if e["campaign"] == cid} == {"impression", "close"}
    assert client.put("/admin/ads/view-rules", headers=admin, json={"weekCap": -1}).status_code == 422
