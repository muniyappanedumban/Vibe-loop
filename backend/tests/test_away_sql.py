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
        d = db.get(M.User, DEAD); d.suspended = True; d.settings = {**(d.settings or {}), "_deactivatedAt": M.now_ms()}; db.flush()   # as routes_deactivate leaves it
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


# ---------- blocked_ids() moved (vibeloop1: it sits on almost every read) ----------
SCHED = "usr_awsched"


@pytest.fixture()
def world2(world):
    """+ a scheduled deletion (request + deleteAt) on top of world's deactivated, blocked and blocking people."""
    with SessionLocal() as db:
        db.merge(M.User(id=SCHED, email=f"{SCHED}@t.example", handle=f"@{SCHED}{WORD}", name=f"{WORD} {SCHED}", role="creator", password_hash="!x")); db.flush()
        s = db.get(M.User, SCHED); s.settings = {"deleteAt": M.now_ms() + 86_400_000}; db.flush()
        db.add(M.PrivacyRequest(user_id=SCHED, kind="deletion", status="scheduled"))
        db.add(M.Post(id=f"p_{SCHED}", author_id=SCHED, kind="thought", text=f"{WORD} by {SCHED}", tags=[WORD], audience="public")); db.commit()
    return world


def test_blocked_lazy_equals_blocked_ids(world2):
    from app.leaving import Blocked, blocked_sql
    from app.routes_feed import blocked_ids
    from app.v2common import forget_pending_deletion
    with SessionLocal() as db:
        every = list(db.scalars(select(M.User.id)))
        for viewer in (ME, DEAD, SCHED, OPEN):
            forget_pending_deletion(db)
            old = blocked_ids(db, M.User(id=viewer))
            lazy = Blocked(db, viewer).load(every[: len(every) // 2])
            kept = set(db.scalars(select(M.User.id).where(blocked_sql(M.User.id, viewer))))
            assert {i for i in every if i in lazy} == old & set(every) == set(every) - kept, viewer
        assert SCHED not in Blocked(db, SCHED) and DEAD not in Blocked(db, DEAD)        # never hidden from themselves


B_HIDDEN = (DEAD, BLK, BLKME, SCHED)


@pytest.mark.parametrize("path", ["/feed", "/feed/v2?mode=fresh", "/bootstrap"])
def test_feeds_hide_blocked_deactivated_and_scheduled(client, world2, path):
    t = client.get(path, headers=world2); assert t.status_code == 200, f"{path}: {t.status_code}"
    shown = [x for x in B_HIDDEN if f"p_{x}" in t.text]
    assert not shown, f"{path}: shows posts of {shown}"


@pytest.mark.parametrize("who", B_HIDDEN)
def test_single_post_and_profile_are_404(client, world2, who):
    assert client.get(f"/posts/p_{who}/comments", headers=world2).status_code == 404, f"post of {who}"
    assert client.get(f"/users/{who}/posts", headers=world2).status_code == 404, f"profile of {who}"
    assert client.get(f"/posts/p_{OPEN}/comments", headers=world2).status_code == 200


HOT_BLOCKED = ["routes_ranking", "glow_visible", "blink_rule", "media_scope", "routes_duet", "routes_pro_profile", "routes_soc_originals", "routes_micro", "routes_feed",
               "routes_live_schedule", "routes_channels", "routes_places", "post_insights", "routes_blink_stickers", "public_groups"]


@pytest.mark.parametrize("mod", HOT_BLOCKED)
def test_hot_modules_never_read_the_whole_blocked_set(mod):
    import pathlib
    src = pathlib.Path(__import__(f"app.{mod}", fromlist=["x"]).__file__).read_text()
    assert "blocked_ids(" not in src.replace("def blocked_ids(", ""), f"app/{mod}.py still calls blocked_ids()"   # routes_feed still defines it for the rest


# ---------- pending deletions + the add-ons (vibeloop1: every platform-wide set off the request paths) ----------
def test_pending_lazy_equals_pending_deletion_ids(world2):
    from app.v2common import pending, pending_deletion_ids, forget_pending_deletion
    with SessionLocal() as db:
        every = list(db.scalars(select(M.User.id)))
        forget_pending_deletion(db); old = set(pending_deletion_ids(db))
        forget_pending_deletion(db); p = pending(db).load(every[: len(every) // 2])
        assert {i for i in every if i in p} == old & set(every) and SCHED in old and DEAD in old
        with pytest.raises(TypeError): bool(p)


def test_blocked_between_and_with_still_see_pending(world2):
    from app.v2common import blocked_between, blocked_with
    with SessionLocal() as db:
        assert blocked_between(db, ME, SCHED) and blocked_between(db, DEAD, ME) and not blocked_between(db, ME, OPEN)
        assert blocked_with(db, ME, {SCHED, DEAD, OPEN, BLK}) == {SCHED, DEAD, BLK}
        assert blocked_with(db, SCHED, {OPEN, ME}) == {OPEN, ME}            # a pending person is apart from everyone


def test_no_request_path_reads_a_platform_wide_list():
    """Guard: outside their own definitions (and leaving.repair, an hourly job), nothing calls the whole-list helpers any more."""
    import pathlib, re
    root = pathlib.Path(__import__("app").__file__).parent; bad = []
    for p in root.rglob("*.py"):
        for n, line in enumerate(p.read_text().splitlines(), 1):
            code = line.split("#", 1)[0]       # comments may name them
            if re.search(r"\b(away_ids|leaving_ids|pending_deletion_ids|private_ids|deactivated_ids)\(", code) and not re.search(r"^\s*def |\"\"\"|`", code):
                bad.append(f"{p.relative_to(root)}:{n}")
    allowed = {"leaving.py", "v2common.py", "routes_feed.py", "private_account.py"}       # the definitions and the hourly repair
    assert not [b for b in bad if b.split(":")[0].split("/")[-1] not in allowed], [b for b in bad if b.split(":")[0].split("/")[-1] not in allowed]


def test_search_people_survive_the_preload(client, world2):
    """vibeloop2's N+1 read found this too: users was a result read once by load(), so /search (Glow Seek) lost every person."""
    from sqlalchemy import select as _s
    r = client.get(f"/search?q={WORD}", headers=world2)
    if r.status_code == 404: pytest.skip("no /search route at this SHA")
    assert r.status_code == 200 and OPEN in r.text, r.text[:300]


def test_pre_loads_once_and_keeps_rows(world2):
    from app.leaving import Away, pre
    from sqlalchemy import event
    from app.db import engine
    with SessionLocal() as db:
        posts = list(db.scalars(select(M.Post).where(M.Post.id.in_([f"p_{x}" for x in (OPEN, DEAD, BLK, SCHED)]))))
        a = Away(db, ME); got = pre(a, iter(posts), "author_id"); assert got == posts
        n = [0]; hook = lambda *x: n.__setitem__(0, n[0] + 1)
        event.listen(engine, "before_cursor_execute", hook)
        try: hidden = [p.author_id for p in got if p.author_id in a]
        finally: event.remove(engine, "before_cursor_execute", hook)
        assert n[0] == 0 and set(hidden) == {DEAD, BLK, SCHED}, (n[0], hidden)


def test_inline_comments_leave_out_the_deactivated_and_pending(client, world2):
    """vibeloop6 / owner's privacy rule: under a post (bootstrap, feeds) no comment text of a deactivated or pending-deletion account, nor of anyone blocked."""
    with SessionLocal() as db:
        db.add(M.Comment(post_id="p_awhost", by=SCHED, text="c usr_awsched")); db.commit()
    from app.serial import preload_posts, post_json
    with SessionLocal() as db:
        me = db.get(M.User, ME); p = db.get(M.Post, "p_awhost")
        texts = [c["text"] for c in post_json(db, p, me, preload_posts(db, [p], me))["comments"]]
    assert not [t for t in texts if any(t == f"c {x}" for x in (DEAD, SCHED, BLK, BLKME, GONE))], texts
