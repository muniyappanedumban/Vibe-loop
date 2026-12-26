"""Speed (owner 21 Dec, yes 22 Dec): one person's resolved config is kept up to 5 s, but any write is seen at once and nothing is shared between people."""
from app import config, models as M
from app import config_resolver as R
from app.db import SessionLocal
from tests.test_v5 import set_features

def feats(uid):
    with SessionLocal() as db: return R.features_of(db, db.get(M.User, uid))

def test_switch_changes_are_seen_at_once(client, admin, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 30); R._PERSON.clear()
    set_features(client, admin, callAgenda=True)
    assert feats("usr_riya")["callAgenda"] is True and feats("u1")["callAgenda"] is True
    assert R._PERSON                                                             # it is cached now
    r = client.put("/admin/config/user:usr_riya", headers=admin, json={"features": {"callAgenda": False}}); assert r.status_code == 200, r.text
    assert feats("usr_riya")["callAgenda"] is False                              # per-person OFF: at once
    assert feats("u1")["callAgenda"] is True                                     # never another person's answer
    set_features(client, admin, callAgenda=False)
    assert feats("u1")["callAgenda"] is False                                    # admin OFF for everyone: at once

def test_any_write_moves_the_generation(client):
    from app.cache import cache
    before = cache.peek(R.WRITE_GEN)
    with SessionLocal() as db: db.get(M.User, "u1").bio = "x"; db.commit()
    assert cache.peek(R.WRITE_GEN) != before

def test_being_here_does_not_move_it(client):
    """Written once a minute for everybody in the app: if it counted, no kept answer would ever be found again with many people (load run, 26 Dec)."""
    from app.activity import touch
    from app.cache import cache
    with SessionLocal() as db:
        ses = M.AuthSession(user_id="u1"); db.add(ses); db.commit(); before = cache.peek(R.WRITE_GEN)
        db.get(M.User, "u1").last_seen_at = M.now_ms() + 1; ses.last_seen = M.now_ms() + 1; db.commit(); touch(db, "u1")
        assert cache.peek(R.WRITE_GEN) == before
        db.get(M.User, "u1").last_seen_at = M.now_ms() + 2; db.get(M.User, "u1").state = "Kerala"; db.commit()      # with anything else it counts
        assert (after := cache.peek(R.WRITE_GEN)) != before
        ses.last_seen = M.now_ms() + 3; db.get(M.User, "u1").last_seen_at = M.now_ms() + 3; db.add(M.KV(ns="t_here", key="a", value={})); db.commit()
        assert cache.peek(R.WRITE_GEN) != after

def test_old_answers_are_let_go(client, monkeypatch):
    """Kept for seconds, so only the people of the last seconds are held: it used to grow to 20,000 answers, over 1 GB in every server process (long run, 26 Dec)."""
    import time
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 30); R._PERSON.clear()
    at = time.monotonic(); monkeypatch.setattr(time, "monotonic", lambda: at)
    feats("usr_riya"); feats("u1"); assert len(R._PERSON) == 2
    at += R.PERSON_TTL + 1; feats("u2"); assert len(R._PERSON) == 1
    monkeypatch.setattr(R, "_PERSON_MAX", 2); feats("u1"); feats("usr_riya"); assert len(R._PERSON) == 2 and feats("usr_riya")
    R._PERSON.clear()

def test_off_when_config_cache_is_off(client, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); R._PERSON.clear()
    feats("usr_riya"); assert not R._PERSON
