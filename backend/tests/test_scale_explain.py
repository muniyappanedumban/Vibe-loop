# R80/R94 scale readiness, part 3 (vibeloop6): the hot read paths have an index the Postgres planner can use.
# How: for each hot query shape, EXPLAIN with sequential scans discouraged (SET LOCAL enable_seqscan = off) and
# require the named index in the plan. With seq scans off, Postgres still falls back to a Seq Scan when no usable
# index exists, so a missing or wrong index makes the plan miss the name and the test fails. Sorting is discouraged too: with the few rows of a
# test database, an index on the first column plus a sort costs the same as the ordered index, and the planner may take either.
# What this does NOT prove: real latency under load, cache behaviour, or plan choice at production row counts
# (that needs the Phase B load test on staging). PG only; skipped on other databases.
import pytest
from sqlalchemy import text
from app.db import engine

pytestmark = pytest.mark.skipif(engine.dialect.name != "postgresql", reason="EXPLAIN plans are Postgres-specific")

HOT = [
    # (what the app does, SQL shape, index that must serve it)
    ("feed: a creator's newest posts", "SELECT id FROM posts WHERE author_id = 'u1' ORDER BY at DESC LIMIT 20", "ix_posts_author_at"),
    ("home feed: people I follow (author_id IN)", "SELECT id FROM posts WHERE author_id IN ('u1','u2','u3') AND hidden = false ORDER BY at DESC LIMIT 20",
     ("ix_posts_author_at", "ix_posts_at", "ix_posts_author_id")),   # with IN, Postgres may pick either; never a Seq Scan
    ("feed: newest posts overall", "SELECT id FROM posts ORDER BY at DESC LIMIT 20", "ix_posts_at"),
    ("post page: its comments, newest first", "SELECT id FROM comments WHERE post_id = 'p1' ORDER BY at DESC LIMIT 50", "ix_comments_post_at"),
    ("chat room: latest messages (GET /conv/{cid}/messages, keyset page)",
     "SELECT id FROM chat_messages WHERE conv_id = 'c1' AND (expires_at IS NULL OR expires_at > 0) AND (send_at IS NULL OR send_at <= 0 OR sender = 'u1')"
     " AND (at < 9 OR (at = 9 AND id < 'm9')) ORDER BY at DESC, id DESC LIMIT 100", "ix_chat_messages_conv_at"),
    ("profile: who follows this person", "SELECT user_id FROM edges WHERE kind = 'follow' AND target = 'u1' LIMIT 50", "ix_edges_kind_target"),
    ("bell: my newest notices", "SELECT id FROM notices WHERE user_id = 'u1' ORDER BY at DESC LIMIT 30", "ix_notices_user_at"),
    ("bell: my unread count", "SELECT count(*) FROM notices WHERE user_id = 'u1' AND read = false", ("ix_notices_user_read", "ix_notices_user_id", "ix_notices_user_at")),   # any user_id-leading index serves it; Postgres picks between them on small tables
    ("likes: what I reacted to, newest first", "SELECT post_id FROM post_reactions WHERE user_id = 'u1' ORDER BY at DESC LIMIT 50", "ix_post_reactions_user_at"),
    ("every feed page: the reactions of its posts", "SELECT post_id, key, count(*) FROM post_reactions WHERE post_id IN ('p1','p2') GROUP BY post_id, key", "ix_post_reactions_post_key"),
    ("feed order: Blinks I saw lately", "SELECT spark_id FROM spark_views WHERE viewer_id = 'u1' AND at >= 5", "ix_spark_views_viewer_at"),
    ("every 10 seconds: planned chat messages that are due", "SELECT id FROM chat_messages WHERE send_at >= 5 AND send_at <= 9 ORDER BY send_at, id LIMIT 200", "ix_chat_messages_send_at"),
    ("messages that have to fade", "SELECT id FROM chat_messages WHERE expires_at IS NOT NULL AND expires_at < 9 LIMIT 2000", "ix_chat_messages_expires_at"),
    ("saving a post: the files it used", "SELECT media_id FROM media_uses WHERE place = 'post' AND ref_id = 'p1'", "ix_media_uses_ref_place"),
    ("payment checks: orders paid in the last day", "SELECT user_id FROM orders WHERE paid_at >= 5", "ix_orders_paid_at"),
    ("plans whose time has come", "SELECT id FROM subscriptions WHERE status = 'active' AND renews_at <= 9", "ix_subscriptions_status_renews"),
    ("reports about somebody", "SELECT id FROM speakup_tickets WHERE target_type = 'user' AND target_id = 'u1'", "ix_speakup_tickets_target_id"),
]


