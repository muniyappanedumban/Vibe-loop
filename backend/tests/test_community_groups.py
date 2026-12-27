"""Several groups under one community (features.communityGroups, OFF)."""
from app.config_resolver import BASE
from tests.conftest import login


def _group(client, h, title):
    r = client.post("/conv", headers=h, json={"members": ["u2", "u3"], "title": title}); assert r.status_code == 200, r.text; return r.json()["id"]


def test_a_community_lists_its_groups_and_never_names_a_private_one_outside(client, riya, monkeypatch):
    t = client.post("/towns", headers=riya, json={"name": "Dharmapuri school parents"}).json()["id"]; url = f"/towns/{t}/groups"
    a, b, c = (_group(client, riya, x) for x in ("Class 5", "Class 6", "Teachers only")); u5 = login(client, "u5@demo.vibeloop.app"); u2 = login(client, "u2@demo.vibeloop.app")
    assert BASE["features"]["communityGroups"] is False and client.get(url, headers=riya).status_code == 404
    monkeypatch.setitem(BASE["features"], "communityGroups", True)
    first = client.get(url, headers=riya).json(); assert first["items"] == [] and {a, b, c} <= {x["id"] for x in first["canAdd"]}
    for g in (a, b, c): assert client.put(f"/conv/{g}/community", headers=riya, json={"townId": t}).status_code == 200
    page = client.get(url, headers=riya).json(); assert {x["id"] for x in page["items"]} == {a, b, c} and all(x["canRemove"] for x in page["items"]) and not {a, b, c} & {x["id"] for x in page["canAdd"]}
    member = client.get(url, headers=u2).json(); assert {x["id"] for x in member["items"]} == {a, b, c} and member["canAdd"] == [] and not any(x["canRemove"] for x in member["items"])
    assert client.get(url, headers=u5).json() == {"items": [], "canAdd": []}      # private groups stay unknown to somebody outside them
    monkeypatch.setitem(BASE["features"], "publicGroups", True)
    assert client.put(f"/conv/{a}/visibility", headers=riya, json={"visibility": "public", "category": "parents"}).status_code == 200
    seen = client.get(url, headers=u5).json()["items"]; assert [x["id"] for x in seen] == [a] and seen[0]["member"] is False and "members" not in seen[0]
    assert client.post(f"/groups/{a}/join", headers=u5).status_code == 200 and client.get(url, headers=u5).json()["items"][0]["member"] is True
    client.put(f"/conv/{a}/bans/u5", headers=riya, json={}); assert client.get(url, headers=u5).json()["items"] == []
    assert client.put(f"/conv/{b}/community", headers=riya, json={"townId": None}).status_code == 200 and b not in {x["id"] for x in client.get(url, headers=riya).json()["items"]}
    secret = client.post("/towns", headers=riya, json={"name": "Closed circle", "open": False}).json()["id"]; assert client.get(f"/towns/{secret}/groups", headers=u5).status_code == 404


def test_a_talk_room_is_told_to_people_of_its_group_only(client, riya, monkeypatch):
    for f in ("communityGroups", "publicGroups"): monkeypatch.setitem(BASE["features"], f, True)
    t = client.post("/towns", headers=riya, json={"name": "Street of friends"}).json()["id"]; url = f"/towns/{t}/groups"; g = _group(client, riya, "Evening talk"); u5 = login(client, "u5@demo.vibeloop.app")
    assert client.put(f"/conv/{g}/community", headers=riya, json={"townId": t}).status_code == 200 and client.put(f"/conv/{g}/visibility", headers=riya, json={"visibility": "public", "category": "friends"}).status_code == 200
    row = lambda h: next(x for x in client.get(url, headers=h).json()["items"] if x["id"] == g)   # noqa: E731
    assert "talk" not in row(riya)      # voiceRooms is OFF
    monkeypatch.setitem(BASE["features"], "voiceRooms", True); assert "talk" not in row(riya)      # nobody opened one
    assert client.put(f"/conv/{g}/voice-room", headers=riya, json={"on": True}).status_code == 200
    assert row(riya)["talk"] == {"callId": None, "n": 0, "people": []} and "talk" not in row(u5)
    monkeypatch.setitem(BASE["features"], "voiceRooms", False); assert "talk" not in row(riya)
