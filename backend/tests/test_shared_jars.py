"""My Day, savings jar with a friend (owner 16 Dec, part 5): OFF; nothing shown before the yes; own amounts only; a block closes it; leaving always works; no money moves."""
import pytest
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
ON = ("myDay", "myDayJars", "jarTogether")

@pytest.fixture
def free(monkeypatch):
    from app import my_day as MD
    for k in ON: monkeypatch.setitem(BASE["features"], k, True)
    monkeypatch.setattr(MD, "old_enough", lambda u, a: True)

def _friend(client, h, me):
    from tests.conftest import login
    f = next(x for x in client.get("/friends", headers=h).json()["friends"] if x["id"] == "u1"); return f["id"], login(client, "u1@demo.vibeloop.app")

def test_off_by_default(client, riya):
    from app import feature_registry as FR
    from app.feature_center import switch_lines
    for k in ("jarTogether", "myDayJars", "myDayRings", "myDayGarden", "myDayRoutines", "myDayFriend", "myDayTimer", "myDayHead", "myDayEnergy", "myDayBrief"): assert BASE["features"][k] is False and k in FR.META and switch_lines()[k]["line"]
    assert client.get("/me/jars", headers=riya).status_code == 404 and client.post("/me/jars", headers=riya, json={"name": "a", "goal": 1, "friendId": "u1"}).status_code == 404

def test_two_friends_fill_one_jar(client, riya, admin, free, monkeypatch):
    me = client.get("/me", headers=riya).json()["id"]; fid, friend = _friend(client, riya, me); J = "/me/jars"
    for bad in ({"goal": 0}, {"goal": -5}, {"name": " "}, {"friendId": me}, {"friendId": "nobody"}): assert client.post(J, headers=riya, json={"name": "Goa", "goal": 30000, "friendId": fid, **bad}).status_code in (400, 422)
    j = client.post(J, headers=riya, json={"name": "Goa", "goal": 30000, "by": "2027-02-14", "friendId": fid}).json(); assert j["waiting"] and "goal" not in j
    seen = next(x for x in client.get(J, headers=friend).json()["items"] if x["id"] == j["id"]); assert seen["asked"] and "goal" not in seen and "have" not in seen
    assert client.post(f"{J}/{j['id']}/move", headers=riya, json={"amount": 5}).status_code == 404 and client.post(f"{J}/{j['id']}/answer", headers=riya, json={"yes": True}).status_code == 403
    assert client.post(f"{J}/{j['id']}/answer", headers=friend, json={"yes": True}).status_code == 200 and client.post(f"{J}/{j['id']}/answer", headers=admin, json={"yes": True}).status_code == 404
    client.post(f"{J}/{j['id']}/move", headers=riya, json={"amount": 9400}); x = client.post(f"{J}/{j['id']}/move", headers=friend, json={"amount": 9000}).json()
    assert (x["have"], x["you"], x["they"]) == (18400, 9000, 9400) and client.post(f"{J}/{j['id']}/move", headers=friend, json={"amount": -9001}).status_code == 422 and client.post(f"{J}/{j['id']}/move", headers=friend, json={"amount": 0}).status_code == 422
    gone = client.delete(f"{J}/{j['id']}", headers=friend); assert gone.status_code == 403
    with SessionLocal() as db: assert not [o for o in db.query(M.Order).filter(M.Order.ref_id == j["id"])]
    monkeypatch.setitem(BASE["features"], "jarTogether", False); assert client.get(J, headers=friend).status_code == 404 and client.post(f"{J}/{j['id']}/answer", headers=friend, json={"yes": False}).status_code == 200
    monkeypatch.setitem(BASE["features"], "jarTogether", True); assert not [x for x in client.get(J, headers=riya).json()["items"] if x["id"] == j["id"]]

def test_a_block_closes_the_jar_for_both(client, riya, free, monkeypatch):
    from app import v2common
    me = client.get("/me", headers=riya).json()["id"]; fid, friend = _friend(client, riya, me); j = client.post("/me/jars", headers=riya, json={"name": "Trip", "goal": 100, "friendId": fid}).json()
    client.post(f"/me/jars/{j['id']}/answer", headers=friend, json={"yes": True}); monkeypatch.setattr(v2common, "blocked_between", lambda db, a, b: True)
    assert not [x for x in client.get("/me/jars", headers=friend).json()["items"] if x["id"] == j["id"]] and client.post(f"/me/jars/{j['id']}/move", headers=friend, json={"amount": 5}).status_code == 404
    gone = client.delete(f"/me/jars/{j['id']}", headers=riya); assert gone.status_code == 200

def test_a_long_list_is_added_up_not_lost(client, riya, free):
    me = client.get("/me", headers=riya).json()["id"]; fid, friend = _friend(client, riya, me); j = client.post("/me/jars", headers=riya, json={"name": "Long", "goal": 100, "friendId": fid}).json(); client.post(f"/me/jars/{j['id']}/answer", headers=friend, json={"yes": True})
    with SessionLocal() as db:
        r = db.get(M.KV, ("jarshare", f"{me}:{j['id']}:{fid}")); r.value = {**r.value, "moves": [{"who": me if i % 2 else fid, "amount": 1, "at": i} for i in range(400)]}; db.commit()
    x = client.post(f"/me/jars/{j['id']}/move", headers=riya, json={"amount": 10}).json(); assert (x["have"], x["you"]) == (410, 210); gone = client.delete(f"/me/jars/{j['id']}", headers=riya); assert gone.status_code == 200
