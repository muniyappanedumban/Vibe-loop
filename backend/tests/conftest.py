import os
os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://localhost/vibeloop_test")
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
    seed.run(reset=True); limiter.reset(); cache.clear()
    return TestClient(app)

def login(c, email):
    r = c.post("/auth/login", json={"email": email, "password": seed.DEMO_PASSWORD}); assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}
@pytest.fixture()
def riya(client): return login(client, "riya@vibeloop.app")
@pytest.fixture()
def admin(client): return login(client, "admin@vibeloop.app")
