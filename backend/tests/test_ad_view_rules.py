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


def test_a_limit_per_kind_of_ad_counts_every_campaign_of_that_kind(client, admin):
    from app.routes_ad_creatives import AdCreative
    client.put("/admin/config/base", headers=admin, json={"features": {"adViewRules": True}})
    with SessionLocal() as db:
        uid = db.scalars(__import__("sqlalchemy").select(M.User).limit(1)).one().id; ids = []
        for fmt in ("image", "image", "video"):
            c = A.Campaign(advertiser_id="advx", name="Kind test", status="active", budget=1000, spent=0, start_at=M.now_ms(), end_at=M.now_ms() + 86_400_000); db.add(c); db.flush()
            db.add(AdCreative(campaign_id=c.id, advertiser_id="advx", format=fmt, status="approved")); ids.append(c.id)
        db.commit(); _seen(db, ids[0], uid, 2)
    def full(i):
        with SessionLocal() as db: return capped(db, db.get(A.Campaign, ids[i]), db.get(M.User, uid), M.now_ms())
    assert [full(i) for i in range(3)] == [False] * 3      # no limit set: as before
    put = lambda v: client.put("/admin/ads/view-rules", headers=admin, json={"formatDay": v}).status_code      # noqa: E731
    assert put({"image": 2}) == 200 and [full(i) for i in range(3)] == [True, True, False]      # the second picture ad waits too, the video doesn't
    assert put({"image": 3}) == 200 and full(1) is False
    assert put({"nope": 1}) == 400 and put({"image": -1}) == 400
    assert put({"image": 0}) == 200 and client.get("/admin/ads/view-rules", headers=admin).json()["settings"]["formatDay"] == {}
