"""Curated #026: search inside one conversation — scoped to that chat, and only chats you're in."""
from tests.test_v6 import u


def test_search_scoped_to_one_chat(client, riya):
    hit = client.get("/search/messages?q=sip", headers=riya).json()
    assert hit and all(m["convId"] for m in hit)
    conv = hit[0]["convId"]
    inside = client.get(f"/search/messages?q=sip&convId={conv}", headers=riya).json()
    assert inside and all(m["convId"] == conv for m in inside)
    other = next(c["id"] for c in client.get("/conv", headers=riya).json() if c["id"] != conv)
    assert all(m["convId"] == other for m in client.get(f"/search/messages?q=sip&convId={other}", headers=riya).json())
    # someone who isn't in the chat can't search it (same answer as a missing chat)
    assert client.get(f"/search/messages?q=sip&convId={conv}", headers=u(client, "u2")).status_code == 404
