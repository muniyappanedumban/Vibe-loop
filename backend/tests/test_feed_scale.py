"""Scale (vl9 13 Dec, feed_scale.py / house_ads.py): trending pages come from the 60 s cached ids; scheduled posts are published by the
worker and by a request at most once every 30 s; house-ad impressions are counted off the ads row and flushed; For You with
features.feedPrecompute pages by keyset over the pool in the same order as the SQL path (OFF: integer cursor as before)."""
from app import models as M, feed_scale as FS, house_ads as HA
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal


def _posts(n: int, author: str = "u1"):
    now = M.now_ms()
    with SessionLocal() as db:
        for i in range(n):
            db.add(M.Post(id=f"fs_{i:02d}", author_id=author, kind="thought", text=f"scale {i}", hue=1, mood="Happy", interest="art",
                          shares=i % 7, views=(i * 37) % 101, hidden=False, at=now - i * 3_600_000, seed_reactions={}, tags=[], audience="public"))
        db.commit()


def _all(client, h, mode):
    ids, cur, pages = [], "0", 0
    while cur is not None and pages < 20:
        r = client.get(f"/feed?mode={mode}&cursor={cur}", headers=h); assert r.status_code == 200, r.text
        j = r.json(); ids += [p["id"] for p in j["items"]]; cur = j["nextCursor"]; pages += 1
    return ids


def test_foryou_precompute_same_order_keyset(client, riya, monkeypatch):
    _posts(45)
    off = _all(client, riya, "foryou")
    r = client.get("/feed?mode=foryou&cursor=0", headers=riya).json(); assert isinstance(r["nextCursor"], int)       # OFF: offsets as before
    assert client.get("/feed?mode=foryou&cursor=abc", headers=riya).status_code == 422
    monkeypatch.setitem(BASE["features"], "feedPrecompute", True); cache.clear()
    first = client.get("/feed?mode=foryou&cursor=0", headers=riya).json(); assert isinstance(first["nextCursor"], str)
    on = _all(client, riya, "foryou")
    assert len(on) == len(set(on)) and on == off
    assert client.get("/feed?mode=foryou&cursor=12", headers=riya).status_code == 200                               # an old offset still works
    with SessionLocal() as db: assert FS.refresh_pool(db) >= 45


def test_trending_cached_ids_then_full_window(client, riya, monkeypatch):
    _posts(30)
    before = _all(client, riya, "trending"); assert before
    with SessionLocal() as db:
        db.add(M.Post(id="fs_hot", author_id="u1", kind="thought", text="hot", hue=1, mood="Happy", interest="art", shares=10_000, views=0, hidden=False,
                      at=M.now_ms(), seed_reactions={}, tags=[], audience="public")); db.commit()
    assert "fs_hot" not in _all(client, riya, "trending")        # which posts trend: cached 60 s (their order is read fresh)
    cache.clear(); full = _all(client, riya, "trending"); assert full[0] == "fs_hot"
    monkeypatch.setattr(FS, "TRENDING_CAP", 5); cache.clear()     # a full list: past its end the whole window is read as before
    assert _all(client, riya, "trending") == full


def test_publish_due_at_most_every_30s(client, riya, monkeypatch):
    n = []
    monkeypatch.setattr("app.routes_schedule.publish_due", lambda db: n.append(1) or 0)
    FS.reset_publish_throttle()
    client.get("/feed", headers=riya); client.get("/feed", headers=riya); client.get("/feed/v2", headers=riya)
    assert len(n) == 1
    FS.reset_publish_throttle(); client.get("/feed", headers=riya); assert len(n) == 2


def test_house_ad_counted_off_the_row(client, riya, admin):
    from tests.test_v3 import money_on
    money_on(client, admin)
    client.put("/admin/ads/slabs", json={"starter": {"enabled": True, "places": ["feed"], "frequency": 8}}, headers=admin)
    with SessionLocal() as db:
        if not db.query(M.Ad).filter(M.Ad.active == True).count(): db.add(M.Ad(id="ad_slot", title="t", url="https://x.test", sponsor="s", places=["feed"])); db.commit()  # noqa: E712
    r = client.get("/ads/slot?place=feed", headers=riya).json(); assert r.get("ad"), r
    aid = r["ad"]["id"]
    with SessionLocal() as db: before = db.get(M.Ad, aid).impressions
    client.get("/ads/slot?place=feed", headers=riya)
    with SessionLocal() as db: assert db.get(M.Ad, aid).impressions == before         # no row write per request
    shown = {a["id"]: a["impressions"] for a in client.get("/admin/ads", headers=admin).json()}
    assert shown[aid] >= before + 1                              # the admin sees pending counts too
    with SessionLocal() as db: assert HA.flush(db) >= 1
    with SessionLocal() as db: assert db.get(M.Ad, aid).impressions == shown[aid] and HA.pending(aid) == 0


def test_house_ad_flush_unit(client):
    with SessionLocal() as db: HA.flush(db)      # a count left by a test before this one is not ours
    with SessionLocal() as db: db.add(M.Ad(id="ad_scale", title="t", url="https://x.test", sponsor="s", places=["feed"])); db.commit()
    for _ in range(5): HA.count("ad_scale")
    assert HA.pending("ad_scale") == 5
    with SessionLocal() as db: assert HA.flush(db) == 5
    with SessionLocal() as db: assert db.get(M.Ad, "ad_scale").impressions == 5
    assert HA.pending("ad_scale") == 0
