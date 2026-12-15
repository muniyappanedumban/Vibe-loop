"""Stamp card: OFF by default; only a customer who joined can get a stamp; day limit; full card is marked used; nothing about money."""
import pytest
from app import biz_stamps as S, models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "bizStampCard", True)
    monkeypatch.setattr("app.biz_tools.is_business", lambda db, uid: uid == "usr_riya")

def test_off_by_default(client, riya):
    assert BASE["features"]["bizStampCard"] is False
    for m, p, b in (("GET", "/me/stamp-card", None), ("PUT", "/me/stamp-card", {"on": True, "need": 5, "reward": "One free tea"}), ("POST", "/me/stamp-card/stamp", {"handle": "u1"}),
                    ("GET", "/stamp-cards/usr_riya", None), ("POST", "/stamp-cards/usr_riya/join", None), ("GET", "/me/stamps", None)):
        assert client.request(m, p, headers=riya, json=b).status_code == 404, p

def test_join_stamp_fill_and_use(client, riya, on, monkeypatch):
    c1 = login(client, "u1@demo.vibeloop.app")
    from sqlalchemy import select
    with SessionLocal() as db: u1 = db.scalar(select(M.User).where(M.User.email == "u1@demo.vibeloop.app")); h1, id1 = u1.handle, u1.id
    assert client.put("/me/stamp-card", headers=c1, json={"on": True, "need": 5, "reward": "x y z"}).status_code == 403           # not a business
    assert client.put("/me/stamp-card", headers=riya, json={"on": True, "need": 3, "reward": ""}).status_code == 422
    assert client.get("/stamp-cards/usr_riya", headers=c1).status_code == 404                                                    # no card yet
    r = client.put("/me/stamp-card", headers=riya, json={"on": True, "need": 3, "reward": "One free tea"}); assert r.status_code == 200 and r.json()["on"] is True
    assert client.post("/me/stamp-card/stamp", headers=riya, json={"handle": h1}).status_code == 404                              # never joined: no stamp, and the same answer as a wrong handle
    assert client.post("/me/stamp-card/stamp", headers=riya, json={"handle": "nobody_such"}).status_code == 404
    assert client.post("/stamp-cards/usr_riya/join", headers=riya).status_code == 404                                            # not one's own shop
    j = client.post("/stamp-cards/usr_riya/join", headers=c1).json(); assert j["joined"] and j["stamps"] == 0 and j["need"] == 3 and h1 in j["tell"]
    assert "@@" not in j["tell"]
    for n, said in ((1, h1), (2, h1.lstrip("@")), (3, h1.upper())): assert client.post("/me/stamp-card/stamp", headers=riya, json={"handle": said}).json()["stamps"] == n      # with @, without, in capitals
    assert client.post("/me/stamp-card/stamp", headers=riya, json={"handle": h1}).status_code == 409                              # full
    mine = client.get("/me/stamps", headers=c1).json()["items"]; assert len(mine) == 1 and mine[0]["full"] and mine[0]["reward"] == "One free tea" and "money" in client.get("/me/stamps", headers=c1).json()["note"]
    u = client.post("/me/stamp-card/used", headers=riya, json={"handle": h1}).json(); assert u["stamps"] == 0 and u["used"] == 1
    assert client.post("/me/stamp-card/used", headers=riya, json={"handle": h1}).status_code == 409
    assert client.post("/me/stamp-card/stamp", headers=riya, json={"handle": h1}).status_code == 429                              # three were given today already
    monkeypatch.setattr(S, "_day", lambda: "2099-01-01"); assert client.post("/me/stamp-card/stamp", headers=riya, json={"handle": h1}).json()["stamps"] == 1
    assert client.get("/me/stamp-card", headers=riya).json()["joined"] == 1
    monkeypatch.setitem(BASE["features"], "bizStampCard", False)
    gone = client.delete("/stamp-cards/usr_riya/join", headers=c1); assert gone.json() == {"joined": False}                                    # leaving works with the switch off
    with SessionLocal() as db: assert db.get(M.KV, ("bizstamp", f"usr_riya:{id1}")) is None

def test_erasure_and_export_know_the_namespace():
    from app import erase_extra as E, export_kv as X
    assert "bizstamp" in E.BY_PERSON and "bizstamp" in X.GIVEN

def test_a_company_id_finds_the_owners_card():
    """The shop's page knows its company id, not the owner's account id."""
    from app import models_ads as A
    with SessionLocal() as db:
        from sqlalchemy import select
        adv = db.scalar(select(A.Advertiser).where(A.Advertiser.status.not_in(("suspended", "rejected"))).limit(1))
        if adv: assert S.owner_of(db, adv.id) == adv.owner_id
        assert S.owner_of(db, "usr_riya") == "usr_riya" and S.owner_of(db, "nothing_here") == "nothing_here"
