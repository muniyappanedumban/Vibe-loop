"""One person's page never reads everybody's kv rows: every filter of kvutil.kv_by / kv_ms_col uses its partial index, also when the planner doesn't know the values."""
import importlib.util
import json
import pathlib
import pytest
from sqlalchemy import select
from app import models as M
from app.db import SessionLocal, engine
from app.kvutil import kv_by, kv_ms_col

MIG = pathlib.Path(__file__).resolve().parents[1] / "migrations/versions/b2d4f6a8c0e3_kv_person_indexes.py"


def plan(q) -> str:
    c = q.compile(dialect=engine.dialect); names = list(c.params); sql = c.string % {(c.escaped_bind_names or {}).get(n, n): f"${i + 1}" for i, n in enumerate(names)}
    vals = ", ".join(str(v) if isinstance(v, int) else f"'{v}'" for v in c.params.values())
    with engine.connect() as x:
        x.exec_driver_sql("SET LOCAL enable_seqscan = off"); x.exec_driver_sql("SET LOCAL plan_cache_mode = force_generic_plan"); x.exec_driver_sql("PREPARE vl_kv AS " + sql)
        try: return "\n".join(r[0] for r in x.exec_driver_sql(f"EXPLAIN EXECUTE vl_kv({vals})"))
        finally: x.exec_driver_sql("DEALLOCATE vl_kv")


@pytest.mark.parametrize("ns,field", M.KV_BY)
def test_by_person(client, ns, field): assert f"ix_kv_{ns.lower()}_{field.lower()}" in plan(select(M.KV).where(*kv_by(ns, field, "u1")))


@pytest.mark.parametrize("ns,field", M.KV_MS)
def test_by_time(client, ns, field):
    n, at = kv_ms_col(ns, field); assert f"ix_kv_{ns.lower()}_{field.lower()}" in plan(select(M.KV).where(n, at < 5))


def test_the_migration_builds_the_same_indexes_as_the_models(client):
    s = importlib.util.spec_from_file_location("mig", MIG); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
    assert tuple(m.BY) == M.KV_BY and tuple(m.MS) == M.KV_MS and m.PREFIX == M.KV_PREFIX
    with engine.connect() as c: have = dict(c.exec_driver_sql("SELECT indexname, indexdef FROM pg_indexes WHERE tablename = 'kv'").all())
    with engine.connect() as c:      # the same text, not only the same names
        for name, what in m.INDEXES:
            c.exec_driver_sql(f"CREATE INDEX zz_same ON {what}"); d = c.exec_driver_sql("SELECT indexdef FROM pg_indexes WHERE indexname = 'zz_same'").scalar(); c.exec_driver_sql("DROP INDEX zz_same")
            assert d.replace("zz_same", name) == have[name]
        c.rollback()


def test_only_mine_comes_back(client, riya):
    now = M.now_ms(); v = lambda who, at=now: {"user": who, "at": at, "module": "glow", "lang": "en", "messages": []}   # noqa: E731
    with SessionLocal() as db: db.add_all([M.KV(ns="assistantConv", key="kvt1", value=v("usr_riya")), M.KV(ns="assistantConv", key="kvt2", value=v("u4"))]); db.commit()
    try:
        ids = {c["id"] for c in client.get("/assistant/conversations", headers=riya).json()}; assert "kvt1" in ids and "kvt2" not in ids
        assert client.delete("/assistant/conversations", headers=riya).json()["deleted"] >= 1
        with SessionLocal() as db: assert db.get(M.KV, ("assistantConv", "kvt1")) is None and db.get(M.KV, ("assistantConv", "kvt2")) is not None
    finally:
        with SessionLocal() as db: db.query(M.KV).filter(M.KV.ns == "assistantConv", M.KV.key.in_(("kvt1", "kvt2"))).delete(); db.commit()


def test_keys_that_start_with_an_id(client):
    """ids hold "_", a wildcard in LIKE: escaped, or the index would only see the first letters."""
    from sqlalchemy import text
    q = str(select(M.KV).where(M.KV.ns == "r78grant", M.KV.key.startswith("usr_riya:", autoescape=True)).compile(dialect=engine.dialect, compile_kwargs={"literal_binds": True})).replace("%%", "%")
    with engine.connect() as c:
        c.exec_driver_sql("SET LOCAL enable_seqscan = off"); c.exec_driver_sql("ALTER TABLE kv DROP CONSTRAINT kv_pkey")      # as below: hidden, and rolled back
        p = "\n".join(r[0] for r in c.execute(text("EXPLAIN " + q.replace(":", "\\:")))); c.rollback()
    assert "usr_riya:" in p and "~>=~" in p, p


