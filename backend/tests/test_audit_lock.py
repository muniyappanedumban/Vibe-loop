"""ENT-01: audit_log can't be changed or removed, even with direct SQL."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from app.db import SessionLocal


@pytest.mark.parametrize("sql", ["UPDATE audit_log SET detail = 'x'", "DELETE FROM audit_log", "TRUNCATE audit_log"])
def test_audit_log_is_append_only(client, admin, sql):
    db = SessionLocal()
    n = db.execute(text("SELECT count(*) FROM audit_log")).scalar(); assert n >= 1
    with pytest.raises(DBAPIError, match="append-only"): db.execute(text(sql))
    db.rollback()
    db.execute(text("INSERT INTO audit_log (at, actor, action, detail) VALUES (1, 't', 'test.insert', '')")); db.commit()  # inserts still work
    assert db.execute(text("SELECT count(*) FROM audit_log")).scalar() == n + 1
    db.close()
