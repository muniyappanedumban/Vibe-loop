"""Every table that points at a person is classified; an export holds nothing of the other person's."""
from app import export_tables as X
from app import models as M
from app import routes_trust as T
from app.db import Base, SessionLocal


def _tables(): return {t for t, _ in T._user_fk_columns() if t != "users" and t not in T.EXPORT_SKIP_TABLES}


def test_every_table_is_classified_once():
    assert sorted(_tables() - X.classified()) == [], "classify new tables in app/export_tables.py"
    assert sorted(X.classified() - _tables()) == []
    assert not X.OWN & set(X.TWO) and not X.OWN & X.STAFF and not set(X.TWO) & X.STAFF and set(X.DROP) <= X.OWN


def test_the_lists_name_real_columns():
    fk = {}
    for t, c in T._user_fk_columns(): fk.setdefault(t, set()).add(c)
    for t, sides in X.TWO.items():
        assert set(sides) <= fk[t], t
        for cols in sides.values(): assert set(cols) <= set(Base.metadata.tables[t].columns.keys()), t
    for t in X.OWN: assert len(fk[t]) == 1, f"{t} points at two people: not OWN"


def test_no_side_gets_the_others_id_unless_they_chose_them():
    chosen = {("follow_requests", "to_id"), ("friend_requests", "to_id"), ("friends", "friend_id"), ("mood_mutes", "muted_id"), ("orbit_shares", "viewer_id")}
    fk = set(T._user_fk_columns())
    assert {(t, c) for t, s in X.TWO.items() for cols in s.values() for c in cols if (t, c) in fk} == chosen


def test_every_two_person_row_keeps_the_other_side_out():
    """Words and ids of one side never reach the other side's export, for every table and side, with real rows."""
    from sqlalchemy import Boolean, Integer, BigInteger, Float, JSON, text
    left = []
    for t, sides in X.TWO.items():
        tab = Base.metadata.tables[t]; fk = [c for n, c in T._user_fk_columns() if n == t]
        db = SessionLocal()
        try:
            row = {}
            for i, c in enumerate(tab.c):
                if c.name in fk: row[c.name] = f"u{3 + fk.index(c.name)}"
                elif c.primary_key: row[c.name] = 987650 + i if isinstance(c.type, (Integer, BigInteger)) else "x-row"
                elif isinstance(c.type, Boolean): row[c.name] = False
                elif isinstance(c.type, (Integer, BigInteger, Float)): row[c.name] = 1
                elif isinstance(c.type, JSON): row[c.name] = []
                else: row[c.name] = f"w-{c.name}"[: getattr(c.type, "length", None) or 30]
            db.execute(text("SET LOCAL session_replication_role = replica")); db.execute(tab.delete()); db.execute(tab.insert().values(**row))
            for side in fk:
                out, _ = T.export_other_tables(db, row[side]); got = out.get(t, [])
                allowed = sides.get(side, [])
                assert (not got) if not allowed else all(set(g) <= set(allowed) for g in got), (t, side, got)
        except AssertionError: raise
        except Exception as e: left.append(f"{t}: {type(e).__name__} {str(e)[:120]}")
        finally: db.rollback(); db.close()
    assert left == []


def test_an_unclassified_table_is_left_out_and_named(monkeypatch):
    monkeypatch.setattr(X, "OWN", X.OWN - {"drafts"})
    with SessionLocal() as db: out, missing = T.export_other_tables(db, "u4")
    assert "drafts" in missing and "drafts" not in out


def test_staff_export_has_no_other_data_without_a_request(client, admin):
    with SessionLocal() as db:
        db.query(M.PrivacyRequest).filter_by(user_id="u4").delete(); db.commit()
    d = client.get("/admin/privacy/users/u4/export?reason=Access request 12", headers=admin).json()
    assert d["otherData"] == {} and d["chatsNote"]
