"""Owner 19 Dec: secret chat. OFF -> 404; on: private mode too, a fetched message leaves the server, the sender's own stays until fetched, no forward."""
from app import models as M
from app.db import SessionLocal
from tests.test_more_parts import sw, dm, say      # noqa: F401  (fixture)
from tests.test_social_more import apart, who


def test_secret_chat(client, riya, sw):
    ha, a = who(client, 1); hb, b = who(client, 2); apart("usr_riya", a, friends=True); apart(a, b, friends=True)
    cid = dm(client, riya, a).json()["id"]; other = dm(client, ha, b).json()["id"]
    sw("secretChat", False)
    assert client.put(f"/conv/{cid}/secret", headers=riya, json={"on": True}).status_code == 404
    sw("secretChat", True)
    r = client.put(f"/conv/{cid}/secret", headers=riya, json={"on": True}); assert r.status_code == 200, r.text; assert r.json()["secret"] is True
    mid = say(client, riya, cid, "only for us").json()["id"]
    assert client.post(f"/messages/{mid}/forward", headers=ha, json={"convId": other}).status_code == 409
    assert mid in [m["id"] for m in client.get(f"/conv/{cid}/messages", headers=riya).json()]      # the sender reading changes nothing
    with SessionLocal() as db: assert db.get(M.ChatMsg, mid).expires_at is None
    got = client.get(f"/conv/{cid}/messages", headers=ha).json(); assert mid in [m["id"] for m in got]
    with SessionLocal() as db: assert db.get(M.ChatMsg, mid).expires_at <= M.now_ms()
    assert mid not in [m["id"] for m in client.get(f"/conv/{cid}/messages", headers=ha).json()]      # never served again
    assert client.put(f"/conv/{cid}/secret", headers=riya, json={"on": False}).json()["secret"] is False
