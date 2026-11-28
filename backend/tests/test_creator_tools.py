from app.config_resolver import BASE
from tests.conftest import login


def test_switch_off_by_default(client, riya):
    assert BASE["features"]["creatorTools"] is False
    assert client.get("/me/caption-style", headers=riya).status_code == 404


def test_creator_tools(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "creatorTools", True)
    fan = login(client, "fan3@demo.vibeloop.app")
    a = client.post("/posts", headers=riya, json={"kind": "thought", "text": "Office chai types ranked #chai ☕"}).json()["id"]
    client.post("/posts", headers=riya, json={"kind": "thought", "text": "Ranking office chai types again #chai"})
    # flags
    assert client.put(f"/posts/{a}/experimental", headers=fan, json={"on": True}).status_code == 404
    assert client.put(f"/posts/{a}/experimental", headers=riya, json={"on": True}).json() == {"on": True}
    client.put(f"/posts/{a}/real-voice", headers=riya, json={"on": True})
    from app.db import SessionLocal
    from app.routes_creator_tools import is_experimental
    db = SessionLocal(); assert is_experimental(db, a) is True; db.close()
    assert client.get(f"/posts/{a}/creator-tags", headers=fan).json() == {"experimental": True, "realVoice": True}
    assert a in client.get("/me/experimental", headers=riya).json()["items"]
    # settings
    assert client.put("/me/watermark", headers=riya, json={"corner": "xx"}).status_code == 400
    assert client.put("/me/watermark", headers=riya, json={"corner": "tl", "opacity": 0.5, "text": "@riya"}).json()["corner"] == "tl"
    assert client.get("/me/watermark", headers=riya).json()["text"] == "@riya"
    assert client.put("/me/style-locks", headers=riya, json={"locks": {"Diwali": {"color": "red"}}}).status_code == 400
    assert client.put("/me/style-locks", headers=riya, json={"locks": {"Diwali": {"lens": "warm", "color": "#FF8800"}}}).json()["locks"]["Diwali"]["lens"] == "warm"
    assert client.put("/me/intro-outro", headers=riya, json={"intros": [{"title": "x", "mediaUrl": "https://evil.example/a.mp4"}]}).status_code == 400
    assert client.put("/me/prompt-templates", headers=riya, json={"items": [{"title": "Hook", "text": "Start with a question about {topic}"}]}).json()["items"][0]["title"] == "Hook"
    assert len(client.get("/creator/templates/education", headers=riya).json()["items"]) == 5
    # computed
    cs = client.get("/me/caption-style", headers=riya).json(); assert cs["drops"] >= 2 and cs["avgHashtags"] > 0   # 2 of riya's Drops here use #chai; seed Drops may not
    bt = client.get("/me/best-times", headers=riya).json(); assert bt["timezone"] == "Asia/Kolkata" and bt["slots"]
    ic = client.post("/me/idea-check", headers=riya, json={"text": "office chai types ranking"}).json(); assert ic["repeats"] and ic["repeats"][0]["similarity"] >= 0.25
    client.put("/me/notes/l1", headers=riya, json={"text": "remember the cold open"})
    assert client.get("/me/notes/l1", headers=riya).json()["text"] == "remember the cold open"
    assert client.get("/me/notes/l1", headers=fan).json()["text"] == ""   # notes are per person
    assert client.post("/me/research", headers=riya, json={"claim": "Chai is India's top drink", "sourceUrl": "", "sourceDate": "2026-01-01"}).status_code == 400
    assert client.post("/me/research", headers=riya, json={"claim": "Chai is India's top drink", "sourceUrl": "https://example.org/x", "sourceDate": "2026-01-01"}).json()["id"]
    # removal requests
    assert client.post(f"/posts/{a}/removal-request", headers=riya, json={"reason": "other"}).status_code == 404
    assert client.post(f"/posts/{a}/removal-request", headers=fan, json={"reason": "i_am_in_it", "note": "that's me in the photo"}).json() == {"status": "open"}
    assert client.post(f"/posts/{a}/removal-request", headers=fan, json={"reason": "i_am_in_it"}).status_code == 409
    rid = client.get("/me/removal-requests", headers=riya).json()["items"][0]["id"]
    assert client.post(f"/me/removal-requests/{rid}", headers=riya, json={"status": "removed"}).json() == {"status": "removed"}
    assert client.get(f"/posts/{a}/creator-tags", headers=fan).status_code == 404   # now hidden
    lc = client.get("/me/loop-conversion", headers=riya).json(); assert "rate" in lc


def test_creator_tools_batch2(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "creatorTools", True)
    fan = login(client, "fan4@demo.vibeloop.app")
    a = client.post("/posts", headers=riya, json={"kind": "thought", "text": "Episode 1 #diwali", "tags": ["diwali"]}).json()["id"]
    b = client.post("/posts", headers=riya, json={"kind": "thought", "text": "Episode 2"}).json()["id"]
    s = client.post("/me/series", headers=riya, json={"title": "Chai chronicles", "plan": [{"title": "Pilot"}, {"title": "Two"}]}).json()
    assert client.put(f"/me/series/{s['id']}", headers=riya, json={"posts": [a, b]}).json()["posts"] == [a, b]
    pub = client.get(f"/series/{s['id']}", headers=fan).json(); assert [e["id"] for e in pub["episodes"]] == [a, b] and pub["planned"] is None
    assert client.put(f"/posts/{b}/source", headers=riya, json={"fromPostId": a}).json() == {"fromPostId": a}
    assert client.put(f"/posts/{a}/source", headers=riya, json={"fromPostId": b}).status_code == 400          # no cycles
    assert client.get(f"/posts/{a}/lineage", headers=riya).json()["reusedIn"] == [b]
    client.put(f"/posts/{a}/surface-captions", headers=riya, json={"flicks": "short one", "share": "Watch this"})
    assert client.get(f"/posts/{a}/surface-captions", headers=fan).json()["flicks"] == "short one"
    assert client.get(f"/posts/{a}/export", headers=riya).json()["text"] == "Episode 1 #diwali"
    assert client.get(f"/posts/{a}/export", headers=fan).status_code == 404
    assert "items" in client.get("/me/publishes", headers=riya).json()
    pf = client.get("/me/proven-formats", headers=riya).json(); assert pf["formats"]
    bad = client.post("/me/calendar", headers=riya, json={"date": "2026-12-01", "format": "nope"}); assert bad.status_code == 409
    if pf["proven"]: assert client.post("/me/calendar", headers=riya, json={"date": "2026-12-01", "format": pf["proven"][0]}).json()["format"] == pf["proven"][0]
    assert "gaps" in client.get("/me/content-gaps", headers=riya).json()
    assert a in [x["postId"] for x in client.get("/me/festival-memory", headers=riya).json()["festivals"]["diwali"]]
    client.post(f"/posts/{a}/comments", headers=fan, json={"text": "love it"})
    assert "items" in client.get("/me/top-fans", headers=riya).json()
    assert "items" in client.get("/me/collab-memory", headers=riya).json()
    assert 1 <= len(client.get("/me/next-experiments", headers=riya).json()["items"]) <= 3
