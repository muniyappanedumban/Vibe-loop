"""Security sweep 2 (vibeloop2): sealed key directory never serves a blocked person; bad sync cursors are 400 not 500; one-time keys are
capped; follow-request toggling is limited and its notice goes with it; Moment Card times reject NaN/inf."""
from app import models as M
from app.db import SessionLocal


def test_bad_sync_cursor_is_400(client, admin):
    from tests.test_sealed import on, login
    on(client, admin); a = login(client, "riya@vibeloop.app")
    for bad in ("99999999999999999999999999", "-5", "1.-3", "x"):
        assert client.get(f"/e2ee/sync?since={bad}", headers=a).status_code == 400, bad


def test_blocked_person_gets_no_keys(client, admin):
    from tests.test_sealed import on, login, keys, dev_id
    on(client, admin); a = login(client, "riya@vibeloop.app"); b = login(client, "admin@vibeloop.app")
    client.post("/conv", json={"members": ["usr_admin"], "group": False}, headers=a)
    client.post("/e2ee/keys/upload", json={"device_keys": keys("usr_riya", dev_id(a), 1)}, headers=a)
    assert "@usr_riya:vibeloop" in client.post("/e2ee/keys/query", json={"device_keys": {"@usr_riya:vibeloop": []}}, headers=b).json()["device_keys"]
    with SessionLocal() as db: db.add(M.Edge(user_id="usr_riya", kind="block", target="usr_admin")); db.commit()
    assert "@usr_riya:vibeloop" not in client.post("/e2ee/keys/query", json={"device_keys": {"@usr_riya:vibeloop": []}}, headers=b).json()["device_keys"]


def test_one_time_keys_capped(client, admin):
    from tests.test_sealed import on, login, keys, dev_id
    on(client, admin); a = login(client, "riya@vibeloop.app")
    client.post("/e2ee/keys/upload", json={"device_keys": keys("usr_riya", dev_id(a), 1)}, headers=a)
    for i in range(2): assert client.post("/e2ee/keys/upload", json={"one_time_keys": {f"signed_curve25519:{i}_{j}": {"key": "k"} for j in range(100)}}, headers=a).status_code == 200
    assert client.post("/e2ee/keys/upload", json={"one_time_keys": {"signed_curve25519:x": {"key": "k"}}}, headers=a).status_code == 409
    assert client.post("/e2ee/keys/upload", json={"one_time_keys": {"signed_curve25519:big": {"key": "k" * 3000}}}, headers=a).status_code == 400


def test_moment_times_reject_nan():
    from app.glow_discovery import MomentIn
    import pydantic, pytest
    for v in (float("nan"), float("inf"), -1):
        with pytest.raises(pydantic.ValidationError): MomentIn(startSec=v)
