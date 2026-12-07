"""post_upgrade (deploy step after alembic): Game Rewards and adsOutcomeBilling end OFF whatever was saved; a second run changes nothing;
chats left without last_at are filled."""
from sqlalchemy import text
from app import models as M, post_upgrade as P
from app.db import SessionLocal, engine


def test_switches_are_set_off_once(client):
    with SessionLocal() as db:
        b = db.get(M.KV, ("config", "base")); v = dict(b.value or {}) if b else {}
        v["features"] = {**(v.get("features") or {}), "gameRewards": True, "adsOutcomeBilling": True}
        db.merge(M.KV(ns="config", key="base", value=v)); db.commit()
    assert set(P.keep_off(check=True)) == {"gameRewards", "adsOutcomeBilling"}      # --check changes nothing
    assert set(P.keep_off(check=False)) == {"gameRewards", "adsOutcomeBilling"}
    with SessionLocal() as db:
        f = db.get(M.KV, ("config", "base")).value["features"]; assert f["gameRewards"] is False and f["adsOutcomeBilling"] is False
    assert P.keep_off(check=False) == []                                              # idempotent


def test_last_at_left_over_is_filled(client):
    with engine.begin() as c:
        n = c.execute(text("SELECT count(*) FROM convs c WHERE EXISTS (SELECT 1 FROM chat_messages m WHERE m.conv_id = c.id)")).scalar()
        c.execute(text("UPDATE convs SET last_at = NULL"))
    assert P.backfill_last_at(check=False) == n
    assert P.backfill_last_at(check=False) == 0                                       # nothing left: a second run does nothing
