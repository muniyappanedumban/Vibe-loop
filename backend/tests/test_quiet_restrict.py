"""L1045 Quiet Restrict: somebody I restrict can still comment on my posts, but nobody else sees those comments until I let one
through, and the person can't tell they are restricted: their own comment shows to them as usual and the answer never says "held"."""
import pytest
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")


def comments(client, pid, h): return [c["id"] for c in client.get(f"/posts/{pid}/comments", headers=h).json()["items"]]


def test_a_restricted_person_cant_tell_and_nobody_else_sees_it(client, riya):
    u1, u2 = login(client, "u1@demo.vibeloop.app"), login(client, "u2@demo.vibeloop.app")
    pid = client.post("/posts", json={"kind": "thought", "text": "quiet restrict"}, headers=riya).json()["id"]
    assert client.post("/edges/restrict/u1", json={"on": True}, headers=riya).json()["on"] is True

    r = client.post(f"/posts/{pid}/comments", json={"text": "hello there"}, headers=u1); assert r.status_code == 200, r.text
    assert r.json()["held"] is False                     # quiet: the answer doesn't tell them
    cid = r.json()["comment"]["id"]
    assert cid in comments(client, pid, u1)              # their own comment shows to them as usual
    mine = next(c for c in client.get(f"/posts/{pid}/comments", headers=u1).json()["items"] if c["id"] == cid)
    assert mine["held"] is False                         # and the list doesn't tell them either
    assert cid not in comments(client, pid, u2)          # nobody else sees it

    assert client.post("/edges/restrict/u1", json={"on": False}, headers=riya).json()["on"] is False
    r2 = client.post(f"/posts/{pid}/comments", json={"text": "hello again"}, headers=u1).json()
    assert r2["held"] is False and r2["comment"]["id"] in comments(client, pid, u2)     # no longer restricted: shown to everybody


def test_guard_words_still_say_held(client, riya):
    """Only the restriction is quiet: a comment held for the author's own guard words still says so (the person can change their words)."""
    u1 = login(client, "u1@demo.vibeloop.app")
    pid = client.post("/posts", json={"kind": "thought", "text": "guard"}, headers=riya).json()["id"]
    r = client.post(f"/posts/{pid}/comments", json={"text": "this is spam", "confirmed": True}, headers=u1).json()
    assert r["held"] is True
