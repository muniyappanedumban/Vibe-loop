"""R164 L1181 Friend Code (features.friendCode, OFF): made by me, used once within 24 h, taken back any time; one answer for every refusal."""
import pytest
from app import models as M
from app.db import SessionLocal
from app.config_resolver import BASE
from app.cache import cache
from tests.test_v2 import u


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "friendCode", True); cache.clear(); yield; cache.clear()


def test_off(client, riya):
    assert client.post("/me/friend-code", headers=riya).status_code == 404


def test_once_and_taken_back(client, riya, on):
    a5, a6 = u(client, "u5"), u(client, "u6")
    with SessionLocal() as db: assert not db.get(M.Friend, ("usr_riya", "u5"))
    assert client.get("/me/friend-code", headers=riya).json() == {"active": False, "until": None}
    code = client.post("/me/friend-code", headers=riya).json()["code"]
    assert client.get("/me/friend-code", headers=riya).json()["active"] is True
    assert client.post("/friend-code/use", headers=riya, json={"code": code}).status_code == 404      # not oneself
    r = client.post("/friend-code/use", headers=a5, json={"code": code.lower()}); assert r.status_code == 200 and r.json()["friend"]["id"] == "usr_riya"
    with SessionLocal() as db: assert db.get(M.Friend, ("usr_riya", "u5")) and db.get(M.Friend, ("u5", "usr_riya"))
    assert client.post("/friend-code/use", headers=a6, json={"code": code}).status_code == 404       # used once
    c2 = client.post("/me/friend-code", headers=riya).json()["code"]; client.delete("/me/friend-code", headers=riya)
    assert client.post("/friend-code/use", headers=a6, json={"code": c2}).status_code == 404         # taken back
    c3 = client.post("/me/friend-code", headers=riya).json()["code"]
    with SessionLocal() as db:
        from app.friend_codes import NS, _h
        k = db.get(M.KV, (NS, _h(c3))); k.value = {**k.value, "until": 1}; db.commit()
    assert client.post("/friend-code/use", headers=a6, json={"code": c3}).status_code == 404         # expired


def test_not_with_a_minor(client, riya, on):
    from app.routes_trust import is_teen
    import app.friend_codes as FC
    code = client.post("/me/friend-code", headers=riya).json()["code"]
    real = FC.__dict__.get("is_teen")
    import app.routes_trust as RT
    keep = RT.is_teen; RT.is_teen = lambda x: getattr(x, "id", "") == "usr_riya"
    try: assert client.post("/friend-code/use", headers=u(client, "u5"), json={"code": code}).status_code == 404
    finally: RT.is_teen = keep
