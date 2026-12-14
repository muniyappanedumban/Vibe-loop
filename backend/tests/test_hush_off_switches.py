"""Vibe Lock and View once are refused on the server and hidden in the app while their switches are OFF."""
from tests.conftest import login


def _conv(client, riya):
    for m in ("u1", "u3", "u4", "u5", "u6", "u7"):
        r = client.post("/conv", headers=riya, json={"members": [m]})
        if r.status_code == 200: return r.json()["id"]
    raise AssertionError("no conv")


def _set(client, admin, key, on):
    assert client.put("/admin/config/base", headers=admin, json={"features": {key: on}}).status_code == 200


def test_vibe_lock_refused_while_chat_lock_is_off(client, riya, admin):
    _set(client, admin, "chatLock", False)
    cid = _conv(client, riya)
    r = client.patch(f"/conv/{cid}", headers=riya, json={"locked": True})
    assert r.status_code == 403 and "Vibe Lock" in r.text
    _set(client, admin, "chatLock", True)
    assert client.patch(f"/conv/{cid}", headers=riya, json={"locked": True}).status_code == 200


def test_plain_view_once_refused_while_view_once_is_off(client, riya, admin):
    _set(client, admin, "viewOnce", False)
    cid = _conv(client, riya)
    r = client.post(f"/conv/{cid}/messages", headers=riya, json={"text": "once", "viewOnce": True, "viewLimit": 1})
    assert r.status_code == 403
    _set(client, admin, "viewOnce", True)
    assert client.post(f"/conv/{cid}/messages", headers=riya, json={"text": "once", "viewOnce": True, "viewLimit": 1}).status_code == 200
