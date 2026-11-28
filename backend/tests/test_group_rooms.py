"""HGV2-11 Rooms: rooms are group chats inside a group; only group members can be in them; leaving the group leaves its rooms."""
from tests.test_addons_b7 import group_conv, hdr


def test_rooms(client, riya):
    cid, (a, b) = group_conv(client, riya)
    ua, ub = hdr(client, a), hdr(client, b)
    assert client.post(f"/conv/{cid}/rooms", headers=ua, json={"title": "Plans"}).status_code == 403
    outsider = next(x for x in ("u2", "u3", "u4", "u5", "u6", "u1") if x not in client.get(f"/conv/{cid}/group", headers=riya).json()["roles"])
    assert client.post(f"/conv/{cid}/rooms", headers=riya, json={"title": "Plans", "members": [outsider]}).status_code == 400
    r = client.post(f"/conv/{cid}/rooms", headers=riya, json={"title": "Plans", "members": [a]}).json()
    assert r["parent"] == cid and set(r["roles"]) == {"usr_riya", a}
    assert [x["title"] for x in client.get(f"/conv/{cid}/rooms", headers=ua).json()] == ["Plans"]
    assert client.get(f"/conv/{cid}/rooms", headers=ub).json() == []          # not in the room, not an admin
    assert client.post(f"/conv/{r['id']}/members", headers=riya, json={"ids": [outsider]}).status_code == 400
    assert client.post(f"/conv/{r['id']}/rooms", headers=riya, json={"title": "x"}).status_code == 400
    assert client.post(f"/conv/{cid}/leave", headers=ua).json()["ok"]
    assert client.get(f"/conv/{r['id']}/group", headers=ua).status_code == 404  # left the group → out of its rooms
