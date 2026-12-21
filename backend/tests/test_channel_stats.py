"""WhatsApp/Telegram gap: channelStats, owner-only counts, OFF by default."""
from tests.conftest import login

def test_owner_sees_counts_only(client, riya, admin):
    c = client.post("/channels", headers=riya, json={"name": "Stat Room"}).json(); cid = c["id"]
    p = client.post(f"/channels/{cid}/posts", headers=riya, json={"text": "hello"}).json()
    u1 = login(client, "u1@demo.vibeloop.app"); client.post(f"/channels/{cid}/subscribe", headers=u1)
    client.post(f"/channels/{cid}/posts/{p['id']}/react", headers=u1, json={"emoji": "👍"})
    assert client.get(f"/channels/{cid}/stats", headers=riya).status_code == 403          # switch OFF
    r = client.put("/admin/config/base", json={"features": {"channelStats": True}}, headers=admin); assert r.status_code == 200
    assert client.get(f"/channels/{cid}/stats", headers=u1).status_code == 404            # not the owner
    s = client.get(f"/channels/{cid}/stats", headers=riya).json()
    assert s["subscribers"] >= 1 and s["joined7"] >= 1 and s["posts"] == 1
    assert s["reactions"] in (0, 1) and all(set(t) == {"post", "reactions"} for t in s["top"])
