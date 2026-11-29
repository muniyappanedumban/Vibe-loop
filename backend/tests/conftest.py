import os
import pytest
from tests.db_guard import apply as _guard
if _refused := _guard(os.environ): pytest.exit(_refused, returncode=4)   # before the app is imported or anything connects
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
    if r.status_code == 202: plan_approved(c, r)   # turning a plan on needs a second person
    else: assert r.status_code == 200, r.text


def plan_approved(c, r):
    """Someone else approves the plan change `r` asked for; u5 is borrowed for it and gets their own role back."""
    from app import models as M
    from app.db import SessionLocal
    from tests.test_price_book import second
    with SessionLocal() as db: was = db.get(M.User, "u5").role
    try: return second(c, r)
    finally:
        with SessionLocal() as db: db.get(M.User, "u5").role = was; db.commit()
