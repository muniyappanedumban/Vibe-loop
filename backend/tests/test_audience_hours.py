"""L1055: a creator's audience active hours. OFF by default; nothing below MIN_PEOPLE people; counts by India hour, never who."""
from app import audience_hours as AH, models as M
from app.db import SessionLocal
from tests.test_v5 import set_features


def test_hours_only_with_enough_people_and_never_names(client, riya, admin, monkeypatch):
    assert client.get("/me/insights/active-hours", headers=riya).status_code == 404
    set_features(client, admin, audienceHours=True)
    try:
        assert client.get("/me/insights/active-hours", headers=riya).json()["enough"] in (False, True)
        monkeypatch.setattr(AH, "MIN_PEOPLE", 2)
        now = M.now_ms(); at9 = now - (now + AH.IST_MS) % 86_400_000 + 9 * 3_600_000 - 86_400_000      # 09:00 India time yesterday
        with SessionLocal() as db:
            db.add(M.Post(id="ah_p", author_id="usr_riya", kind="thought", text="hours", at=now - 2 * 86_400_000))
            for uid in ("u1", "u2", "u3"): db.merge(M.PostReaction(user_id=uid, post_id="ah_p", key="heart", at=at9))
            db.commit()
        r = client.get("/me/insights/active-hours", headers=riya).json()
        assert r["enough"] and r["hours"][9] == 100.0 and sum(r["hours"]) == 100.0 and "u1" not in str(r)      # one hour with 3 people, floor 2
    finally:
        set_features(client, admin, audienceHours=False)
        with SessionLocal() as db: db.query(M.PostReaction).filter_by(post_id="ah_p").delete(); db.query(M.Post).filter_by(id="ah_p").delete(); db.commit()


def test_a_blocked_persons_reaction_does_not_count(client, riya, admin, monkeypatch):
    monkeypatch.setattr(AH, "MIN_PEOPLE", 2)
    set_features(client, admin, audienceHours=True)
    now = M.now_ms()
    try:
        with SessionLocal() as db:
            db.add(M.Post(id="ah_b", author_id="usr_riya", kind="thought", text="b", at=now - 86_400_000))
            for uid in ("u1", "u2"): db.merge(M.PostReaction(user_id=uid, post_id="ah_b", key="heart", at=now - 3_600_000))
            db.add(M.Edge(user_id="usr_riya", kind="block", target="u2")); db.commit()
        assert client.get("/me/insights/active-hours", headers=riya).json()["enough"] is False      # u2 blocked: only one person left
    finally:
        set_features(client, admin, audienceHours=False)
        with SessionLocal() as db:
            db.query(M.Edge).filter_by(user_id="usr_riya", target="u2", kind="block").delete(); db.query(M.PostReaction).filter_by(post_id="ah_b").delete(); db.query(M.Post).filter_by(id="ah_b").delete(); db.commit()
