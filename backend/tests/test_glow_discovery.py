"""vlq #349 V2 F002 TimeBox + F015 Discovery Reset: OFF by default, finite list, admin limits, scopes."""
from app.db import SessionLocal
from app import models as M
from tests.conftest import login

def _cfg(c, admin, **feats):
    r = c.put("/admin/config/base", json={"features": feats}, headers=admin)
    assert r.status_code < 400, r.text

def test_off_by_default(client, riya):
    assert client.get("/app-config").json()["features"]["timeBox"] is False
    assert client.get("/discovery/timebox?minutes=10", headers=riya).status_code == 403
    assert client.post("/me/discovery/reset", json={"scope": "history"}, headers=riya).status_code == 403
    assert client.delete("/me/recommendation-history", headers=riya).status_code == 200   # statutory reset never depends on the switch

def test_timebox_is_finite_and_fits(client, admin, riya):
    _cfg(client, admin, timeBox=True)
    client.put("/admin/glow/discovery", json={"timebox": {"maxItems": 3, "photoSec": 10}}, headers=admin)
    r = client.get("/discovery/timebox?minutes=5", headers=riya); assert r.status_code == 200, r.text
    j = r.json(); assert j["finite"] and j["count"] <= 3 and j["seconds"] <= 300 and all(p["by"] != "me" for p in j["items"])
    assert client.get("/discovery/timebox?minutes=200", headers=riya).status_code == 400   # beyond customMaxMin 60
    assert client.put("/admin/glow/discovery", json={"timebox": {"durations": [0]}}, headers=admin).status_code == 400
    assert client.get("/admin/glow/discovery", headers=riya).status_code == 403

def test_reset_scopes(client, admin, riya):
    _cfg(client, admin, discoveryReset=True)
    client.put("/me/interests", json={"interests": ["Food", "Travel"]}, headers=riya)
    pid = client.get("/feed/v2?mode=fresh", headers=riya).json()["items"][0]["id"]
    client.post(f"/posts/{pid}/not-interested", json={"reason": "post"}, headers=riya)
    assert client.get("/me/not-interested", headers=riya).json()
    client.put("/admin/glow/discovery", json={"reset": {"scopes": ["history", "interests"]}}, headers=admin)
    assert client.post("/me/discovery/reset", json={"scope": "notInterested"}, headers=riya).status_code == 400   # admin didn't allow it
    r = client.post("/me/discovery/reset", json={"scope": "all"}, headers=riya).json(); assert r["reset"] == ["history", "interests"]
    db = SessionLocal(); u = db.get(M.User, "usr_riya"); assert (u.social or {}).get("interests") == []; db.close()
    client.put("/admin/glow/discovery", json={"reset": {"scopes": ["notInterested"]}}, headers=admin)
    assert client.post("/me/discovery/reset", json={"scope": "notInterested"}, headers=riya).status_code == 200
    assert client.get("/me/not-interested", headers=riya).json() == []

def test_mood_discovery(client, admin, riya):
    assert client.get("/discovery/moods", headers=riya).status_code == 403
    names = lambda: [m["key"] for m in client.get("/app-config").json()["moods"]]      # AD7: the moods a Drop can get, with discovery off too  # noqa: E731
    assert names() == ["Happy", "Funny", "Inspiring", "Relaxing", "Emotional"]
    _cfg(client, admin, moodDiscovery=True)
    ms = client.get("/discovery/moods", headers=riya).json(); assert ms[0]["key"] == "Happy" and len(ms) == 5
    v = login(client, "u5@demo.vibeloop.app")
    r = client.get("/discovery/mood?key=funny", headers=v).json()
    assert r["finite"] and r["mood"]["key"] == "Funny" and r["count"] == len(r["items"]) >= 1
    assert any(p["id"] == "p9" for p in r["items"])
    assert client.get("/discovery/mood?key=angry", headers=v).status_code == 404
    bad = {"mood": {"moods": [{"key": "A", "weight": 5}, {"key": "a", "weight": 1}]}}
    assert client.put("/admin/glow/discovery", json=bad, headers=admin).status_code == 400
    client.put("/admin/glow/discovery", json={"mood": {"moods": [{"key": "Chai", "emoji": "☕", "weight": 90}, {"key": "Funny", "weight": 10, "on": False}]}}, headers=admin)
    assert [m["key"] for m in client.get("/discovery/moods", headers=riya).json()] == ["Chai"] == names()
    assert client.get("/discovery/mood?key=Funny", headers=v).status_code == 404

def test_focus_viewing_panels(client, admin, riya):
    assert client.get("/discovery/options", headers=riya).json()["focus"] is None
    _cfg(client, admin, focusViewing=True)
    assert client.get("/discovery/options", headers=riya).json()["focus"] == ["counts", "sound", "products", "reactionsStrip"]
    assert client.put("/admin/glow/discovery", json={"focus": {"panels": ["comments"]}}, headers=admin).status_code == 400
    client.put("/admin/glow/discovery", json={"focus": {"panels": ["counts", "sponsored"]}}, headers=admin)
    assert client.get("/discovery/options", headers=riya).json()["focus"] == ["counts", "sponsored"]

