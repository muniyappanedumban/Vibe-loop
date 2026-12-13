"""The Blink tray: people you know first, strangers only for adults who want them. Off by default."""
import pytest
from app import blink_order as B, config_resolver as R, models as M
from app.blink_rule import Viewer
from app.cache import cache
from app.db import SessionLocal

ME, FOLLOWED, STRANGER = "usr_riya", "u3", "u4"

@pytest.fixture
def on(client, monkeypatch):
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(R.BASE["features"], "blinkOrder", True); cache.clear(); yield; cache.clear()

@pytest.fixture
def three(client):
    with SessionLocal() as db:
        for m in (M.Edge, M.Friend): db.query(m).filter_by(user_id=ME).delete()
        db.query(M.Edge).filter_by(target=ME).delete()
        db.add(M.Edge(user_id=ME, target=FOLLOWED, kind="follow")); now = M.now_ms()
        for i, (a, t) in enumerate(((STRANGER, "s"), (FOLLOWED, "f1"), (FOLLOWED, "f2"), (ME, "me"))): db.add(M.Spark(id=f"bo_{t}", author_id=a, hue=1, text=t, at=now - i * 1000))
        db.flush(); db.add(M.SparkView(spark_id="bo_f1", viewer_id=ME)); db.commit()

def ids(teen: str | None = None):
    """The order for ME; teen: this person is under 18 (nothing is saved)."""
    with SessionLocal() as db:
        if teen: x = db.get(M.User, teen); x.profile = {**(x.profile or {}), "teen": True}; db.flush()
        u = db.get(M.User, ME); rows = db.query(M.Spark).filter(M.Spark.id.like("bo_%")).order_by(M.Spark.at.desc()).all()
        out = [s.id[3:] for s in B.tray(db, u, rows, Viewer(db, u))]; db.rollback(); return out

def test_off_nothing_moves(client, riya, three): assert ids() == ["s", "f1", "f2", "me"] and client.get("/me/blink-prefs", headers=riya).status_code == 404

def test_people_i_know_come_first(client, three, on): assert ids() == ["me", "f2", "f1", "s"]

def test_no_strangers_if_i_say_so(client, riya, three, on):
    assert client.put("/me/blink-prefs", headers=riya, json={"strangers": False}).json() == {"strangers": False, "fixed": False} and ids() == ["me", "f2", "f1"]
    client.put("/me/blink-prefs", headers=riya, json={"strangers": True}); assert ids()[-1] == "s"

def test_under_18s_and_strangers_stay_apart(client, three, on): assert ids(teen=ME) == ["me", "f2", "f1"] == ids(teen=STRANGER)

def test_following_an_under_18_is_not_knowing_them(client, three, on):
    assert ids(teen=FOLLOWED) == ["me", "s"]
    with SessionLocal() as db: db.add(M.Edge(user_id=FOLLOWED, target=ME, kind="follow")); db.commit()
    assert ids(teen=FOLLOWED) == ["me", "f2", "f1", "s"]

@pytest.mark.parametrize("who", [{"hide_from": ["u5"]}, {"include_ids": [ME]}])
def test_the_authors_choice_of_people_is_no_way_in(client, three, on, who):
    """Hidden from one person: still a stranger's. Chosen by a stranger: not for an under-18."""
    with SessionLocal() as db: s = db.get(M.Spark, "bo_s"); [setattr(s, k, v) for k, v in who.items()]; db.commit()
    assert "s" not in ids(teen=ME) and "s" in ids() and ("s" in ids(teen=STRANGER)) == ("include_ids" in who)      # an under-18 may choose an adult

def test_no_strangers_also_means_no_suggested_stories(client, riya, three, on):
    client.put("/me/blink-prefs", headers=riya, json={"strangers": False})
    assert client.get("/blinks/suggested", headers=riya).json() == {"items": [], "off": True}
    client.put("/me/blink-prefs", headers=riya, json={"strangers": True}); assert "off" not in client.get("/blinks/suggested", headers=riya).json()
