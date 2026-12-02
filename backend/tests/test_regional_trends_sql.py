"""Scale (vibeloop8, vibeloop1's plan): regional trends are counted in the database (GROUP BY ... HAVING >= MIN_VIEWERS, LIMIT), never every view
of the window loaded into Python. Same answer as the earlier Python version on seeded data, and a fixed number of queries however many views."""
import datetime as dt
from sqlalchemy import event
from app.db import SessionLocal, engine
from app import models as M
from app import regional_trends as R
from app.models_signals import PostView
from app.leaving import LIST

AUTH = ["usr_rta", "usr_rtb", "usr_rtpriv", "usr_rtgone"]
VIEW = [f"usr_rtv{i}" for i in range(8)]


def _seed():
    day = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d")
    with SessionLocal() as db:
        for i, uid in enumerate(AUTH + VIEW):
            db.merge(M.User(id=uid, email=f"{uid}@t.example", handle=f"@{uid}", name=uid, role="user", password_hash="!x",
                            state="TN" if i % 2 else "KA", profile={"country": "IN" if i % 3 else "in"}))
        db.flush()
        db.get(M.User, "usr_rtpriv").profile = {"social_private": True}
        g = db.get(M.User, "usr_rtgone"); g.settings = {"deleteAt": M.now_ms() + 86_400_000}; db.flush()
        if not db.get(M.KV, (LIST, "usr_rtgone")): db.add(M.KV(ns=LIST, key="usr_rtgone", value={}))
        posts = [("p_rt1", "usr_rta", ["#Chai", "@usr_rtb", "rain"], "song-a"), ("p_rt2", "usr_rtb", ["chai", " Rain"], "song-a"),
                 ("p_rt3", "usr_rta", ["solo", 5], None), ("p_rt4", "usr_rtpriv", ["secret"], "song-p"), ("p_rt5", "usr_rtgone", ["leaver"], "song-g"),
                 ("p_rt6", "usr_rtb", ["zz" * 30, "\t#Diwali\n", "\u00a0@ravi", "\u3000Pongal "], "song-b"), ("p_rt7", "usr_rta", [" #diwali", "pongal"], None),
                 ("p_rt8", "usr_rta", ["ÉTÉ", "தீபாவளி", "होली"], None), ("p_rt9", "usr_rtb", ["été", "#தீபாவளி", "होली"], None)]
        for pid, a, tags, snd in posts:
            db.add(M.Post(id=pid, author_id=a, kind="thought", text="t", audience="public", tags=tags, sound=snd))
        db.flush()
        views = {"p_rt1": VIEW[:2], "p_rt2": VIEW[2:4], "p_rt3": VIEW[:5], "p_rt4": VIEW, "p_rt5": VIEW, "p_rt6": VIEW[:3], "p_rt7": VIEW[3:5], "p_rt8": VIEW[:2], "p_rt9": VIEW[5:7]}
        for pid, vs in views.items():
            for v in vs: db.add(PostView(post_id=pid, viewer_id=v, day=day, last_at=M.now_ms()))
        db.commit()


def test_same_answer_as_before(client):
    _seed()
    with SessionLocal() as db:
        for args in [(24, None, None, 20), (24, None, None, 1), (48, "TN", None, 20), (24, None, "IN", 50), (24, "KA", "in", 5)]:
            new, old = R.compute(db, *args), R.compute_reference(db, *args)
            assert new == old, (args, new, old)
        r = R.compute(db, 24, None, None, 50)
    keys = {t["key"] for t in r["tags"]}
    assert "chai" in keys and "rain" in keys, r
    assert "diwali" in keys and "pongal" in keys and not any(k.startswith("@") or k != k.strip() for k in keys), r   # every Unicode space trimmed, '@' after it skipped          # 2 + 2 viewers on two posts: counted together, as before
    # each of these has 2 viewers per post: listed only if both posts' spellings group as ONE trend (PG lower() under the image's en_US.utf8)
    assert {"été", "தீபாவளி", "होली"} <= keys, f"accented/Tamil/Hindi tags didn't group (lc_ctype?): {sorted(keys)}"
    assert not keys & {"secret", "leaver"} and not {s["key"] for s in r["sounds"]} & {"song-p", "song-g"}, r


@__import__("pytest").mark.skipif(int(__import__("os").environ.get("PYTEST_XDIST_WORKER_COUNT", "1") or 1) > 1, reason="query counts of a shared database: run with -n 0")
def test_query_count_does_not_grow_with_views(client):
    _seed()
    def count():
        n = [0]
        def hook(*a): n[0] += 1
        event.listen(engine, "before_cursor_execute", hook)
        try:
            with SessionLocal() as db: R.compute(db, 24, None, None, 20)
        finally: event.remove(engine, "before_cursor_execute", hook)
        return n[0]
    a = count()
    day = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d")
    with SessionLocal() as db:
        for i in range(40):
            db.merge(M.User(id=f"usr_rtx{i}", email=f"rtx{i}@t.example", handle=f"@rtx{i}", name="x", role="user", password_hash="!x")); db.flush()
            db.add(M.Post(id=f"p_rtx{i}", author_id="usr_rta", kind="thought", text="t", audience="public", tags=[f"x{i}"]))
            db.flush(); db.add(PostView(post_id=f"p_rtx{i}", viewer_id=f"usr_rtx{i}", day=day, last_at=M.now_ms()))
        db.commit()
    b = count()
    assert b == a and a <= 6, f"regional trends: {a} -> {b} queries with 40 more posts and views"
