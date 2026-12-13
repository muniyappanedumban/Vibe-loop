"""L1538 Collab Map + Creator Trust Card (OFF): read-only, from accepted Creator Bridge Drops only."""
from app.config_resolver import BASE


def test_cards(client, riya, admin, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    me = client.get("/me", headers=riya).json(); ad = client.get("/me", headers=admin).json()
    h = me["handle"].lstrip("@")
    assert client.get(f"/people/{h}/collab-map", headers=admin).status_code == 403
    assert client.get(f"/people/{h}/trust-card", headers=admin).status_code == 403
    for k in ("creatorBridge", "collabMap", "creatorTrustCard"): monkeypatch.setitem(BASE["features"], k, True)
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "together"}).json()["id"]
    client.put(f"/posts/{pid}/bridge", headers=riya, json={"handles": [ad["handle"]]})
    assert client.get(f"/people/{h}/collab-map", headers=admin).json()["items"] == []        # asked is not a collab
    client.post(f"/bridge-requests/{pid}", headers=admin, json={"accept": True})
    m = client.get(f"/people/{h}/collab-map", headers=admin).json()["items"]
    assert [(x["id"], x["drops"]) for x in m] == [(ad["id"], 1)]
    back = client.get(f"/people/{ad['handle'].lstrip('@')}/collab-map", headers=riya).json()["items"]
    assert [x["id"] for x in back] == [me["id"]]
    c = client.get(f"/people/{h}/trust-card", headers=admin).json()
    assert c["collabs"] == 1 and c["publicDrops"] >= 1 and len(c["joined"]) == 7 and c["verified"] in (True, False)
    assert client.get("/people/nobody_here_x/trust-card", headers=admin).status_code == 404
