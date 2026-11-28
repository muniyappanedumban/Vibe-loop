"""HGV2-10: QR codes for Hush groups — admins create/revoke; join adds the person; request waits for an admin."""
from tests.test_qr_tokens import on
from tests.test_addons_b7 import group_conv, hdr


def test_group_qr_join_and_request(client, riya, admin):
    on(client, admin)
    cid, (a, _) = group_conv(client, riya)
    ua = hdr(client, a)
    assert client.post("/qr", headers=ua, json={"kind": "join", "targetKind": "group", "targetId": cid}).status_code == 403  # members can't
    j = client.post("/qr", headers=riya, json={"kind": "join", "targetKind": "group", "targetId": cid, "maxUses": 1}).json()
    outsider = next(x for x in ("u2", "u3", "u4", "u5", "u6", "u1") if x not in client.get(f"/conv/{cid}/group", headers=riya).json()["roles"])
    uo = hdr(client, outsider)
    pv = client.get(f"/qr/scan/{j['token']}", headers=uo).json()
    assert pv["target"]["kind"] == "group" and not pv["alreadyMember"]
    assert client.post(f"/qr/scan/{j['token']}", headers=uo).json()["joined"]
    assert client.get(f"/conv/{cid}/group", headers=uo).status_code == 200
    # request code: waits for an admin
    r = client.post("/qr", headers=riya, json={"kind": "request", "targetKind": "group", "targetId": cid}).json()
    other = next(x for x in ("u6", "u5", "u4", "u3", "u2", "u1") if x not in client.get(f"/conv/{cid}/group", headers=riya).json()["roles"])
    uq = hdr(client, other)
    assert client.post(f"/qr/scan/{r['token']}", headers=uq, json={"note": "from the meetup"}).json()["requested"]
    assert client.get(f"/conv/{cid}/group", headers=uq).status_code == 404
    reqs = client.get(f"/conv/{cid}/requests", headers=riya).json(); assert reqs[0]["note"] == "from the meetup"
    assert client.post(f"/conv/{cid}/requests/{other}", headers=riya, json={"approve": True}).json()["roles"][other] == "member"
    # revoke
    client.post(f"/qr/{r['id']}/revoke", headers=riya)
    assert client.get(f"/qr/scan/{r['token']}", headers=uq).status_code == 410
