"""Scale (vibeloop8; vibeloop1: away_ids() from the hot end): leaving.away_sql puts away_ids() inside the query (blocks either way, the leaving
and the deactivated lists, never oneself), so search, bootstrap and the comments list no longer load everybody leaving or deactivated per
request. The same people, proven against away_ids() itself, and per surface (red if the condition is dropped)."""
import pytest
from sqlalchemy import select
from app.db import SessionLocal
from app import models as M
from app.leaving import away_ids, away_sql, LIST, DEACT
from app.security import make_access

ME, GONE, DEAD, BLK, BLKME, OPEN = "usr_awme", "usr_awgone", "usr_awdead", "usr_awblk", "usr_awblkme", "usr_awopen"
WORD = "zqawayword"


def h(uid):
    with SessionLocal() as db: return {"Authorization": f"Bearer {make_access(db.get(M.User, uid))}"}


@pytest.fixture()
def world(client):
    with SessionLocal() as db:
        for uid in (ME, GONE, DEAD, BLK, BLKME, OPEN):
            db.merge(M.User(id=uid, email=f"{uid}@t.example", handle=f"@{uid}{WORD}", name=f"{WORD} {uid}", role="creator", password_hash="!x"))
        db.flush()
        g = db.get(M.User, GONE); g.settings = {"deleteAt": M.now_ms() + 86_400_000}; db.flush()
        if not db.get(M.KV, (LIST, GONE)): db.add(M.KV(ns=LIST, key=GONE, value={}))
        if not db.get(M.KV, (DEACT, DEAD)): db.add(M.KV(ns=DEACT, key=DEAD, value={}))
        db.add(M.Edge(user_id=ME, kind="block", target=BLK)); db.add(M.Edge(user_id=BLKME, kind="block", target=ME))
        for uid in (GONE, DEAD, BLK, BLKME, OPEN):
            db.add(M.Post(id=f"p_{uid}", author_id=uid, kind="thought", text=f"{WORD} by {uid}", tags=[WORD], audience="public"))
        db.add(M.Post(id="p_awhost", author_id=ME, kind="thought", text="host", audience="public")); db.flush()
        for uid in (GONE, DEAD, BLK, BLKME, OPEN): db.add(M.Comment(post_id="p_awhost", by=uid, text=f"c {uid}"))
        db.commit()
    return h(ME)


def test_same_people_as_away_ids(world):
    with SessionLocal() as db:
        for viewer in (ME, GONE, BLK, OPEN):
            old = away_ids(db, viewer)
            kept = set(db.scalars(select(M.User.id).where(away_sql(M.User.id, viewer))))
            every = set(db.scalars(select(M.User.id)))
            assert every - kept == old & every, (viewer, sorted((every - kept) ^ (old & every)))
        assert GONE in every - set(db.scalars(select(M.User.id).where(away_sql(M.User.id, ME)))) and GONE in set(db.scalars(select(M.User.id).where(away_sql(M.User.id, GONE))))


HIDDEN = (GONE, DEAD, BLK, BLKME)


@pytest.mark.parametrize("path,needle", [(f"/search/v2?q={WORD}&type=people", "{}"), (f"/search/v2?q={WORD}&type=posts", "p_{}"),
                                         (f"/search/v2?q=%23{WORD}&type=posts", "p_{}"), ("/posts/p_awhost/comments", "c {}")])
def test_surfaces_hide_the_same_people(client, world, path, needle):
    t = client.get(path, headers=world); assert t.status_code == 200, f"{path}: {t.status_code} {t.text[:200]}"
    assert needle.format(OPEN) in t.text, f"{path}: the control is missing, so this proves nothing"
    shown = [x for x in HIDDEN if needle.format(x) in t.text]
    assert not shown, f"{path}: shows {shown}"


def test_tag_counts_leave_them_out(client, world):
    r = client.get(f"/search/v2?q={WORD}&type=tags", headers=world).json()["tags"]
    assert [t["posts"] for t in r if t["tag"] == f"#{WORD}"] == [1], r          # only OPEN's post counts


def test_bootstrap_creators_leave_them_out(client, world):
    t = client.get("/bootstrap", headers=world).text
    assert not [x for x in HIDDEN if f'"{x}"' in t and f"@{x}{WORD}" in t], "bootstrap lists a hidden creator"


def test_scheduled_deletion_hidden_even_without_a_list_row(world):
    """vibeloop5: a scheduled deletion that the list hook missed (raw SQL, old rows) is still hidden, as pending_deletion_ids() hid it."""
    from sqlalchemy import text
    with SessionLocal() as db:
        db.merge(M.User(id="usr_awraw", email="awraw@t.example", handle="@awraw", name="raw", role="user", password_hash="!x")); db.flush()
        db.add(M.PrivacyRequest(user_id="usr_awraw", kind="deletion", status="scheduled")); db.commit()
        db.execute(text("UPDATE users SET settings = CAST(:s AS JSON) WHERE id = 'usr_awraw'"), {"s": '{"deleteAt": 99999999999999}'}); db.commit()   # behind the ORM's back
        assert db.get(M.KV, (LIST, "usr_awraw")) is None
        kept = set(db.scalars(select(M.User.id).where(away_sql(M.User.id, ME))))
        assert "usr_awraw" not in kept and "usr_awraw" in set(db.scalars(select(M.User.id).where(away_sql(M.User.id, "usr_awraw"))))


def test_away_lazy_equals_away_ids(world):
    from app.leaving import Away
    with SessionLocal() as db:
        every = list(db.scalars(select(M.User.id)))
        for viewer in (ME, GONE, BLK):
            old = away_ids(db, viewer); a = Away(db, viewer).load(every[: len(every) // 2])
            assert {i for i in every if i in a} == old & set(every), viewer
        assert "usr_nobody_at_all" not in Away(db, ME)                  # no account: not away, as away_ids() never listed it
        with pytest.raises(TypeError): bool(Away(db, ME))


TIER2 = ["job_board", "hood_plus", "routes_reviews", "routes_live_schedule", "routes_social2", "routes_feed"]


@pytest.mark.parametrize("mod", TIER2)
def test_tier2_never_reads_the_whole_away_set(mod):
    import pathlib
    src = pathlib.Path(__import__(f"app.{mod}", fromlist=["x"]).__file__).read_text()
    assert "away_ids(" not in src, f"app/{mod}.py still calls away_ids()"
