"""L281 invite attribution (features.inviteAttribution, OFF): one code each, a new person says once (first 7 days) which code brought them,
the inviter sees only a count, never who; taken back any time; one answer for every refusal; gone with the person on erasure."""
import pytest
from app import models as M
from app.db import SessionLocal
from app.config_resolver import BASE
from app.cache import cache
from tests.test_v2 import u

DAY = 86_400_000


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "inviteAttribution", True); cache.clear(); yield; cache.clear()


def _age(uid: str, days_old: float):
    with SessionLocal() as db: db.get(M.User, uid).created_at = M.now_ms() - int(days_old * DAY); db.commit()


def test_off(client, riya):
    assert client.get("/me/invite", headers=riya).status_code == 404
    assert client.post("/me/invited-by", headers=riya, json={"code": "ABCDEFGH"}).status_code == 404
    assert client.delete("/me/invited-by", headers=riya).status_code == 200      # taking it back always works


def test_count_only_and_taken_back(client, riya, on):
    a5, a6 = u(client, "u5"), u(client, "u6")
    _age("usr_riya", 300); _age("u5", 1); _age("u6", 2)
    mine = client.get("/me/invite", headers=riya).json(); code = mine["code"]
    assert mine["joined"] == 0 and mine["link"].endswith("/join?i=" + code) and client.get("/me/invite", headers=riya).json()["code"] == code
    assert client.post("/me/invited-by", headers=a5, json={"code": code.lower()}).json() == {"ok": True}
    assert client.post("/me/invited-by", headers=a5, json={"code": code}).status_code == 409        # once
    assert client.post("/me/invited-by", headers=a6, json={"code": code}).status_code == 200
    got = client.get("/me/invite", headers=riya).json(); assert got["joined"] == 2 and set(got) == {"code", "link", "joined"}      # a count, no names
    assert client.get("/me/invited-by", headers=a5).json()["said"] is True and "by" not in client.get("/me/invited-by", headers=a5).json()
    client.delete("/me/invited-by", headers=a5)
    assert client.get("/me/invite", headers=riya).json()["joined"] == 1 and client.get("/me/invited-by", headers=a5).json()["said"] is False
    new = client.post("/me/invite/new", headers=riya).json(); assert new["code"] != code and new["joined"] == 1      # old code stops, count stays
    assert client.post("/me/invited-by", headers=a5, json={"code": code}).status_code == 404


def test_refusals_look_the_same(client, riya, on):
    a5, a6 = u(client, "u5"), u(client, "u6")
    _age("usr_riya", 300); _age("u5", 10); _age("u6", 400)
    code = client.get("/me/invite", headers=riya).json()["code"]
    assert client.post("/me/invited-by", headers=a5, json={"code": code}).status_code == 409        # after the first 7 days
    _age("u5", 1)
    assert client.post("/me/invited-by", headers=a5, json={"code": "ZZZZZZZZ"}).json()["detail"] == "This invite code isn't valid"
    own = client.get("/me/invite", headers=a5).json()["code"]
    assert client.post("/me/invited-by", headers=a5, json={"code": own}).json()["detail"] == "This invite code isn't valid"      # not oneself
    assert client.post("/me/invited-by", headers=a6, json={"code": code}).status_code == 409        # an older account is past its 7 days
    _age("u6", 1); _age("usr_riya", 0.5)
    assert client.post("/me/invited-by", headers=a6, json={"code": code}).json()["detail"] == "This invite code isn't valid"   # a newer account can't have brought an older one


def test_erasure_and_export(client, riya, on):
    from app import erase_extra as E, export_kv as X
    assert {"invite_of", "invited_by"} <= set(E.BY_PERSON) and E.BY_OWNER["invite_code"] == "owner" and E.BY_OWNER["invited_by"] == "by"
    assert {"invite_of", "invited_by"} <= set(X.GIVEN) and any("invite_code" in v.split() for v in X.LEFT.values())
