"""Scale (vibeloop8; vibeloop1's conditions, as test_hidden_authors): leaving_ids() and regional_trends' private_ids() no longer read the whole
leaving list or every private account per request; each surface asks about the people in hand (leaving.Leaving, private_rows among ids).
Same rules: somebody leaving is gone for everyone else (never for themselves); a private author's tags/sounds stay out of regional trends.
Every test is red if its surface drops the filter."""
import inspect, pathlib
import pytest
from sqlalchemy import select
from app.db import SessionLocal
from app import models as M
from app.leaving import Leaving, LIST, leaving_ids

GONE, OPEN, PRIV = "usr_lvgone", "usr_lvopen", "usr_lvpriv"


@pytest.fixture()
def world(client):
    with SessionLocal() as db:
        for uid in (GONE, OPEN, PRIV): db.merge(M.User(id=uid, email=f"{uid}@t.example", handle=f"@{uid}", name=uid, role="user", password_hash="!x"))
        db.flush()
        g = db.get(M.User, GONE); g.settings = {**(g.settings or {}), "deleteAt": M.now_ms() + 86_400_000}
        p = db.get(M.User, PRIV); p.profile = {**(p.profile or {}), "social_private": True}
        db.flush()
        if not db.get(M.KV, (LIST, GONE)): db.add(M.KV(ns=LIST, key=GONE, value={}))
        db.commit()
    return True


def test_leaving_answers_like_the_old_list(world):
    with SessionLocal() as db:
        every = list(db.scalars(select(M.User.id))); old = leaving_ids(db)
        lv = Leaving(db).load(every[: len(every) // 2])                     # half loaded, half one by one
        assert {i for i in every if i in lv} == old & set(every)
        assert GONE not in Leaving(db, but=GONE) and GONE in Leaving(db, but=OPEN)          # never hidden from themselves
        assert Leaving(db).among([GONE, OPEN, ""]) == {GONE}
        for bad in (lambda: bool(lv), lambda: len(lv), lambda: list(lv), lambda: {"x"} | lv):
            with pytest.raises(TypeError): bad()


def test_authors_for_leaves_out_the_leaving(world):
    from app.serial import authors_for
    with SessionLocal() as db:
        got = authors_for(db, {GONE, OPEN}, db.get(M.User, "usr_riya"))
        assert OPEN in got and GONE not in got


def test_post_preload_marks_leaving_commenters(world):
    from app.serial import preload_posts
    with SessionLocal() as db:
        db.add(M.Post(id="p_lvopen", author_id=OPEN, kind="thought", text="hi", audience="public")); db.flush()
        db.add(M.Comment(post_id="p_lvopen", by=GONE, text="from a leaver")); db.add(M.Comment(post_id="p_lvopen", by=OPEN, text="own")); db.commit()
        pre = preload_posts(db, [db.get(M.Post, "p_lvopen")], db.get(M.User, "usr_riya"))
        assert GONE in pre["away"] and OPEN not in pre["away"] and GONE not in pre["authors"]


def test_loop_members_and_names(world):
    from app.serial import loop_json
    from app.routes_loop_extras import _names
    with SessionLocal() as db:
        l = M.Loop(id="lp_lv", owner_id=OPEN, title="Leavers", template="t", opened_at=M.now_ms(), members=[{"id": GONE, "name": "G"}, {"id": OPEN, "name": "O"}])
        db.add(l); db.commit()
        assert [m["id"] for m in loop_json(db, l)["members"]] == [OPEN]
        assert set(_names(db, l)) == {OPEN}


def test_live_questions_hide_the_leaving_but_not_from_themselves(world):
    from app.routes_live import _q_out
    items = [{"id": "q1", "text": "a", "by": GONE, "up": [], "answered": False, "at": 1}, {"id": "q2", "text": "b", "by": OPEN, "up": [], "answered": False, "at": 2}]
    with SessionLocal() as db:
        seen = {q["id"] for q in _q_out(items, OPEN, db)}; own = {q["id"] for q in _q_out(items, GONE, db)}
    assert seen == {"q2"} and "q1" in own


def test_library_drops_leaving_authors(world):
    from app.glow_library import _visible
    with SessionLocal() as db:
        db.add(M.Post(id="p_lvg", author_id=GONE, kind="thought", text="x", audience="public")); db.add(M.Post(id="p_lvo", author_id=OPEN, kind="thought", text="y", audience="public")); db.commit()
        ok = _visible(db, db.get(M.User, "usr_riya"), ["p_lvg", "p_lvo"])
    assert "p_lvo" in ok and "p_lvg" not in ok


def test_store_leaves_out_leaving_creators_in_sql(world, monkeypatch):
    from app import routes_store as S
    monkeypatch.setattr(S, "gate", lambda *a, **k: None)
    with SessionLocal() as db:
        for uid in (GONE, OPEN): db.add(M.Product(id=f"pr_{uid}", creator_id=uid, title="t", price=0, active=True))
        db.commit()
        me = db.get(M.User, "usr_riya")
        ids = {p["id"] for p in S.list_store(creator=None, limit=100, offset=0, u=me, db=db)}
        own = {p["id"] for p in S.list_store(creator=GONE, limit=100, offset=0, u=db.get(M.User, GONE), db=db)}
    assert f"pr_{OPEN}" in ids and f"pr_{GONE}" not in ids and f"pr_{GONE}" in own


def test_regional_trends_keep_private_and_leaving_out(world):
    from app import regional_trends as R
    from app.models_signals import PostView
    import datetime as dt
    day = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d")
    with SessionLocal() as db:
        for uid in (GONE, OPEN, PRIV):
            db.add(M.Post(id=f"p_rt_{uid}", author_id=uid, kind="thought", text="t", audience="public", tags=[f"rt{uid[-4:]}"]))
        db.flush()
        for uid in (GONE, OPEN, PRIV):
            for v in ("u1", "u2", "u3", "u4"): db.add(PostView(post_id=f"p_rt_{uid}", viewer_id=v, day=day, last_at=M.now_ms()))
        db.commit()
        tags = {t["key"].lstrip("#") for t in R.compute(db, 24, None, None, 50)["tags"]}
    assert "rtopen" in tags, f"control tag missing (viewer threshold?): {tags}"
    assert "rtgone" not in tags and "rtpriv" not in tags, tags


MOVED = ["serial", "glow_library", "public_groups", "regional_trends", "routes_blink_stickers", "routes_live", "routes_loop_extras", "routes_store"]


@pytest.mark.parametrize("mod", MOVED)
def test_moved_surfaces_never_read_the_whole_lists(mod):
    """Guard: these per-request surfaces must not call leaving_ids() or private_ids() again."""
    src = pathlib.Path(__import__(f"app.{mod}", fromlist=["x"]).__file__).read_text()
    assert "leaving_ids(" not in src, f"app/{mod}.py calls leaving_ids()"
    assert "private_ids(" not in src, f"app/{mod}.py calls private_ids()"
