"""FSI-4: ranking v2 — seen posts sink, skips, searches (twice) count, cold start, discovery share, no duplicate ids, reset."""
from app.db import SessionLocal
from app import models as M, ranking as RK
from app.models_signals import PostView
from app.routes_search2 import SearchHistory

H = 3_600_000


def post(uid, text="hello", interest="Life", tags=None, age_h=1):
    db = SessionLocal(); p = M.Post(id=M.nid("p"), author_id=uid, kind="thought", text=text, interest=interest, mood="Happy", tags=tags or [], at=M.now_ms() - int(age_h * H), audience="public")
    db.add(p); db.commit(); i = p.id; db.close(); return i

def view(pid, uid="usr_riya", watch=10000, done=True, ago_h=1):
    db = SessionLocal(); t = M.now_ms() - int(ago_h * H)
    db.add(PostView(post_id=pid, viewer_id=uid, day="2026-11-27", watch_ms=watch, completed=done, first_at=t, last_at=t)); db.commit(); db.close()

def ctx(uid="usr_riya"):
    db = SessionLocal(); u = db.get(M.User, uid); c = RK.user_context(db, u); db.close(); return c

def test_seen_skips_search_signals(client):
    a = post("u4"); b = post("u5", "masala dosa recipe", "Food")
    view(a)
    c = ctx(); assert a in c["seen"]
    with SessionLocal() as db: f = RK.features(db.get(M.Post, a), c, {}, {}, M.now_ms(), RK.get_config(db))
    assert f["seen"] is True
    with SessionLocal() as db: cfg = RK.get_config(db)
    s1 = RK.score({**f, "seen": False}, cfg, c); s2 = RK.score(f, cfg, c)
    assert s2 < s1  # an already-seen post sinks
    x, y = post("u6"), post("u6"); view(x, watch=500, done=False); assert "u6" not in ctx()["skips"]  # one quick skip isn't a signal
    view(y, watch=300, done=False); assert ctx()["skips"].get("u6") == 2
    c = ctx(); z = post("u6")      # the next post of somebody you keep skipping stands lower (from 4 to 26 Dec this part of the sum stood behind a #)
    with SessionLocal() as db: fz = RK.features(db.get(M.Post, z), c, {}, {}, M.now_ms(), cfg)
    assert fz["skip"] == 0.5 and abs(RK.score({**fz, "skip": 0.0}, cfg, c) - RK.score(fz, cfg, c) - 0.5 * cfg["weights"]["skip"]) < 1e-9 and cfg["weights"]["skip"] > 0
    db = SessionLocal(); db.add(SearchHistory(user_id="usr_riya", module="glow", q="dosa", at=M.now_ms())); db.commit(); db.close()
    c = ctx(); assert "dosa" in c["searchTerms"]
    with SessionLocal() as db: fb = RK.features(db.get(M.Post, b), c, {}, {}, M.now_ms(), RK.get_config(db))
    assert fb["search"] == 1.0

def test_cold_start_and_reset(client, riya):
    assert ctx()["coldStart"] is True  # no views yet
    for i in range(21): view(post("u4", f"p{i}"))
    assert ctx()["coldStart"] is False
    r = client.delete("/me/recommendation-history", headers=riya).json(); assert r["resetAt"]
    c = ctx(); assert c["coldStart"] is True and c["seen"] == set()  # learned signals start afresh

def test_feed_has_no_duplicates_and_discovery(client, admin, riya):
    for i in range(30): post("u4" if i % 2 else "u5", f"x{i}")
    client.put("/admin/ranking/config", json={"changes": {"discoveryShare": 0.5}}, headers=admin)
    ids = [it["id"] for it in client.get("/feed/v2?mode=foryou", headers=riya).json()["items"]]
    assert len(ids) == len(set(ids))
    assert client.put("/admin/ranking/config", json={"changes": {"discoveryShare": 0.95}}, headers=admin).status_code == 400
    assert client.put("/admin/ranking/config", json={"changes": {"weights": {"search": 6}}}, headers=admin).status_code == 400


def test_a_tapped_tag_narrows_trending(client, riya):
    """Explore: /feed/v2?mode=trending&tag=food shows only posts with #food or the interest Food (before, every post came)."""
    a = post("u4", "dosa", tags=["#food"]); b = post("u5", "lamp", interest="Food"); c = post("u4", "run", interest="Sport", tags=["#run"])
    ids = {it["id"] for it in client.get("/feed/v2?mode=trending&tag=food", headers=riya).json()["items"]}
    assert a in ids and b in ids and c not in ids
    ids1 = {it["id"] for it in client.get("/feed?mode=trending&tag=%23food", headers=riya).json()["items"]}
    assert a in ids1 and b in ids1 and c not in ids1
    assert client.get("/feed/v2?mode=trending&tag=%25", headers=riya).json()["items"] == []      # % is a letter here, not a wildcard
