"""R71 learned feed weights: trained weights favour what predicts engagement, stay 0–5, never touch location; OFF = admin weights."""
import random
from app import config, ai_feed as F
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M


def _rows(n, seed):
    r = random.Random(seed); out = []
    for _ in range(n):
        f = {k: r.random() for k in F.SIG}; y = int(f["relationship"] * 2 + f["category"] - f["skip"] + r.gauss(0, 0.3) > 1.2)
        out.append({"source": "glow_feed_signals", "f": f, "y": y})
    return out


def test_learns_bounded_weights_and_beats_chance():
    blob = F.train(_rows(1500, 1)); w = F.predict(blob, {})
    assert set(w) == set(F.SIG) and all(0 <= v <= 5 for v in w.values()) and "location" not in w
    assert w["relationship"] > w["recency"] and w["skip"] > 0
    assert F.score(blob, _rows(500, 2)) > 0.75
    adm = {"recency": 1.0, "relationship": 0.8, "interaction": 0.6, "engagement": 0.7, "completion": 0.5, "category": 0.4, "search": 0.3, "skip": 0.6}
    F.BASELINE.update(adm); w = F.predict(F.train(_rows(1500, 1)), {})
    assert abs(sum(w.values()) - sum(adm.values())) < 0.5 and w["skip"] >= 0.3 and w["relationship"] >= 0.4          # same size, floors
    blob = F.train(_rows(1500, 1)); F.BASELINE.clear(); F.BASELINE.update(F.predict(blob, {}))
    assert F.score(blob, _rows(500, 2)) == 0.0                                    # not better than the admin's weights → fails the gate
    F.BASELINE.clear()


def test_weights_off_is_the_config_and_on_keeps_location(client, riya, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    cfg = {"weights": {"recency": 1.0, "relationship": 0.8, "location": 0.0, "skip": 0.6}}
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya")
        assert F.weights(db, u, cfg) is cfg
        monkeypatch.setitem(BASE["features"], "ai_feed", True); db.info.clear()
        monkeypatch.setattr(F.ai, "answer", lambda *a, **k: {"relationship": 9, "location": 4, "recency": 0.2})
        w = F.weights(db, u, cfg)["weights"]
        assert w["relationship"] == 5.0 and w["location"] == 0.0 and w["recency"] == 0.2


def test_feed_still_serves_with_logging_on(client, riya, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "ai_feed", True)
    monkeypatch.setattr(F, "SAMPLE", 1)
    r = client.get("/feed/v2?mode=foryou", headers=riya); assert r.status_code == 200, r.text
    with SessionLocal() as db:
        shown = [i["id"] for i in r.json()["items"]]
        logged = [k.key for k in db.query(M.KV).filter(M.KV.ns == F.NS)]
        assert all(k.startswith("usr_riya:") for k in logged) and (not shown or logged)
        db.query(M.KV).filter(M.KV.ns == F.NS).delete(); db.commit(); assert F.sweep(db) >= 0
