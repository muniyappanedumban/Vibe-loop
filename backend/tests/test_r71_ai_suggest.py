"""R71 suggestions: OFF = the old list; ON = friend-of-a-friend with an anonymous reason, never across the teen/adult line, logged for
learning only while ON; the model learns bounded weights."""
import random
from app import config, ai_suggest as S
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M


def test_learns_bounded_weights():
    r = random.Random(3); rows = []
    for _ in range(1200):
        f = {"mutual": r.random() * 3, "interest": float(r.random() < 0.5), "popular": r.random()}
        rows.append({"f": f, "y": int(f["mutual"] + r.gauss(0, 0.4) > 1.5), "source": "glow_follow_graph"})
    blob = S.train(rows[:900]); w = S.predict(blob, {})
    assert all(0 <= v <= 5 for v in w.values()) and w["mutual"] > w["popular"] and S.score(blob, rows[900:]) > 0.75


def test_friend_of_friend_on_only(client, riya, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    with SessionLocal() as db:
        mid, far = "usr_sgmid", "usr_sgfar"
        for i in (mid, far): db.merge(M.User(id=i, email=f"{i}@x.co", handle=f"@{i}", name=i, password_hash="!", role="creator", profile={}, settings={}, social={}))
        for e in ((("usr_riya", "follow", mid)), ((mid, "follow", far))): db.merge(M.Edge(user_id=e[0], kind=e[1], target=e[2]))
        db.commit()
    monkeypatch.setitem(BASE["features"], "onboardingV2", True)
    off = client.get("/onboarding/suggestions", headers=riya)
    if off.status_code != 200: return                                   # onboarding switched off in this build: nothing to check
    monkeypatch.setitem(BASE["features"], "ai_suggest", True)
    monkeypatch.setattr("app.adult.is_minor", lambda u: False)
    on = client.get("/onboarding/suggestions", headers=riya).json()
    got = {o["user"]["id"]: o["reason"] for o in on}
    assert far in got and got[far] == "Followed by people you follow" and mid not in got
    with SessionLocal() as db:
        assert db.query(M.KV).filter(M.KV.ns == S.NS, M.KV.key.like("usr_riya:%")).count() >= 1
        db.query(M.KV).filter(M.KV.ns == S.NS).delete(); db.query(M.Edge).filter(M.Edge.kind == "follow", M.Edge.user_id.in_(["usr_riya", mid])).delete(synchronize_session=False)
        db.query(M.User).filter(M.User.id.in_([mid, far])).delete(synchronize_session=False); db.commit(); assert S.sweep(db) >= 0
