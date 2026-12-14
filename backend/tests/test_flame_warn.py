"""L1567: one evening push when a Chat Flame ends tonight (features.flameExpiryPush, OFF; Chat Flame must be on too)."""
from datetime import datetime, timezone, timedelta
import pytest
from app import models as M
from app.db import SessionLocal


@pytest.fixture
def on(monkeypatch):
    from app import config
    from app.cache import cache
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    def set_(k, v=True): monkeypatch.setitem(BASE["features"], k, v); cache.clear()
    return set_


def _at_ist(hour):
    d = datetime.now(timezone.utc) + timedelta(minutes=330)
    return int((datetime(d.year, d.month, d.day, hour, tzinfo=timezone.utc) - timedelta(minutes=330)).timestamp() * 1000)


def test_told_once_in_the_evening_only_who_has_not_sent(client, riya, on, monkeypatch):
    from app.addons import routes_addons_b14 as B
    from app import push as P
    told = []; monkeypatch.setattr(P, "queue", lambda uid, kind, title, body, data=None, force=False: told.append((uid, title)))
    now = _at_ist(21)
    with SessionLocal() as db:
        db.add(M.Conv(id="cv_flame", members=["usr_riya", "u2"], created_by="u2", at=now - 9 * 86_400_000)); db.flush()
        db.merge(B.B14StreakBest(conv_id="cv_flame", best=5, current=5, at=now)); db.commit()
        db.add(M.ChatMsg(id="cm_flame1", conv_id="cv_flame", sender="u2", kind="text", text="hi", at=now - 60_000)); db.commit()
        assert B.flame_warn(db, now) == 0                       # OFF
    on("flameExpiryPush"); on("addons.hush.chatStreak")
    with SessionLocal() as db:
        assert B.flame_warn(db, _at_ist(12)) == 0               # not in the evening
        assert B.flame_warn(db, now) == 1 and told[-1][0] == "usr_riya" and "5-day Flame" in told[-1][1]   # only who hasn't sent today
        assert B.flame_warn(db, now + 60_000) == 0              # once a day


def test_a_muted_chat_or_an_under_18_gets_no_flame_push(client, riya, on, monkeypatch):
    from app.addons import routes_addons_b14 as B
    from app import push as P
    told = []; monkeypatch.setattr(P, "queue", lambda uid, kind, title, body, data=None, force=False: told.append(uid))
    on("flameExpiryPush"); on("addons.hush.chatStreak"); now = _at_ist(21)
    with SessionLocal() as db:
        db.add(M.Conv(id="cv_flame2", members=["usr_riya", "u3"], created_by="u3", at=now - 9 * 86_400_000, state={"usr_riya": {"muted": True}})); db.flush()
        db.merge(B.B14StreakBest(conv_id="cv_flame2", best=3, current=3, at=now)); db.commit()
        db.add(M.ChatMsg(id="cm_flame2", conv_id="cv_flame2", sender="u3", kind="text", text="hi", at=now - 60_000)); db.commit()
        assert B.flame_warn(db, now) == 0 and told == []          # riya muted this chat
        c = db.get(M.Conv, "cv_flame2"); c.state = {}; db.commit()
        r = db.get(M.User, "usr_riya"); r.profile = {**(r.profile or {}), "teen": True, "birthDate": "2012-01-01"}; db.commit()
        try: assert B.flame_warn(db, now) == 0 and told == []     # an under-18 isn't pushed
        finally:
            r = db.get(M.User, "usr_riya"); r.profile = {**(r.profile or {}), "teen": False, "birthDate": "1995-01-01"}; db.commit()
        assert B.flame_warn(db, now) == 1 and told == ["usr_riya"]  # neither: told once


def test_badges_list_is_empty_for_an_under_18(client, riya, on):
    on("addons.hush.chatStreak")
    with SessionLocal() as db:
        r = db.get(M.User, "usr_riya"); r.profile = {**(r.profile or {}), "teen": True, "birthDate": "2012-01-01"}; db.commit()
    try: assert client.get("/addons/b14/streaks?badges=1", headers=riya).json() == []
    finally:
        with SessionLocal() as db:
            r = db.get(M.User, "usr_riya"); r.profile = {**(r.profile or {}), "teen": False, "birthDate": "1995-01-01"}; db.commit()
    assert client.get("/addons/b14/streaks?badges=1", headers=riya).status_code == 200