def test_a_seat_on_a_plan(client):
    from app.plan_extras import seat_rows
    with SessionLocal() as db: db.add_all([M.KV(ns="plans", key="seats:kvt_a", value=["usr_riya", "u9"]), M.KV(ns="plans", key="seats:kvt_b", value=["u9"]), M.KV(ns="plans", key="kvt_other", value={"usr_riya": 1})]); db.commit()
    try:
        with SessionLocal() as db: assert list(db.scalars(seat_rows("usr_riya"))) == ["seats:kvt_a"] and list(db.scalars(seat_rows("usr_ri"))) == []
        with engine.connect() as c:      # on a few rows the planner may take the primary key: it is hidden here, in a transaction that is rolled back
            c.exec_driver_sql("SET LOCAL enable_seqscan = off"); c.exec_driver_sql("SET LOCAL enable_indexscan = off"); c.exec_driver_sql("ALTER TABLE kv DROP CONSTRAINT kv_pkey")
            q = seat_rows("u1").compile(dialect=engine.dialect); esc = q.escaped_bind_names or {}
            vals = {esc.get(k, k): json.dumps(v) if isinstance(v, list) else v for k, v in q.params.items()}
            p = "\n".join(r[0] for r in c.exec_driver_sql("EXPLAIN " + q.string, vals)); c.rollback()
            assert "ix_kv_plans_seats" in p, p
    finally:
        with SessionLocal() as db: db.query(M.KV).filter(M.KV.key.in_(("seats:kvt_a", "seats:kvt_b", "kvt_other"))).delete(); db.commit()


def test_bad_old_values_fail_neither_the_upgrade_nor_the_saving(client):
    """A date text or 1.5 as a time, characters a Postgres text can't hold, values of another shape."""
    import sqlalchemy as sa
    m = importlib.util.module_from_spec(s := importlib.util.spec_from_file_location("mig2", MIG)); s.loader.exec_module(m)
    bad = [{"user": "kvbad", "at": a, "m": t} for a in ("2026-01-01", 1.5, -3, None, "9" * 30, 7) for t in ("a\x00b", "\ud800", "\\u0000 typed", "\\\\\x00", "é")] + [[1], "x", 5]
    rows = [(ns, f"kvbad{i}", v) for ns in ("assistantConv", "plans", "enq", "premiere") for i, v in enumerate(bad)] + [("plans", "seats:kvbad", ["kvbad", "a\x00b"])]
    try:
        with SessionLocal() as db: db.execute(sa.text("INSERT INTO kv (ns, key, value) VALUES (:n, :k, CAST(:v AS JSON))"), [{"n": n, "k": k, "v": json.dumps(v)} for n, k, v in rows]); db.commit()      # as old rows are: past app/readable.py, with the indexes there
        with engine.connect() as c:                                                                              # building them on those rows
            for i, (_, what) in enumerate(m.INDEXES): c.exec_driver_sql(f"CREATE INDEX zz_bad{i} ON {what}")
            c.rollback()
        with SessionLocal() as db:
            assert len(db.scalars(select(M.KV).where(*kv_by("assistantConv", "user", "kvbad"))).all()) == 30        # none falls out of somebody's list
            ns, at = kv_ms_col("assistantConv", "at"); assert len(db.scalars(select(M.KV).where(ns, at < 8, M.KV.key.like("kvbad%"))).all()) == 5
            from app.plan_extras import seat_rows
            assert list(db.scalars(seat_rows("kvbad"))) == ["seats:kvbad"]
    finally:
        with SessionLocal() as db: db.execute(sa.delete(M.KV).where(M.KV.key.like("%kvbad%"))); db.commit()


@pytest.mark.parametrize("ns", M.KV_PREFIX)
def test_prefix_lists_use_their_small_index(client, ns):
    from sqlalchemy import text
    q = str(select(M.KV).where(M.KV.ns == ns, M.KV.key.startswith("usr_riya:", autoescape=True)).compile(dialect=engine.dialect, compile_kwargs={"literal_binds": True})).replace("%%", "%")
    with engine.connect() as c:      # a namespace with its own "by field" index too (leadinv, org_invite): on a few rows that one may win, so it is hidden here, rolled back after
        c.exec_driver_sql("SET LOCAL enable_seqscan = off")
        for (n, f) in M.KV_BY:
            if n == ns: c.exec_driver_sql(f"DROP INDEX IF EXISTS ix_kv_{n.lower()}_{f.lower()}")
        p = "\n".join(r[0] for r in c.execute(text("EXPLAIN " + q.replace(":", "\\:")))); c.rollback()
    assert "ix_kv_key_prefix" in p, p