def test_loop_pulse_counts_distinct_valid_commenters(client, admin, riya):
    from app.db import SessionLocal as SL
    assert client.get("/discovery/pulse?state=TN", headers=riya).status_code == 403
    _cfg(client, admin, loopPulse=True)
    db = SL(); me = db.get(M.User, "usr_riya"); me.state = "TN"; [setattr(x, "created_at", 0) for x in db.query(M.User).all()]; db.commit(); db.close()
    pid = client.post("/posts", json={"kind": "thought", "text": "Best filter coffee in Coimbatore?"}, headers=riya).json()["id"]
    for e in ("u4", "u5", "u6"):
        h = login(client, f"{e}@demo.vibeloop.app")
        client.post(f"/posts/{pid}/comments", json={"text": "Annapoorna!"}, headers=h); client.post(f"/posts/{pid}/comments", json={"text": "again"}, headers=h)
    client.put("/admin/glow/discovery", json={"pulse": {"minCommenters": 3}}, headers=admin)
    r = client.get("/discovery/pulse?state=tn", headers=riya).json()
    hit = [x for x in r["items"] if x["id"] == pid]; assert hit and hit[0]["pulse"]["commenters"] == 3
    client.put("/admin/glow/discovery", json={"pulse": {"minCommenters": 4}}, headers=admin)
    assert all(x["id"] != pid for x in client.get("/discovery/pulse?state=TN", headers=riya).json()["items"])
    assert client.put("/admin/glow/discovery", json={"pulse": {"windowHours": 0}}, headers=admin).status_code == 400

def test_moment_cards(client, admin, riya):
    from app.db import SessionLocal as SL
    db = SL(); mid = M.nid("v").replace("_", ""); db.add(M.MediaFile(id=mid, owner_id="usr_riya", mime="video/mp4", size=10, kind="video", duration_sec=60)); db.commit(); db.close()
    pid = client.post("/posts", json={"kind": "motion", "text": "Dosa flip", "mediaUrl": f"/media/{mid}.mp4"}, headers=riya).json()["id"]
    db = SL(); p = db.get(M.Post, pid); p.media_kind = "video"; p.media_url = f"/media/{mid}.mp4"; db.commit(); db.close()
    assert client.post(f"/posts/{pid}/moment", json={"startSec": 12}, headers=riya).status_code == 403
    _cfg(client, admin, momentCards=True)
    u5 = login(client, "u5@demo.vibeloop.app")
    r = client.post(f"/posts/{pid}/moment", json={"startSec": 12}, headers=u5).json(); assert r["kind"] == "timestamp" and r["webPath"] == f"/p/{pid}?t=12"
    assert client.post(f"/posts/{pid}/moment", json={"startSec": 12, "endSec": 20}, headers=u5).status_code == 403     # only the creator excerpts
    assert client.post(f"/posts/{pid}/moment", json={"startSec": 12, "endSec": 50}, headers=riya).status_code == 400   # > 30 s
    assert client.post(f"/posts/{pid}/moment", json={"startSec": 12, "endSec": 20}, headers=riya).json()["kind"] == "excerpt"
    assert client.post(f"/posts/{pid}/moment", json={"startSec": 90}, headers=u5).status_code == 400

def test_daily_digest(client, admin, riya, monkeypatch):
    from app import glow_discovery as GD
    assert client.get("/me/digest", headers=riya).status_code == 403
    _cfg(client, admin, dailyDigest=True)
    assert client.put("/me/digest", json={"on": True, "hour": 3}, headers=riya).status_code == 400
    assert client.put("/me/digest", json={"on": True, "hour": 8, "categories": ["Comedy"]}, headers=riya).json()["on"] is True
    monkeypatch.setattr(GD, "_ist_hour", lambda: 7)
    assert client.get("/me/digest/today", headers=riya).json()["ready"] is False
    monkeypatch.setattr(GD, "_ist_hour", lambda: 8)
    j = client.get("/me/digest/today", headers=riya).json(); assert j["ready"] and j["finite"] and len(j["items"]) <= 10
    assert client.post("/admin/glow/digest/run", headers=admin).json()["sent"] >= 1
    assert client.post("/admin/glow/digest/run", headers=admin).json()["sent"] == 0      # once a day
    _cfg(client, admin, dailyDigest=False)
    assert client.get("/me/digest/today", headers=riya).json()["ready"] is False


def test_mood_emoji_is_refused_not_cut(client, admin):
    """vibeloop3 LOW: a ZWJ emoji is kept whole; more than one emoji is refused (never silently truncated)."""
    fam = "\U0001F468‍\U0001F469‍\U0001F467‍\U0001F466"
    r = client.put("/admin/glow/discovery", json={"mood": {"moods": [{"key": "Family", "emoji": fam, "weight": 50, "on": True}]}}, headers=admin)
    assert r.status_code == 200, r.text and r.json()["mood"]["moods"][0]["emoji"] == fam
    assert r.json()["mood"]["moods"][0]["emoji"] == fam
    assert client.put("/admin/glow/discovery", json={"mood": {"moods": [{"key": "Many", "emoji": "\U0001F642" * 11, "weight": 1, "on": True}]}}, headers=admin).status_code == 400
