"""R164 L1286 Guest Window (features.guestWindow, OFF): an admin lets somebody into a group for a while; at the end the group is gone for them."""
import pytest
from app import models as M
from app.db import SessionLocal
from app.config_resolver import BASE
from app.cache import cache
from tests.conftest import login


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "guestWindow", True); cache.clear(); yield; cache.clear()


def group(client, h): return client.post("/conv", headers=h, json={"members": ["u2", "u3"], "title": "Crew"}).json()["id"]


def test_off(client, riya):
    assert client.post(f"/conv/{group(client, riya)}/guests", headers=riya, json={"uid": "u4", "minutes": 60}).status_code == 404


def test_in_for_a_while_then_out(client, riya, on):
    cid = group(client, riya); g = login(client, "u4@demo.vibeloop.app")
    assert client.post(f"/conv/{cid}/guests", headers=login(client, "u2@demo.vibeloop.app"), json={"uid": "u4", "minutes": 60}).status_code == 403   # admins only
    r = client.post(f"/conv/{cid}/guests", headers=riya, json={"uid": "u4", "minutes": 60}); assert r.status_code == 200, r.text
    assert client.get(f"/conv/{cid}/messages", headers=g).status_code == 200
    with SessionLocal() as db:
        c = db.get(M.Conv, cid); st = {k: dict(v) for k, v in c.state.items()}; st["u4"]["guestUntil"] = 1; c.state = st; db.commit()
    assert client.get(f"/conv/{cid}/messages", headers=g).status_code == 404
    with SessionLocal() as db: assert "u4" not in db.get(M.Conv, cid).members
