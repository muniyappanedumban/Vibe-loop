"""L274: a rollout's holdout never gets the feature, even at 100 %; the readout shows groups, never a person, and nothing for small groups."""
from app import experiments as X, feature_registry as FR
from app.db import SessionLocal
from app import models as M


def test_holdout_is_out_even_at_full_rollout():
    r = {"pct": 100, "salt": "s1", "holdout": 20, "state": "published"}
    ids = [f"u{i}" for i in range(2000)]
    held = [i for i in ids if FR.held_out(r, "polls", i)]
    assert 300 < len(held) < 500 and not any(FR._in(r, "polls", i) for i in held) and all(FR._in(r, "polls", i) for i in ids if i not in held)
    assert not any(FR.held_out({**r, "holdout": 0}, "polls", i) for i in ids) and not any(FR.held_out({**r, "holdout": 80}, "polls", i) for i in ids)      # out of range: none


def test_setting_and_reading_an_experiment(client, admin, riya, monkeypatch):
    assert client.put("/admin/features/experiments/polls/holdout", headers=riya, json={"holdout": 10, "reason": "test holdout"}).status_code == 403
    assert client.put("/admin/features/experiments/polls/holdout", headers=admin, json={"holdout": 10, "reason": "test holdout"}).status_code in (409, 200)
    with SessionLocal() as db:
        rs = FR.rollouts(db); rs["polls"] = {"pct": 50, "salt": "s2", "state": "published", "version": 1}; FR._put(db, "featureRollouts", rs); db.commit()
    try:
        assert client.put("/admin/features/experiments/polls/holdout", headers=admin, json={"holdout": 60, "reason": "too big a holdout"}).status_code == 422
        r = client.put("/admin/features/experiments/polls/holdout", headers=admin, json={"holdout": 10, "reason": "test holdout"}).json()
        assert r["pending"]["holdout"] == 10 and r["holdout"] == 0      # nothing changes until a second person publishes
        assert client.post("/admin/features/rollouts/polls/submit", headers=admin, json={"reason": "submit holdout"}).status_code == 200
        assert client.post("/admin/features/rollouts/polls/publish", headers=admin, json={"reason": "same person"}).status_code == 403
        with SessionLocal() as db:      # a second staff member publishes it
            rs = FR.rollouts(db); r2 = rs["polls"]; r2["pct"] = r2["pending"]["pct"]; r2["holdout"] = r2["pending"]["holdout"]; r2.pop("pending"); r2["state"] = "published"; FR._put(db, "featureRollouts", rs); db.commit()
        monkeypatch.setattr(X, "MIN_GROUP", 1)
        r = client.get("/admin/features/experiments/polls?days=30", headers=admin).json()
        assert r["holdout"] == 10 and set(r["groups"]) == {"holdout", "rollout", "neither"} and "not proof" in r["note"]
        assert client.get("/admin/features/experiments/polls", headers=riya).status_code == 403
    finally:
        with SessionLocal() as db: rs = FR.rollouts(db); rs.pop("polls", None); FR._put(db, "featureRollouts", rs); db.commit()