@pytest.mark.parametrize("what,sql,index", HOT, ids=[h[0] for h in HOT])
def test_hot_query_uses_its_index(client, what, sql, index):
    with engine.connect() as c:
        c.execute(text("SET LOCAL enable_seqscan = off")); c.execute(text("SET LOCAL enable_sort = off"))      # a few test rows make "other index + sort" as cheap as the ordered index: ask for the order the index gives
        plan = "\n".join(r[0] for r in c.execute(text("EXPLAIN " + sql)))
    ok = (index,) if isinstance(index, str) else index
    assert any(i in plan for i in ok), f"{what}: expected one of {ok} in the plan, got:\n{plan}"


def test_no_hot_query_reads_the_whole_table(client):
    for what, sql, _ in HOT:
        with engine.connect() as c:
            c.execute(text("SET LOCAL enable_seqscan = off")); c.execute(text("SET LOCAL enable_sort = off"))      # a few test rows make "other index + sort" as cheap as the ordered index: ask for the order the index gives
            plan = "\n".join(r[0] for r in c.execute(text("EXPLAIN " + sql)))
        assert "Seq Scan" not in plan, f"{what}: whole-table read:\n{plan}"


def test_the_check_can_fail(client):
    """Control: a filter on a column with no index (posts.kind) must NOT show an index scan, so a missing index above would fail."""
    with engine.connect() as c:
        c.execute(text("SET LOCAL enable_seqscan = off")); c.execute(text("SET LOCAL enable_sort = off"))      # a few test rows make "other index + sort" as cheap as the ordered index: ask for the order the index gives
        plan = "\n".join(r[0] for r in c.execute(text("EXPLAIN SELECT id FROM posts WHERE kind = 'thought' AND hidden = true")))
    assert "Seq Scan on posts" in plan and "ix_posts" not in plan, plan


@pytest.mark.parametrize("field,value", [("owner", "u1"), ("status", "queued")])
def test_studio_jobs_use_their_partial_indexes_with_the_apps_own_parameters(client, field, value):
    """The app's real statement, planned without knowing the parameter values (the worst case: a prepared statement's generic plan)."""
    from sqlalchemy import select
    from app import models as M, studio_jobs as SJ
    from app.kvutil import kv_ms
    q = select(M.KV).where(*SJ._where(field, value)).order_by(kv_ms("at").desc()).limit(100).compile(dialect=engine.dialect)
    names = list(q.params); sql = str(q) % {n: f"${i + 1}" for i, n in enumerate(names)}
    vals = ", ".join(str(v) if isinstance(v, int) else "'" + v + "'" for v in q.params.values())
    with engine.connect() as c:
        c.exec_driver_sql("SET LOCAL enable_seqscan = off"); c.exec_driver_sql("SET LOCAL plan_cache_mode = force_generic_plan")
        c.exec_driver_sql("PREPARE vl_studio AS " + sql)
        try: plan = "\n".join(r[0] for r in c.exec_driver_sql(f"EXPLAIN EXECUTE vl_studio({vals})"))
        finally: c.exec_driver_sql("DEALLOCATE vl_studio")
    assert f"ix_kv_studiojob_{field}" in plan, plan
