from conftest import login
from app.config_resolver import BASE


def test_off_by_default(client, riya):
    assert client.get("/towns/regional?state=TN", headers=riya).status_code == 403


def test_regional_hoods(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "regionalCommunities", True)
    t = client.post("/towns", headers=riya, json={"name": "Dharmapuri Makers"}).json()
    closed = client.post("/towns", headers=riya, json={"name": "Secret Salem", "open": False}).json()
    other = login(client, "u4@demo.vibeloop.app")
    assert client.put(f"/towns/{t['id']}/region", headers=other, json={"state": "TN"}).status_code == 403  # not an admin
    assert client.put(f"/towns/{t['id']}/region", headers=riya, json={"state": "XX"}).status_code == 400
    assert client.put(f"/towns/{t['id']}/region", headers=riya, json={"state": "tn", "district": "Dharmapuri"}).json() == {"state": "TN", "district": "Dharmapuri"}
    client.put(f"/towns/{closed['id']}/region", headers=riya, json={"state": "TN"})
    seen = client.get("/towns/regional?state=TN", headers=other).json()
    assert [x["id"] for x in seen["towns"]] == [t["id"]]                    # closed Hood stays hidden from non-members
    assert {x["id"] for x in client.get("/towns/regional?state=TN", headers=riya).json()["towns"]} == {t["id"], closed["id"]}
    assert client.get("/towns/regional?state=TN&district=salem", headers=other).json()["towns"] == []
    assert client.get("/towns/regional?state=KA", headers=other).json()["towns"] == []
    assert client.delete(f"/towns/{t['id']}/region", headers=riya).json()["ok"]
    assert client.get("/towns/regional?state=TN", headers=other).json()["towns"] == []


def test_defaults_to_my_saved_state(client, riya, monkeypatch):
    """No ?state=: the state saved by the real profile route is used, as RegionalHoods opens the screen."""
    monkeypatch.setitem(BASE["features"], "regionalCommunities", True)
    me = login(client, "u4@demo.vibeloop.app")
    t = client.post("/towns", headers=riya, json={"name": "Mysuru Makers"}).json()
    assert client.put(f"/towns/{t['id']}/region", headers=riya, json={"state": "KA"}).status_code == 200
    assert client.patch("/me/profile", headers=me, json={"state": "KA"}).status_code == 200
    r = client.get("/towns/regional", headers=me).json()
    assert r["state"] == "KA" and t["id"] in [x["id"] for x in r["towns"]]
    assert client.patch("/me/profile", headers=me, json={"state": ""}).status_code == 200
    assert client.get("/towns/regional", headers=me).json() == {"state": None, "towns": []}


def test_closed_hoods_do_not_use_up_the_limit(client, riya, monkeypatch):
    """100 older closed Hoods in a state must not hide an open one behind the row limit."""
    from app.db import SessionLocal
    from app import models as M
    from app.kvutil import kv_put
    monkeypatch.setitem(BASE["features"], "regionalCommunities", True)
    t = client.post("/towns", headers=riya, json={"name": "Panaji Makers"}).json()
    client.put(f"/towns/{t['id']}/region", headers=riya, json={"state": "GA"})
    with SessionLocal() as db:
        owner = db.get(M.Town, t["id"]).owner_id
        for i in range(100):
            c = M.Town(name=f"Closed {i}", open=False, owner_id=owner, at=1 + i); db.add(c); db.flush()
            kv_put(db, "town_region", c.id, {"state": "GA"})
        db.commit()
    other = login(client, "u4@demo.vibeloop.app")
    assert [x["id"] for x in client.get("/towns/regional?state=GA", headers=other).json()["towns"]] == [t["id"]]


def test_telangana_and_odisha_match_under_either_code(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "regionalCommunities", True)
    me = login(client, "u4@demo.vibeloop.app")
    for a, b in (("TS", "TG"), ("OR", "OD")):
        t = client.post("/towns", headers=riya, json={"name": f"{b} Makers"}).json()
        assert client.put(f"/towns/{t['id']}/region", headers=riya, json={"state": a}).json()["state"] == b
        for code in (a, b):
            assert t["id"] in [x["id"] for x in client.get(f"/towns/regional?state={code}", headers=me).json()["towns"]]
        assert client.patch("/me/profile", headers=me, json={"state": a}).status_code == 200
        assert t["id"] in [x["id"] for x in client.get("/towns/regional", headers=me).json()["towns"]]
        assert client.delete(f"/towns/{t['id']}/region", headers=riya).status_code == 200
    assert client.patch("/me/profile", headers=me, json={"state": ""}).status_code == 200
