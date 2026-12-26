"""Owner 19 Dec: secret chat. OFF -> 404; on: private mode too, no forward. A message leaves the server when the other phone says it has it, and only then."""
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
    r = client.put(f"/conv/{cid}/secret", headers=riya, json={"on": True}); assert r.status_code == 200, r.text; assert r.json()["secret"] is True and r.json()["secretMode"]["mine"] is True
    conv = lambda h: next(x for x in client.get("/conv", headers=h).json() if x["id"] == cid); assert conv(ha)["secretMode"]["mine"] is False and conv(ha)["privateMode"]
    mid = say(client, riya, cid, "only for us").json()["id"]
    assert client.post(f"/messages/{mid}/forward", headers=ha, json={"convId": other}).status_code == 409
    assert mid in [m["id"] for m in client.get(f"/conv/{cid}/messages", headers=riya).json()]      # the sender reading changes nothing
    with SessionLocal() as db: assert db.get(M.ChatMsg, mid).expires_at is None
    def end():
        with SessionLocal() as db: return db.get(M.ChatMsg, mid).expires_at
    have = lambda h, ids: client.post(f"/conv/{cid}/secret/got", headers=h, json={"ids": ids})
    assert have(ha, [mid]).json() == {"gone": 0} and end() is None      # not read yet
    for _ in (1, 2): assert mid in [m["id"] for m in client.get(f"/conv/{cid}/messages", headers=ha).json()]      # asked for twice: an answer that got lost loses nothing
    assert end() is None
    assert have(riya, [mid]).json() == {"gone": 0} and have(hb, [mid]).status_code in (403, 404)      # not by the one who wrote it, not by somebody else
    assert have(ha, [mid, "msg_none"]).json() == {"gone": 1} and end() <= M.now_ms() and have(ha, [mid]).json() == {"gone": 0}
    for h in (riya, ha): assert mid not in [m["id"] for m in client.get(f"/conv/{cid}/messages", headers=h).json()]      # never served again
    assert client.put(f"/conv/{cid}/secret", headers=riya, json={"on": False}).json()["secret"] is False
    assert "secretMode" not in conv(ha) and have(ha, [mid]).json() == {"gone": 0}
