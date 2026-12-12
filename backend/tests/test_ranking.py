from app.db import SessionLocal
from app import models as M
from tests.conftest import login

H = 3_600_000


def _post(uid, text, interest="Life", age_h=1, shares=0, views=0, pid=None):
    db = SessionLocal(); p = M.Post(id=pid or M.nid("p"), author_id=uid, kind="thought", text=text, interest=interest, mood="Happy",
                                     at=M.now_ms() - int(age_h * H), shares=shares, views=views, audience="public")
    db.add(p); db.commit(); i = p.id; db.close(); return i

def _ids(r): return [p["id"] for p in r["items"]]

def _walk(c, h, mode, **q):
    seen, cur = [], None
    for _ in range(50):
        r = c.get("/feed/v2", params={"mode": mode, **({"cursor": cur} if cur else {}), **q}, headers=h).json()
        seen += _ids(r); cur = r["next"]
        if not cur: break
    return seen


def test_fresh_keyset_no_dupes_and_stable(client, riya):
    for i in range(30): _post("u2", f"fresh {i}", age_h=i * 0.1)
    first = client.get("/feed/v2?mode=fresh", headers=riya).json()
    _post("u3", "brand new", age_h=0)  # insert while scrolling must not shift the next page
    second = client.get(f"/feed/v2?mode=fresh&cursor={first['next']}", headers=riya).json()
    assert not set(_ids(first)) & set(_ids(second))
    allp = _walk(client, riya, "fresh")
    assert len(allp) == len(set(allp))


def test_foryou_relationship_diversity_and_snapshot(client, riya, admin):
    # riya follows u1,u3,u4 in seed; u5 is a stranger. Isolate relationship + recency so the order is deterministic.
    client.put("/admin/ranking/config", json={"changes": {"weights": {"interaction": 0, "engagement": 0, "category": 0, "completion": 0}, "maxSameCategoryRun": 20}}, headers=admin)
    strangers = [_post("u5", f"stranger {i}", age_h=0.5) for i in range(6)]
    friend = _post("u1", "from someone you follow", age_h=0.5)
    r = client.get("/feed/v2?mode=foryou", headers=riya).json()
    walked_all = _walk(client, riya, "foryou")
    assert all(walked_all.index(friend) < walked_all.index(s) for s in strangers if s in walked_all) and r["rankVersion"] == 2
    for i in range(25): _post(["u2", "u3", "u4", "u6"][i % 4], f"filler {i}", age_h=2 + i * 0.01)
    page1 = client.get("/feed/v2?mode=foryou", headers=riya).json()["items"]
    assert len(page1) == 20 and sum(1 for p in page1 if p["by"] == "u5") <= 2  # max 2 per author per page while others exist
    walked = _walk(client, riya, "foryou")
    assert len(walked) == len(set(walked))


def test_not_interested_and_why(client, riya):
    p1 = _post("u5", "meh", interest="Cricket")
    p2 = _post("u5", "also meh", interest="Food")
    p3 = _post("u2", "cricket again", interest="Cricket")
    assert client.post(f"/posts/{p1}/not-interested", json={"reason": "post"}, headers=riya).json()["target"] == p1
    assert p1 not in _walk(client, riya, "foryou")
    client.post(f"/posts/{p2}/not-interested", json={"reason": "author"}, headers=riya)
    client.post(f"/posts/{p3}/not-interested", json={"reason": "topic"}, headers=riya)
    walked = _walk(client, riya, "fresh")
    assert p2 not in walked and p3 not in walked
    lst = client.get("/me/not-interested", headers=riya).json()
    assert {x["reason"] for x in lst} == {"post", "author", "topic"}
    assert client.delete("/me/not-interested/topic/cricket", headers=riya).json() == {"ok": True}
    assert p3 in _walk(client, riya, "fresh")
    w = client.get(f"/posts/{p3}/why", headers=riya).json()
    assert w["reasons"] and "Not interested in this post" in w["controls"]


