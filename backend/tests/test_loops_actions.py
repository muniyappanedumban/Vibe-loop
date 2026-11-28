"""Loop owner actions no screen calls yet (EM-23-010): invite code, clone, withdraw (lock). Owner only."""
import pytest
from fastapi.testclient import TestClient


def _loop(client, riya, title="Actions loop"):
    return client.post("/loops", headers=riya, json={"title": title, "template": "Comedy short", "sizeLimit": 20, "minScore": 60,
                                                    "draft": {"title": "Cut 1", "caption": "first"}}).json()


def test_invite_clone_withdraw_owner_only(client, riya, admin):
    l = _loop(client, riya)
    other = admin
    assert client.post(f"/loops/{l['id']}/invite", headers=other).status_code == 404
    inv = client.post(f"/loops/{l['id']}/invite", headers=riya).json()
    assert len(inv["code"]) == 8 and inv["used"] is False and inv["expiresAt"] > 0
    c = client.post(f"/loops/{l['id']}/clone", headers=riya).json()
    assert c["id"] != l["id"] and c["title"].endswith("(clone)")
    assert client.post(f"/loops/{l['id']}/withdraw", headers=other).status_code == 404
    assert client.post(f"/loops/{l['id']}/withdraw", headers=riya).json()["status"] == "locked"


@pytest.mark.xfail(strict=True, reason="known bug: clone takes an unvalidated client id -> 500 on clash; fix pending in main.py (held by dendo-80 #249)")
def test_clone_with_someone_elses_id_is_refused_not_500(riya, admin):
    """A client-chosen clone id that already exists (anyone's loop) must be refused cleanly, never crash."""
    from app.main import app
    c = TestClient(app, raise_server_exceptions=False)
    l = _loop(c, riya, "Clone id clash")
    r = c.post(f"/loops/{l['id']}/clone", headers=riya, json={"id": l["id"]})
    assert r.status_code in (400, 409), r.status_code
    r2 = c.post(f"/loops/{l['id']}/clone", headers=riya, json={"id": "x" * 300})
    assert r2.status_code in (400, 422), r2.status_code
