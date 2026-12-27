"""Scale /search/all (vibeloop6, migration b8d0f2a4c6e9): trigram indexes exist, a Blink search reads its authors in one go (no N+1),
the whole search stays under a statement budget, and a one-letter query reads names and tags only."""
import time
from sqlalchemy import event, insert, text
from app import models as M
from app.db import engine, SessionLocal

BUDGET = 110      # all categories, measured 98 on the perf probe (was 98 + one users read per Blink found)


def _seed(rid, n, tag):
    db = SessionLocal(); now = int(time.time() * 1000); riya = db.get(M.User, rid)
    tpl = {c.name: getattr(riya, c.key) for c in M.User.__table__.columns}
    db.execute(insert(M.User), [{**tpl, "id": f"{tag}{i}", "handle": f"{tag}h{i}", "email": f"{tag}{i}@scale.test", "name": f"Scale {i}"} for i in range(n)])
    db.execute(insert(M.Edge), [{"user_id": rid, "target": f"{tag}{i}", "kind": "follow", "at": now} for i in range(n)])
    db.execute(insert(M.Spark), [{"id": f"{tag}s{i}", "author_id": f"{tag}{i}", "hue": 200, "text": f"masala {tag} blink", "at": now - i, "expires_at": now + 86_400_000, "close": False} for i in range(n)])
    db.commit(); db.close()


def _count(client, h, params):
    assert client.get("/search/all", headers=h, params=params).status_code == 200      # warm: the config and switches are read and cached by this one
    least = None      # the engine's listener also hears a background thread of this process: the least of three is the search itself, and one more read per Blink would be in all three
    for _ in range(3):
        n = [0]
        def c(*a, **k): n[0] += 1
        event.listen(engine, "before_cursor_execute", c)
        try: r = client.get("/search/all", headers=h, params=params)
        finally: event.remove(engine, "before_cursor_execute", c)
        assert r.status_code == 200, r.text
        least = n[0] if least is None else min(least, n[0])
    return least, r.json()


def test_trigram_indexes_exist():
    from app.models import SEARCH_ALL_TRGM
    with engine.connect() as c:
        if not c.execute(text("select 1 from pg_extension where extname = 'pg_trgm'")).first(): return
        have = {r[0] for r in c.execute(text("select indexname from pg_indexes where indexname like '%_trgm'"))}
    assert {n for n, _, _ in SEARCH_ALL_TRGM} | {"ix_posts_text_trgm", "ix_users_handle_trgm", "ix_users_name_trgm"} <= have


def test_blink_authors_read_once_and_budget(client, riya, admin):
    from tests.test_v5 import set_features
    set_features(client, admin, unifiedSearch=True)
    rid = client.get("/me", headers=riya).json()["id"]
    _seed(rid, 2, "sca")
    few, body = _count(client, riya, {"q": "masala", "cats": "blinks", "limit": 20})
    assert len(body["results"]["blinks"]) == 2
    _seed(rid, 12, "scb")
    many, body = _count(client, riya, {"q": "masala", "cats": "blinks", "limit": 20})
    assert len(body["results"]["blinks"]) == 14 and many <= few      # no extra statement per Blink (one fewer when the settings were still warm)
    total, body = _count(client, riya, {"q": "masala", "limit": 20})
    assert total <= BUDGET and not body["failed"]


def test_one_letter_finds_names_and_reads_no_other_table(client, riya, admin):
    """One letter still finds people whose name starts with it; the categories without an index for it aren't read."""
    from tests.test_v5 import set_features
    set_features(client, admin, unifiedSearch=True)
    r = client.get("/search/all", headers=riya, params={"q": "z"}).json()
    assert r["results"]["people"] and all("z" in (p["handle"] + p["name"]).lower() for p in r["results"]["people"])
    assert set(r["results"]) <= {"people", "creators", "hashtags"} and not r["failed"]


def test_no_search_starts_from_every_account(client, riya, admin):
    """`x IN (SELECT users.id FROM users WHERE <rules>)` read the whole users table on every search: the rules are asked of the rows in hand."""
    from tests.test_v5 import set_features
    set_features(client, admin, unifiedSearch=True)
    seen = []
    def c(conn, cur, stmt, *a, **k): seen.append(" ".join(stmt.split()))
    event.listen(engine, "before_cursor_execute", c)
    try: r = client.get("/search/all", headers=riya, params={"q": "chai"})
    finally: event.remove(engine, "before_cursor_execute", c)
    assert r.status_code == 200 and not r.json()["failed"], r.text
    assert not [s for s in seen if "IN (SELECT users.id FROM users WHERE users.suspended" in s and "similarity(" not in s]      # close spellings read the trigram index and stop at POOL rows
