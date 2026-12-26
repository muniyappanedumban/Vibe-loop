"""Owner 21 Dec keyword/SEO ranking: keyword/originality/reliability weights (0 by default), per-surface profiles used only with rankingProfiles."""
import pytest
from types import SimpleNamespace as NS
from app import ranking as R


def test_defaults_zero_and_signals_clamped():
    assert all(R.DEFAULTS["weights"][k] == 0 for k in ("keyword", "originality", "reliability"))
    p = NS(canvas={"signals": {"keyword": 3, "originality": "x", "reliability": 0.4}})
    assert R.signals(p) == {"keyword": 1.0, "originality": 0.0}
    assert R.signals(NS(canvas=None)) == {"keyword": 0.0, "originality": 0.0}


def test_profiles_validate_and_apply_only_when_on():
    with pytest.raises(ValueError): R.validate({"profiles": {"moon": {"keyword": 1}}})
    with pytest.raises(ValueError): R.validate({"profiles": {"search": {"keyword": 9}}})
    cfg = {**R.DEFAULTS, "profiles": R.validate({"profiles": {"search": {"keyword": 2.0}}})["profiles"]}
    ctx = {"friendsDial": 0.5, "hypeDial": 0.5}; f = {"keyword": 1.0}
    assert R.score(f, cfg, {**ctx, "surface": "search"}) == 0
    assert R.score(f, cfg, R.for_surface({**ctx, "profilesOn": True}, "search")) == 2.0
    assert R.score(f, cfg, R.for_surface({**ctx, "profilesOn": True}, "feed")) == 0


def test_growth_signals_only_when_weighted(client, riya):
    from app.db import SessionLocal
    from app import models as M
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "growth test"}).json()["id"]
    db = SessionLocal()
    base = R.engagement_counts(db, [pid])[pid]
    assert not {"reliability", "organicReach", "newCreator", "followConversion"} & set(base)
    cfg = {**R.DEFAULTS, "weights": {**R.DEFAULTS["weights"], "reliability": 1, "organicReach": 1, "newCreator": 1, "followConversion": 1}}
    e = R.engagement_counts(db, [pid], cfg)[pid]
    assert e["reliability"] == 1.0 and e["organicReach"] == 0.0 and e["newCreator"] in (0.0, 1.0) and 0 <= e["followConversion"] <= 1
    db.close()


def test_quality_burst_and_comment_mood(client, riya, monkeypatch):
    from app.db import SessionLocal
    from app.config_resolver import BASE
    from app import comment_mood as CM
    ids = [client.post("/posts", headers=riya, json={"kind": "thought", "text": f"burst {i} with a long enough caption"}).json()["id"] for i in range(7)]
    db = SessionLocal(); cfg = {**R.DEFAULTS, "weights": {**R.DEFAULTS["weights"], "quality": 1, "spamBurst": 1}}
    e = R.engagement_counts(db, ids[:1], cfg)[ids[0]]; db.close()
    assert e["spamBurst"] == 1.0 and e["quality"] == 0.6      # words alone are their own kind (0.3) and there are enough of them (0.3)
    assert R.score({"spamBurst": 1.0}, cfg, {"friendsDial": 0.5, "hypeDial": 0.5}) == -1.0
    assert CM.mood("semma super ❤") == "good" and CM.mood("bakwas, waste") == "bad" and CM.mood("ok") == "neutral"
    assert client.get(f"/me/posts/{ids[0]}/comment-mood", headers=riya).status_code == 404
    monkeypatch.setitem(BASE["features"], "commentMood", True)
    client.post(f"/posts/{ids[0]}/comments", headers=riya, json={"text": "awesome!"})
    r = client.get(f"/me/posts/{ids[0]}/comment-mood", headers=riya).json()
    assert r["total"] == r["good"] + r["bad"] + r["neutral"]


def test_kind_first(client, riya, monkeypatch):
    from app.config_resolver import BASE
    h = riya; p = client.post("/posts", headers=h, json={"kind": "thought", "text": "hi"}).json()["id"]
    for t in ("bakwas waste", "ok", "semma super"): client.post(f"/posts/{p}/comments", headers=h, json={"text": t})
    monkeypatch.setitem(BASE["features"], "kindFirst", True)
    got = [c["text"] for c in client.get(f"/posts/{p}/comments", headers=h).json()["items"]]
    assert got == ["semma super", "ok", "bakwas waste"]
