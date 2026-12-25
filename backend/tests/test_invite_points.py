"""Idea 9: invite points (features.invitePoints, OFF). Points only, never cash; a use waits for an admin."""
import pytest
from app import invite_links as IL
from app.config_resolver import BASE
from app.cache import cache


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("inviteAttribution", "inviteRewards", "invitePoints"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear(); yield; cache.clear()


def test_off(client, riya):
    assert client.get("/me/invite/points", headers=riya).status_code == 404
    assert client.post("/me/invite/points/use", headers=riya, json={"what": "adCredit"}).status_code == 404


def test_points_use_and_admin(client, riya, admin, on, monkeypatch):
    monkeypatch.setattr(IL, "real_friends", lambda db, uid: 6)
    assert client.get("/me/invite", headers=riya).status_code == 200
    r = client.get("/me/invite/points", headers=riya).json()
    assert r["points"] == 60 and r["left"] == 60 and {x["id"] for x in r["uses"]} == {"adCredit", "partyExtra"}
    assert client.post("/me/invite/points/use", headers=riya, json={"what": "cash"}).status_code == 422
    r = client.post("/me/invite/points/use", headers=riya, json={"what": "adCredit"}).json(); assert r["left"] == 10
    assert client.post("/me/invite/points/use", headers=riya, json={"what": "partyExtra"}).status_code == 409
    assert client.get("/admin/invite-points/asks", headers=riya).status_code == 403
    items = client.get("/admin/invite-points/asks", headers=admin).json()["items"]; assert items[0]["what"] == "adCredit"
    assert client.post(f"/admin/invite-points/asks/{items[0]['key'].replace(':', '/')}", headers=admin, json={"done": True}).json()["ok"]
    x = items[0]; assert x["label"] == IL.USES["adCredit"][0] and x["handle"] and not x.get("done")            # the panel shows who asked and for what, in words
    from app import models as M
    from app.db import SessionLocal
    with SessionLocal() as db: db.merge(M.KV(ns=IL.ASK, key="usr_riya:1", value={"who": "usr_riya", "what": "partyExtra", "at": 1})); db.commit()
    items = client.get("/admin/invite-points/asks", headers=admin).json()["items"]
    assert [bool(i.get("done")) for i in items] == [False, True] and items[0]["key"] == "usr_riya:1"           # what is still open comes first, also when it is older


def test_district_board_counts_only_districts(client, riya, monkeypatch):
    """NP 58: districts ranked by real joins this month; never people; under 5 not shown."""
    from app import models as M, promotions
    from app.db import SessionLocal
    from app.geo_india import GeoDistrict
    assert client.get("/invites/districts", headers=riya).status_code == 404
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "districtInvites", True); cache.clear()
    with SessionLocal() as db:
        db.merge(GeoDistrict(id="TN:dharmapuri", state_code="TN", name="Dharmapuri")); db.merge(GeoDistrict(id="KA:mysuru", state_code="KA", name="Mysuru"))
        users = db.scalars(__import__("sqlalchemy").select(M.User).where(M.User.id != "usr_riya").limit(8)).all()
        for i, x in enumerate(users): db.merge(M.KV(ns="invited_by", key=x.id, value={"by": "usr_riya", "at": M.now_ms()}))
        db.commit(); ids = [x.id for x in users]
    where = {i: ("TN:dharmapuri" if n < 6 else "KA:mysuru") for n, i in enumerate(ids)}; where["usr_riya"] = "TN:dharmapuri"
    monkeypatch.setattr(promotions, "district_of", lambda p: where.get(p.id, ""))
    r = client.get("/invites/districts", headers=riya).json()
    assert [(x["name"], x["joined"]) for x in r["items"]] == [("Dharmapuri", 5)] and r["mine"]["rank"] == 1      # 6 → 5; Mysuru has 2: not shown
    assert client.get("/invites/districts?state=KA", headers=riya).json()["items"] == []
    assert "usr_" not in str(r)
