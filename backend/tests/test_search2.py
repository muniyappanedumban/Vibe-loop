from app.db import SessionLocal
from app import models as M
from app.routes_search2 import has_trgm
from tests.conftest import login


def _post(c, h, text, tags):
    r = c.post("/posts", json={"kind": "thought", "text": text, "tags": tags}, headers=h); assert r.status_code == 200, r.text
    return r.json()["id"]


def test_people_substring_and_fuzzy(client, riya):
    r = client.get("/search/v2?q=riya&type=people", headers=riya).json()
    assert all(p["id"] != "usr_riya" for p in r["people"])  # never yourself
    db = SessionLocal(); fuzzy = has_trgm(db); name = db.get(M.User, "u1").name; db.close()
    exact = client.get(f"/search/v2?q={name.split()[0]}&type=people", headers=riya).json()["people"]
    assert any(p["id"] == "u1" for p in exact)
    if fuzzy:  # one letter wrong still finds them
        first = name.split()[0]; typo = first[:-1] + ("x" if first[-1] != "x" else "y")
        assert any(p["id"] == "u1" for p in client.get(f"/search/v2?q={typo}&type=people", headers=riya).json()["people"])


def test_blocked_users_hidden(client, riya):
    db = SessionLocal(); db.add(M.Edge(user_id="usr_riya", kind="block", target="u1")); name = db.get(M.User, "u1").name; db.commit(); db.close()
    assert not any(p["id"] == "u1" for p in client.get(f"/search/v2?q={name.split()[0]}&type=people", headers=riya).json()["people"])


def test_hashtags_and_tag_posts(client, riya):
    bob = login(client, "u4@demo.vibeloop.app")
    p1 = _post(client, bob, "chai time", ["#ChaiBreak", "office"])
    _post(client, bob, "more chai", ["chaibreak"])
    _post(client, bob, "other", ["@riya.makes"])
    tags = client.get("/search/v2?q=chai&type=tags", headers=riya).json()["tags"]
    assert tags[0] == {"tag": "#chaibreak", "posts": 2}
    assert not any(t["tag"].startswith("#@") for t in client.get("/search/v2?q=riya&type=tags", headers=riya).json()["tags"])
    posts = client.get("/search/v2?q=%23chaibreak&type=posts", headers=riya).json()["posts"]
    assert {p["id"] for p in posts} >= {p1} and len(posts) == 2


def test_hoods_and_loops(client, riya):
    r = client.get("/search/v2?q=indie&type=hoods", headers=riya).json()
    assert any(h["name"] == "Indie Devs" for h in r["hoods"])
    db = SessionLocal(); rel = db.query(M.Loop).filter_by(status="released").first(); db.close()
    if rel:
        word = rel.title.split()[0]
        assert any(l["id"] == rel.id for l in client.get(f"/search/v2?q={word}&type=loops", headers=riya).json()["loops"])
    assert all(l["id"] != "l3" for l in client.get("/search/v2?q=desk&type=loops", headers=riya).json()["loops"])  # archived Loop never shows


def test_history_save_suggest_clear(client, riya):
    for q in ["Chai", "indie", "chai  "]: client.get(f"/search/v2?q={q}&save=1", headers=riya)
    h = client.get("/me/search-history", headers=riya).json()
    assert [x["q"] for x in h] == ["chai", "indie"]  # normalised + de-duplicated, newest first
    s = client.get("/search/suggest?q=ch", headers=riya).json()
    assert s[0] == {"kind": "history", "text": "chai"} and len(s) <= 8
    assert client.get("/search/suggest?q=%20%20", headers=riya).json() == []      # only spaces: nothing, not everyone
    other = login(client, "u4@demo.vibeloop.app")
    assert client.get("/me/search-history", headers=other).json() == []  # private to you
    assert client.delete("/me/search-history?q=indie", headers=riya).json() == {"deleted": 1}
    assert client.delete("/me/search-history", headers=riya).json() == {"deleted": 1}
    assert client.get("/me/search-history", headers=riya).json() == []


def test_history_capped(client, riya):
    for i in range(35): client.get(f"/search/v2?q=q{i}&type=hoods&save=1", headers=riya)
    h = client.get("/me/search-history", headers=riya).json()
    assert len(h) == 30 and h[0]["q"] == "q34"
