"""LOAD-1: a DB pool timeout is answered with 503 (no Retry-After: the app would show its maintenance page), not a 500 after 30 s."""
from sqlalchemy.exc import TimeoutError as PoolTimeout


def test_pool_timeout_sheds_with_503(client, riya, monkeypatch):
    from app import main
    def busy(*a, **k): raise PoolTimeout("QueuePool limit reached")
    monkeypatch.setattr(main, "user_admin_json", busy)
    r = client.get("/me", headers=riya)
    assert r.status_code == 503 and "retry-after" not in r.headers and "try again" in r.json()["detail"]

def test_pool_timeout_default_is_short():
    from app.config import POOL_TIMEOUT
    assert POOL_TIMEOUT <= 5
