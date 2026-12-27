"""Glow gaps batch 1 (glow_lists.py): Festival Flow, Foodie Streets, Most Saved / Discussed, look search. All OFF; the picked state, never a position."""
import datetime as dt
import pytest
from app import models as M, glow_lists as G
from app.db import SessionLocal
from app.models_signals import PostView

PEOPLE = [f"usr_gl{i}" for i in range(4)]

@pytest.fixture
def on(client, monkeypatch):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    for k in G.SWITCHES: monkeypatch.setitem(G.BASE["features"], k, True)
    day = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    with SessionLocal() as db:
        for i in PEOPLE:
            if not db.get(M.User, i): db.add(M.User(id=i, email=f"{i}@x.test", name=i, handle=f"@{i}", state="TN", password_hash="x"))
        db.flush()
        rows = [("p_glfood", "u4", "Food", ["dosa"], 30), ("p_glpong", "u4", "Life", ["Pongal"], 120), ("p_glplain", "u4", "Life", [], 200), ("p_glquiet", "u4", "Food", ["dosa"], 30)]
        for pid, a, interest, tags, hue in rows:
            if not db.get(M.Post, pid): db.add(M.Post(id=pid, author_id=a, kind="thought", text="vanakkam \U0001F33E" if pid == "p_glpong" else "hi", interest=interest, tags=tags, hue=hue, mood="Calm", audience="quiet" if pid == "p_glquiet" else "public"))
        db.flush()
        for pid in ("p_glfood", "p_glpong", "p_glquiet"):
            for v in PEOPLE: db.add(PostView(post_id=pid, viewer_id=v, day=day, last_at=M.now_ms()))
            for v in PEOPLE[:3]:
                if not db.get(M.Edge, (v, "save", pid)): db.add(M.Edge(user_id=v, kind="save", target=pid))
        now = M.now_ms(); db.merge(M.KV(ns="appcfg", key="themeCampaigns", value={"items": [{"key": "pongal", "name": "Pongal", "startAt": now - 1000, "endAt": now + 86_400_000, "zones": ["IN-SOUTH"], "theme": {}}]}))
        db.commit()
    yield
    with SessionLocal() as db:
        db.query(PostView).filter(PostView.viewer_id.in_(PEOPLE)).delete(); db.query(M.Edge).filter(M.Edge.user_id.in_(PEOPLE)).delete()
        db.query(M.Post).filter(M.Post.id.in_([r[0] for r in rows])).delete(); db.query(M.KV).filter(M.KV.ns == "appcfg", M.KV.key == "themeCampaigns").delete(); db.commit()

def ids(r): assert r.status_code == 200, r.text; return [p["id"] for p in r.json()["items"]]

def test_all_off_by_default(client, riya):
    assert {"desiVibes"} <= set(G.SWITCHES)
    for k in G.SWITCHES: assert G.BASE["features"][k] is False
    assert client.get("/glow/most", headers=riya).status_code == 404 and client.get("/glow/festival?state=TN", headers=riya).status_code == 404

def test_foodie_streets_only_food_of_the_picked_state(on, client, riya):
    assert ids(client.get("/glow/foodie?state=TN", headers=riya)) == ["p_glfood"]       # the quiet one is never shown
    assert ids(client.get("/glow/foodie?state=KA", headers=riya)) == []
    assert client.get("/glow/foodie?state=ZZ", headers=riya).status_code == 400

def test_festival_flow_follows_the_live_campaign_of_the_picked_state(on, client, riya):
    r = client.get("/glow/festival?state=TN", headers=riya).json()
    assert r["festival"]["tag"] == "pongal" and [p["id"] for p in r["items"]] == ["p_glpong"]
    assert client.get("/glow/festival?state=DL", headers=riya).json()["festival"] is None     # not a southern state

def test_most_saved_counts_people_and_never_shows_what_the_viewer_cannot_see(on, client, riya):
    r = client.get("/glow/most?by=saved", headers=riya).json()["items"]
    assert [p["id"] for p in r if p["id"].startswith("p_gl")] == sorted(["p_glfood", "p_glpong"]) and all(p["people"] == 3 for p in r if p["id"].startswith("p_gl"))
    assert client.get("/glow/most?by=discussed", headers=riya).status_code == 200

def test_emoji_search(on, client, riya):
    assert "p_glpong" in ids(client.get("/glow/look", params={"emoji": "\U0001F33E"}, headers=riya))
    assert client.get("/glow/look", headers=riya).status_code == 422 and client.get("/glow/look?emoji=a", headers=riya).status_code == 400

def test_desi_vibes_by_state_and_language(on, client, riya):
    with SessionLocal() as db: db.get(M.Post, "p_glfood").text = "vanakkam machan romba nalla dosa"; db.commit()
    assert ids(client.get("/glow/desi?state=TN&lang=ta", headers=riya)) == ["p_glfood"]
    assert "p_glfood" not in ids(client.get("/glow/desi?state=TN&lang=hi", headers=riya))
    assert client.get("/glow/desi?state=TN&lang=xx", headers=riya).status_code == 400

def test_no_state_means_pick_one_never_the_profile_state(on, client, riya):
    with SessionLocal() as db: db.get(M.User, "usr_riya").state = "TN"; db.commit()
    for path in ("/glow/foodie", "/glow/desi", "/glow/festival"):
        r = client.get(path, headers=riya).json(); assert r["state"] is None and r["items"] == [] and r["note"] == "Pick a state", path

def test_counted_lists_are_cached_and_viewers_still_checked(on, client, riya, monkeypatch):
    from app import regional_trends as RT
    calls = []; real = RT.compute
    monkeypatch.setattr(RT, "compute", lambda *a, **k: calls.append(1) or real(*a, **k))
    for _ in range(3): client.get("/glow/foodie?state=TN", headers=riya)
    assert len(calls) == 1
    with SessionLocal() as db: db.get(M.Post, "p_glfood").audience = "quiet"; db.commit()
    assert ids(client.get("/glow/foodie?state=TN", headers=riya)) == []          # cached ids, the viewer is still asked

def test_a_teen_gets_what_the_feed_gate_gives(on, client, riya):
    from app.routes_feed import viewable_posts
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "birthDate": "2011-01-01", "teen": True}; db.commit()
        db.get(M.Post, "p_glfood").text = "vanakkam machan romba nalla dosa"; db.commit()
        ok = viewable_posts(db, ["p_glfood", "p_glpong"], db.get(M.User, "usr_riya"))
    for path in ("/glow/foodie?state=TN", "/glow/desi?state=TN&lang=ta"):
        assert set(ids(client.get(path, headers=riya))) <= ok, path

def test_emoji_search_reads_30_days(on, client, riya):
    with SessionLocal() as db: db.get(M.Post, "p_glpong").at = M.now_ms() - 31 * 86_400_000; db.commit()
    assert "p_glpong" not in ids(client.get("/glow/look", params={"emoji": "\U0001F33E"}, headers=riya))
