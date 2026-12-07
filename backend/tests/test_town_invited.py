"""A person invited to a closed Hood sees its name and rules before joining; nobody else does."""
from conftest import login


def test_invitation_to_a_closed_hood(client, riya):
    t = client.post("/towns", headers=riya, json={"name": "Secret Salem", "open": False, "about": "Quiet"}).json()
    other = login(client, "u4@demo.vibeloop.app"); door = f"/towns/{t['id']}/invited"
    assert client.get(f"/towns/{t['id']}", headers=other).status_code == 404
    assert client.post(door, headers=other, json={"code": "WRONG"}).status_code == 404 and client.post(door, headers=other, json={}).status_code == 404
    assert client.post(door, headers=other, json={"code": "é"}).status_code == 404 and client.post(f"/towns/{t['id']}/join", headers=other, json={"code": "அ"}).status_code == 403
    r = client.post(door, headers=other, json={"code": t["invite"].lower()}).json()
    assert r["name"] == "Secret Salem" and "channels" not in r and "board" not in r and "invite" not in r
    assert client.post(f"/towns/{t['id']}/join", headers=other, json={"code": t["invite"], "acceptRules": True}).json()["role"] == "member"
    client.post(f"/towns/{t['id']}/invite", headers=riya, json={"revoke": True})
    assert client.post(door, headers=other, json={"code": t["invite"]}).status_code == 404


def test_codes_cannot_be_tried_one_after_another(client, riya):
    t = client.post("/towns", headers=riya, json={"name": "Secret Erode", "open": False}).json()
    other = login(client, "u5@demo.vibeloop.app")
    got = [client.post(f"/towns/{t['id']}/invited", headers=other, json={"code": f"X{i}"}).status_code for i in range(21)]
    assert got[0] == 404 and got[-1] == 429
    assert client.post(f"/towns/{t['id']}/join", headers=other, json={"code": "X99"}).status_code == 429      # joining counts too
    assert client.post(f"/towns/{t['id']}/join", headers=other, json={"code": t["invite"]}).status_code == 429      # and the right one waits
