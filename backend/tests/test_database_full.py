"""The database takes no more connections: people are told "busy, try again" (503), not an error page (500). Any other fault stays an error (vibeloop2, 26 Dec)."""
import psycopg, pytest
from sqlalchemy import exc, text
from app import db as D


@pytest.mark.parametrize("said,kind", [("FATAL:  sorry, too many clients already", exc.TimeoutError), ("FATAL:  remaining connection slots are reserved for roles", exc.TimeoutError),
                                       ("FATAL:  password authentication failed", exc.OperationalError)])
def test_a_full_database_counts_as_busy(said, kind, monkeypatch):
    def connect(*a, **k): raise psycopg.OperationalError(f"connection failed: {said}")
    e = D.make_engine("postgresql+psycopg://nobody@127.0.0.1:1/none"); monkeypatch.setattr(e.dialect, "connect", connect)
    with pytest.raises(kind):
        with e.connect() as c: c.execute(text("select 1"))


def test_the_page_says_busy(client, monkeypatch):
    from app.main import app
    def full(): raise exc.TimeoutError("the database takes no more connections"); yield
    monkeypatch.setitem(app.dependency_overrides, D.get_db, full)
    r = client.get("/app-config"); assert r.status_code == 503 and "try again" in r.json()["detail"]
