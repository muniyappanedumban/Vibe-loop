"""Proposal P17: private reaction mode — others see the reaction count, not who reacted."""
from tests.test_v6 import u


def test_private_reactions(client, riya):
    mid = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "hi"}).json()["id"]
    a1 = u(client, "u1")
    client.patch("/me/hush-settings", headers=a1, json={"privateReactions": True})
    client.post(f"/messages/{mid}/react", headers=a1, json={"moji": 3})
    mine = next(m for m in client.get("/conv/cv_u1/messages", headers=a1).json() if m["id"] == mid)
    theirs = next(m for m in client.get("/conv/cv_u1/messages", headers=riya).json() if m["id"] == mid)
    assert mine["reactions"] == [{"moji": 3, "by": "me"}] and theirs["reactions"] == [{"moji": 3, "by": "someone"}]