def test_safety_threshold_and_trending(client, riya, admin):
    bad = _post("u5", "reported", age_h=0.2, shares=50)
    hot = _post("u2", "hot", age_h=1, shares=40)
    old = _post("u2", "old but hot", age_h=100, shares=99)
    db = SessionLocal()
    for i in range(3): db.add(M.Report(reporter_id=["u1", "u2", "u3"][i], target=bad, reason="spam"))
    db.commit(); db.close()
    t = _walk(client, riya, "trending")
    assert hot in t and bad not in t and old not in t  # 48h window


def test_admin_config_versions_and_rollback(client, admin, riya):
    assert client.get("/admin/ranking/config", headers=riya).status_code == 403
    assert client.put("/admin/ranking/config", json={"changes": {"weights": {"nope": 1}}}, headers=admin).status_code == 400
    assert client.put("/admin/ranking/config", json={"changes": {"pageSize": 500}}, headers=admin).status_code == 400
    v2 = client.put("/admin/ranking/config", json={"changes": {"pageSize": 5, "weights": {"relationship": 0}}, "note": "test"}, headers=admin).json()
    assert v2["version"] == 2 and v2["pageSize"] == 5 and v2["weights"]["relationship"] == 0 and v2["weights"]["recency"] == 1.0
    for i in range(8): _post("u2", f"p{i}")
    assert len(_ids(client.get("/feed/v2?mode=fresh", headers=riya).json())) == 5
    rb = client.post("/admin/ranking/rollback/1", headers=admin).json()
    assert rb["version"] == 3 and rb["pageSize"] == 20
    hist = client.get("/admin/ranking/history", headers=admin).json()
    assert [h["version"] for h in hist] == [3, 2]
    assert client.post("/admin/ranking/rollback/99", headers=admin).status_code == 404


def test_kind_filter(client, riya):
    db = SessionLocal()
    for i in range(3): db.add(M.Post(id=f"pv{i}", author_id="u2", kind="motion", text=f"flick {i}", at=M.now_ms() - i * 1000, audience="public"))
    db.add(M.Post(id="pvid", author_id="u3", kind="photo", text="video upload", media_kind="video", at=M.now_ms(), audience="public"))
    db.commit(); db.close()
    _post("u2", "just text")
    for mode in ("fresh", "foryou"):
        items = client.get(f"/feed/v2?mode={mode}&kind=video", headers=riya).json()["items"]
        assert items and all(p["kind"] == "motion" or p["mediaKind"] == "video" for p in items)
        assert {"pv0", "pv1", "pv2", "pvid"} <= {p["id"] for p in items}
    assert all(p["kind"] == "thought" for p in client.get("/feed/v2?mode=fresh&kind=text", headers=riya).json()["items"])
    assert client.get("/feed/v2?mode=fresh&kind=gif", headers=riya).status_code == 422


def test_why_and_the_feed_with_every_switch_on(client, riya, monkeypatch):
    """The "language" weight (R71 feed languages) had a factor but no words or floor in "Why this post?": a 500 for every post. With feed languages chosen or not."""
    from app.config_resolver import BASE
    from app.cache import cache
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k, v in list(BASE["features"].items()):
        if not isinstance(v, dict): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()
    pid = _post("u1", "a plain english post about the morning walk")
    with SessionLocal() as db:   # R193 section ages are among "every switch": riya is a known adult
        x = db.get(M.User, "usr_riya"); x.profile = {**(x.profile or {}), "birthDate": "1995-01-01"}; db.commit()
    for langs in ([], ["en"]):
        with SessionLocal() as db:
            x = db.get(M.User, "usr_riya"); x.settings = {**(x.settings or {}), "discovery": {**((x.settings or {}).get("discovery") or {}), "langs": langs}}; db.commit()
        r = client.get(f"/posts/{pid}/why", headers=riya); assert r.status_code == 200, (langs, r.text)
        assert all(d["code"] in ("language", "location", "relationship", "interaction", "category", "engagement", "recency", "completion", "search") for d in r.json()["details"])
        assert client.get("/feed/v2?mode=foryou", headers=riya).status_code == 200
    cache.clear()
