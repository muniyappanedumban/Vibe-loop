"""Server side of the multi-account switch: other users' live sessions on the same app device id."""
from tests.conftest import seed
import uuid


def _login(client, email, did):
    return client.post("/auth/login", json={"email": email, "password": seed.DEMO_PASSWORD}, headers={"x-device-id": did})


def test_multi_account_switch_and_cap(client, admin):
    did = "dev-" + uuid.uuid4().hex[:12]
    assert _login(client, "riya@vibeloop.app", did).status_code == 200
    assert _login(client, "riya@vibeloop.app", did).status_code == 200   # same user again: fine
    assert client.put("/admin/config/base", headers=admin, json={"features": {"multiAccount": False}}).status_code in (200, 201)
    try:
        r = _login(client, "admin@vibeloop.app", did)
        assert r.status_code == 409 and "switched off" in r.json()["detail"]
        assert _login(client, "admin@vibeloop.app", "dev-" + uuid.uuid4().hex[:12]).status_code == 200  # other device
    finally:
        client.put("/admin/config/base", headers=admin, json={"features": {"multiAccount": True}})
    assert _login(client, "admin@vibeloop.app", did).status_code == 200  # back on: 2 of 5
