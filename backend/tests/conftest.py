import os
# The tests drop and recreate every table, so the database is never guessed: a default once reached a shared Postgres (29 Nov 2026).
if not os.environ.get("DATABASE_URL", "").strip():
    if os.environ.get("VIBELOOP_TEST_DB_DEFAULT") != "wipe-localhost-vibeloop_test":
        raise SystemExit("Tests not started: set DATABASE_URL to your own throwaway database (its tables are dropped). "
                         "To use localhost/vibeloop_test on purpose: VIBELOOP_TEST_DB_DEFAULT=wipe-localhost-vibeloop_test")
    os.environ["DATABASE_URL"] = "postgresql+psycopg://localhost/vibeloop_test"
os.environ.setdefault("SANDBOX_MONEY", "0")  # tests exercise the real "not configured" paths; sandbox tests switch it on explicitly
# Parallel runs (pytest -n N): every xdist worker gets its own database (<name>_gw0, _gw1, …) so the per-test
# drop/create/seed in the `client` fixture never races another worker. Created on first use; tables come from create_all.
if os.environ.get("PYTEST_XDIST_WORKER"):
    from sqlalchemy.engine import make_url
    _u = make_url(os.environ["DATABASE_URL"]); _name = f"{_u.database}_{os.environ['PYTEST_XDIST_WORKER']}"
    import psycopg
    with psycopg.connect(_u.set(drivername="postgresql", database="postgres").render_as_string(hide_password=False), autocommit=True) as _c:
        if not _c.execute("select 1 from pg_database where datname = %s", (_name,)).fetchone():
            _c.execute(f'create database "{_name}"')
    os.environ["DATABASE_URL"] = _u.set(database=_name).render_as_string(hide_password=False)
import pytest
from fastapi.testclient import TestClient
from app import seed
from app.main import app

@pytest.fixture()
def client():
    from app.ratelimit import limiter
    from app.cache import cache
    _join_background_scans()
    seed.run(reset=True); limiter.reset(); cache.clear()
    return TestClient(app)

def _join_background_scans(timeout: float = 30.0):
    """FLAKE-1: an upload in the previous test may have started routes_trust._scan_async (daemon thread, sleeps 0.5 s
    then writes media_files/spam flags). If it is still running, its open transaction holds row locks and the next
    seed.run(reset=True) DROP TABLE waits until statement_timeout. Wait for those threads to finish first."""
    import threading
    for t in threading.enumerate():
        if t is not threading.current_thread() and "_scan_async" in t.name: t.join(timeout)

def login(c, email):
    r = c.post("/auth/login", json={"email": email, "password": seed.DEMO_PASSWORD}); assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}
@pytest.fixture()
def riya(client): return login(client, "riya@vibeloop.app")
@pytest.fixture()
def admin(client): return login(client, "admin@vibeloop.app")


def plans_on(c, admin):
    """The seeded demo plans (₹99 Backstage, ₹299 Creator Pro) start OFF — sandbox items until an admin turns them on
    (pricing audit P-03). Tests that sell plans switch them on through the real admin endpoint."""
    ps = c.get("/admin/money/plans", headers=admin).json()
    r = c.put("/admin/money/plans", headers=admin, json=[{**{k: p[k] for k in ("id", "name", "perks", "period", "prices", "sort")}, "active": True} for p in ps])
    assert r.status_code == 200, r.text
