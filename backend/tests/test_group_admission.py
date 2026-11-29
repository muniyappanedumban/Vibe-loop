"""HGV2-05 + HGV2-08: six-digit group admission codes — only admins issue; redeeming adds the person once."""
from tests.test_addons_b7 import group_conv, hdr


def test_admission_code(client, riya):
    cid, (a, _) = group_conv(client, riya)
    ua = hdr(client, a)
    assert client.post("/codes", headers=ua, json={"scope": "group_admission", "targetId": cid}).status_code == 403
    code = client.post("/codes", headers=riya, json={"scope": "group_admission", "targetId": cid, "uses": 1}).json()["code"]
    roles = client.get(f"/conv/{cid}/group", headers=riya).json()["roles"]
    out = next(x for x in ("u2", "u3", "u4", "u5", "u6", "u1") if x not in roles)
    uo = hdr(client, out)
    assert client.post("/codes/redeem", headers=uo, json={"scope": "group_admission", "targetId": cid, "code": "000000" if code != "000000" else "111111"}).status_code == 400
    r = client.post("/codes/redeem", headers=uo, json={"scope": "group_admission", "targetId": cid, "code": code}).json()
    assert r["grant"]["convId"] == cid
    assert client.get(f"/conv/{cid}/group", headers=uo).json()["myRole"] == "member"
