"""R23 server half (vibeloop2), to vibeloop4's design (.coord/R23_GROUP_MEDIA_E2EE_DESIGN_vibeloop4.md; media stays scannable, R42-v4):
(a) leaving or being removed from a group shows a device-list change to everyone in it, so their apps start a new group session;
(b) the key endpoints have their own rate limits;
(c) with features.groupMediaLinks ON, a group's files open only for current members: by a 5-minute link bound to the member, never by a member-less one."""
import re
import pytest
from sqlalchemy import select
from app import models as M, ratelimit
from app.config_resolver import BASE
from app.db import SessionLocal
from app.routes_sealed import SealedDeviceChange
from tests.test_v6 import u, upload_png


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)   # BASE changes below are seen at once


def _on(monkeypatch, key):
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], key, True); cache.clear()


def _id(client, h): return client.get("/me", headers=h).json()["id"]


def _group(client, riya, *hs):
    r = client.post("/conv", headers=riya, json={"members": [_id(client, h) for h in hs], "group": True, "title": "r23"}); assert r.status_code in (200, 201), r.text
    return r.json()["id"]


def _changes():
    with SessionLocal() as db: return [x for x in db.scalars(select(SealedDeviceChange.user_id).order_by(SealedDeviceChange.id))]


def test_a_removal_is_a_device_list_change_for_everyone_in_the_group(client, riya, monkeypatch):
    a, b = u(client, "u1"), u(client, "u2"); cid = _group(client, riya, a, b); rid, aid, bid = _id(client, riya), _id(client, a), _id(client, b)
    n0 = len(_changes())
    assert client.delete(f"/conv/{cid}/members/{bid}", headers=riya).status_code == 200
    assert len(_changes()) == n0, "features.sealed OFF: nothing written"
    _on(monkeypatch, "sealed")
    c2 = _group(client, riya, a, b); n1 = len(_changes())
    assert client.delete(f"/conv/{c2}/members/{bid}", headers=riya).status_code == 200
    assert set(_changes()[n1:]) == {rid, aid, bid}                      # those who stay, and the one removed
    n2 = len(_changes()); assert client.post(f"/conv/{c2}/leave", headers=a).status_code == 200
    assert set(_changes()[n2:]) == {rid, aid}, (_changes()[n2:], rid, aid)                           # a member who leaves: the same


def test_key_endpoints_have_their_own_buckets(client, riya, monkeypatch):
    _on(monkeypatch, "sealed")
    for b in ("sealed_keys", "sealed_query", "sealed_claim", "sealed_send"): assert b in ratelimit.WRITE_LIMITS
    ratelimit.limiter.reset(); monkeypatch.setitem(ratelimit.WRITE_LIMITS, "sealed_query", (2, 100, 600))
    codes = [client.post("/e2ee/keys/query", headers=riya, json={"device_keys": {}}).status_code for _ in range(3)]
    assert codes[-1] == 429 and codes[0] != 429, codes
    ratelimit.limiter.reset()


def test_group_files_open_only_for_current_members(client, riya, monkeypatch):
    a, b = u(client, "u1"), u(client, "u2"); cid = _group(client, riya, a, b); bid = _id(client, b)
    img = upload_png(client, riya)
    m = client.post(f"/conv/{cid}/messages", headers=riya, json={"attachment": {"url": img}}); assert m.status_code == 200, m.text
    old = client.get(f"/conv/{cid}/messages", headers=b).json()[-1]["attachment"]["url"]
    assert "sig=" in old and "gsig=" not in old and client.get(old).status_code == 200     # OFF: today's links
    _on(monkeypatch, "groupMediaLinks")
    mine = client.get(f"/conv/{cid}/messages", headers=b).json()[-1]["attachment"]["url"]
    assert "gsig=" in mine and f"gv={bid}" in mine and client.get(mine).status_code == 200
    assert client.get(old).status_code == 404, old
    forged = re.sub(r"gv=[^&]+", f"gv={_id(client, a)}", mine); assert client.get(forged).status_code == 404    # bound to the member it was made for
    assert client.get(img, headers=b).status_code == 200                                   # the app's own signed-in read still works
    assert client.delete(f"/conv/{cid}/members/{bid}", headers=riya).status_code == 200
    assert client.get(mine).status_code == 404 and client.get(img, headers=b).status_code == 404, "removed: old and new links stop"
    assert [x for x in client.get(f"/conv/{cid}/messages", headers=riya).json() if x["attachment"]][-1]["attachment"]["url"].count("gsig=") == 1   # members still get theirs
    from app.media_links import plain
    assert plain(mine) == img.split("?")[0]                                                  # sent back by an app: the plain link is kept


def test_sealed_in_a_group_needs_its_own_switch(client, riya, monkeypatch):
    """R23 (vibeloop4): features.sealedGroups (OFF) on top of features.sealed; a 1:1 sealed message needs only sealed."""
    from app.config_resolver import BASE as B
    assert B["features"]["sealedGroups"] is False
    a, b = u(client, "u1"), u(client, "u2"); cid = _group(client, riya, a, b)
    body = {"sealed": {"algorithm": "m.megolm.v1.aes-sha2", "ciphertext": "x" * 32, "session_id": "s" * 12}}
    _on(monkeypatch, "sealed")
    r = client.post(f"/conv/{cid}/messages", headers=riya, json=body); assert r.status_code == 403 and "groups" in r.text, r.text
    assert client.post("/conv/cv_u1/messages", headers=riya, json=body).status_code == 200      # 1:1: sealed alone is enough
    _on(monkeypatch, "sealedGroups")
    assert client.post(f"/conv/{cid}/messages", headers=riya, json=body).status_code == 200
