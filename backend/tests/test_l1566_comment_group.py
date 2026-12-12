"""L1566 (features.commentToGroup, OFF): the post's author turns a comment thread into a private Hush group of the people in it."""
from app.config_resolver import BASE
from tests.conftest import login


def _thread(client, riya):
    a, b = login(client, "u1@demo.vibeloop.app"), login(client, "u2@demo.vibeloop.app")
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "Weekend trek plan?"}).json()["id"]
    root = client.post(f"/posts/{pid}/comments", headers=a, json={"text": "I'm in", "confirmed": True}).json()
    cid = root["comment"]["id"] if "comment" in root else root["post"]["comments"][-1]["id"]
    client.post(f"/posts/{pid}/comments", headers=b, json={"text": "Me too", "replyTo": cid, "confirmed": True})
    return pid, cid, a, b


def test_off_by_default_then_only_the_author_makes_a_group_of_the_thread(client, riya, monkeypatch):
    assert BASE["features"]["commentToGroup"] is False
    pid, cid, a, b = _thread(client, riya)
    assert client.post(f"/posts/{pid}/comments/{cid}/to-group", headers=riya, json={}).status_code == 404
    monkeypatch.setitem(BASE["features"], "commentToGroup", True)
    assert client.post(f"/posts/{pid}/comments/{cid}/to-group", headers=a, json={}).status_code == 404          # not the post's author
    assert client.post(f"/posts/{pid}/comments/nope/to-group", headers=riya, json={}).status_code == 404
    r = client.post(f"/posts/{pid}/comments/{cid}/to-group", headers=riya, json={"title": "Trek crew"})
    assert r.status_code == 200, r.text
    g = r.json(); assert g["title"] == "Trek crew"
    ids = [m["id"] if isinstance(m, dict) else m for m in g["members"]]
    assert all(client.get("/me", headers=h).json()["id"] in ids for h in (a, b))      # the commenter and the one who replied


def test_a_block_inside_the_thread_drops_that_person_quietly(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "commentToGroup", True)
    pid, cid, a, b = _thread(client, riya)
    aid, bid = (client.get("/me", headers=h).json()["id"] for h in (a, b))
    assert client.post(f"/edges/block/{aid}", headers=b).status_code == 200
    try:
        r = client.post(f"/posts/{pid}/comments/{cid}/to-group", headers=riya, json={})
        assert r.status_code == 200, r.text
        ids = [m["id"] if isinstance(m, dict) else m for m in r.json()["members"]]
        assert aid in ids and bid not in ids and "block" not in r.text.lower()
    finally: client.post(f"/edges/block/{aid}", headers=b, json={"on": False})
