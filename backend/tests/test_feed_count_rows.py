"""Every feed request added to ONE row, so they all waited for each other."""
from app import fsi_analytics as F, models as M
from app.db import SessionLocal


def test_feed_impressions_are_spread_and_add_up(client):
    with SessionLocal() as db:
        was = F.impressions(db, "glow", M.now_ms())
        for _ in range(100): F.count_impressions(db, "glow", 3, "spread")
        db.commit()
        assert F.impressions(db, "glow", M.now_ms()) == was + 300
        assert db.query(M.KV).filter(M.KV.ns == "feedImpressions", M.KV.key.like("%:glow:spread%")).count() > 10
