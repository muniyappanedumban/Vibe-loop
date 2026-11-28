"""CAT10K M083: Hood tags, language, new-member guide, directory filters, saved Hoods, catalogue switches."""
from app import catalog10k as K
from app.db import SessionLocal
from tests.test_v6 import u

def switch(key, on):
    with SessionLocal() as db:
        st = K.state(db); K.set_switch(st, key, "hush", None if on else False); K.save(db, st); db.commit()

def test_discovery_flow(client, riya):
    t = client.post("/towns", headers=riya, json={"name": "Dharmapuri Coders", "about": "Weekend builds"}).json()
    assert client.put(f"/towns/{t['id']}/meta", headers=riya, json={"tags": ["Coding", "coding", "Tamil Nadu"], "language": "ta", "welcome": "Say hi in #general!"}).json()["tags"] == ["coding", "tamil nadu"]
    a1 = u(client, "u1")
    assert client.put(f"/towns/{t['id']}/meta", headers=a1, json={"tags": ["x1"]}).status_code == 403
    d = client.get("/towns/discover?tag=coding&lang=ta", headers=a1).json()
    assert [x["id"] for x in d["items"]] == [t["id"]] and d["items"][0]["hasWelcome"]
    assert client.get("/towns/discover?lang=hi", headers=a1).json()["items"] == [] or all(x["language"] == "hi" for x in client.get("/towns/discover?lang=hi", headers=a1).json()["items"])
    assert {"tag": "coding", "hoods": 1} in client.get("/towns/tags", headers=a1).json()["items"]
    assert client.get(f"/towns/{t['id']}/welcome", headers=a1).status_code == 404          # not a member yet
    client.post(f"/towns/{t['id']}/join", headers=a1, json={"acceptRules": True})
    assert client.get(f"/towns/{t['id']}/welcome", headers=a1).json()["welcome"] == "Say hi in #general!"
    assert client.post(f"/me/saved-hoods/{t['id']}", headers=a1).json()["saved"]
    assert [x["id"] for x in client.get("/me/saved-hoods", headers=a1).json()["items"]] == [t["id"]]
    client.delete(f"/me/saved-hoods/{t['id']}", headers=a1); assert client.get("/me/saved-hoods", headers=a1).json()["items"] == []

def test_switches(client, riya):
    switch("M083.A09", False); assert client.get("/me/saved-hoods", headers=riya).status_code == 403; switch("M083.A09", True)
    switch("M083", False); assert client.get("/towns/discover", headers=riya).status_code == 403; switch("M083", True)
    assert client.get("/towns/discover", headers=riya).status_code == 200

def test_hood_digest(client, riya):
    t = client.post("/towns", headers=riya, json={"name": "Tamil Readers", "about": "books"}).json()
    a1 = u(client, "u1"); client.post(f"/towns/{t['id']}/join", headers=a1, json={"acceptRules": True})
    from app import models as M
    with SessionLocal() as db:
        ch = db.query(M.TownChannel).filter(M.TownChannel.town_id == t["id"]).first()
        db.add(M.TownMessage(channel_id=ch.id, sender=client.get("/me", headers=a1).json()["id"], text="hello")); db.commit()
    d = client.get("/me/hood-digest?days=1", headers=riya).json()
    row = next(x for x in d["items"] if x["id"] == t["id"]); assert row["messages"] == 1 and row["newMembers"] == 1
