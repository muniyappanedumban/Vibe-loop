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
    assert client.get(f"/posts/{a}/creator-tags", headers=fan).json() == {"experimental": True, "realVoice": True, "series": None, "mine": False}
    assert a in client.get("/me/experimental", headers=riya).json()["items"]
    # settings
    assert client.put("/me/watermark", headers=riya, json={"corner": "xx"}).status_code == 400
    assert client.put("/me/watermark", headers=riya, json={"corner": "tl", "opacity": 0.5, "text": "@riya"}).json()["corner"] == "tl"
    assert client.get("/me/watermark", headers=riya).json()["text"] == "@riya"
    assert client.put("/me/style-locks", headers=riya, json={"locks": {"Diwali": {"color": "red"}}}).status_code == 400
    assert client.put("/me/style-locks", headers=riya, json={"locks": {"Diwali": {"lens": "warm", "color": "#FF8800"}}}).json()["locks"]["Diwali"]["lens"] == "warm"
    assert set(client.put("/me/style-locks", headers=riya, json={"locks": {"दिवाली": {"lens": "warm"}, "தீபாவளி": {}}}).json()["locks"]) == {"दिवाली", "தீபாவளி"}   # vowel signs are part of a name
    assert client.put("/me/style-locks", headers=riya, json={"locks": {"<b>x": {}}}).status_code == 400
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
    t = client.get(f"/posts/{a}/creator-tags", headers=fan).json(); assert t["series"] == {"id": s["id"], "title": "Chai chronicles"} and t["mine"] is False
    assert client.get(f"/posts/{a}/creator-tags", headers=riya).json()["mine"] is True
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
    assert all(f["id"] and f["handle"] for f in client.get("/me/top-fans", headers=riya).json()["items"])   # the Brain Map opens a fan and keeps a note by id
    assert "items" in client.get("/me/collab-memory", headers=riya).json()
    assert 1 <= len(client.get("/me/next-experiments", headers=riya).json()["items"]) <= 3


def test_creator_tools_batch3(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "creatorTools", True)
    fan = login(client, "fan5@demo.vibeloop.app"); fh = client.get("/me", headers=fan).json()["handle"]
    a = client.post("/posts", headers=riya, json={"kind": "thought", "text": "Draft for review"}).json()["id"]
    rv = client.post(f"/posts/{a}/review-request", headers=riya, json={"reviewer": fh, "note": "is the hook clear?"}).json()
    assert client.post(f"/posts/{a}/review-request", headers=riya, json={"reviewer": fh}).status_code == 409
    assert client.post(f"/reviews/{rv['id']}", headers=riya, json={"status": "approved"}).status_code == 404   # only the reviewer
    assert client.post(f"/reviews/{rv['id']}", headers=fan, json={"status": "changes", "note": "shorter"}).json()["status"] == "changes"
    assert client.get("/me/reviews", headers=riya).json()["byMe"][-1]["reply"] == "shorter"
    r = client.post("/me/research", headers=riya, json={"claim": "Most chai is sweet", "sourceUrl": "https://example.org/c", "sourceDate": "2025-05-05"}).json()
    assert client.put("/me/outlines/ep1", headers=riya, json={"title": "Chai explainer", "sections": [{"heading": "Intro", "researchIds": ["nope"]}]}).status_code == 400
    client.put("/me/outlines/ep1", headers=riya, json={"title": "Chai explainer", "sections": [{"heading": "Intro", "notes": "hook", "researchIds": [r["id"]]}]})
    o = client.get("/me/outlines/ep1", headers=riya).json(); assert o["sections"][0]["research"][0]["sourceUrl"] == "https://example.org/c"
    assert client.get("/me/outlines/ep1", headers=fan).status_code == 404
    client.post(f"/posts/{a}/comments", headers=fan, json={"text": "बहुत बढ़िया"})
    al = client.get("/me/audience-languages", headers=riya).json(); assert al["overall"].get("hi", 0) >= 1
    assert client.put(f"/posts/{a}/learned-from", headers=riya, json={"loopId": "l1"}).json() == {"loopId": "l1"}
    ln = client.get(f"/posts/{a}/learned-from", headers=riya).json(); assert ln["loopId"] == "l1" and ln["title"]
    assert client.get(f"/posts/{a}/learned-from", headers=fan).status_code == 404


def test_cost_per_relationship(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "creatorTools", True)
    import time
    from app.db import SessionLocal
    from app import models as M
    m = time.strftime("%Y-%m", time.gmtime(time.time() + 19800))
    db = SessionLocal(); db.merge(M.KV(ns="creator", key="costs:usr_riya", value=[{"month": m, "amount": 600, "note": "mic"}])); db.commit(); db.close()
    fan = login(client, "fan6@demo.vibeloop.app")
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "cost test"}).json()["id"]
    for t in ("a", "b", "c"): client.post(f"/posts/{pid}/comments", headers=fan, json={"text": t})
    r = client.get(f"/me/cost-per-relationship?month={m}", headers=riya).json()
    assert r["costs"] == 600 and r["relationships"] >= 1 and r["costPerRelationship"] is not None
    assert client.get("/me/cost-per-relationship?month=2026-13", headers=riya).status_code == 400


def test_soft_launch(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "creatorTools", True)
    from app.db import SessionLocal
    from app import models as M
    from app.routes_creator_tools import promote_due
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "soft one"}).json()["id"]
    assert client.post(f"/posts/{pid}/soft-launch", headers=riya, json={"hours": 2}).status_code == 400
    assert client.post(f"/posts/{pid}/soft-launch", headers=riya, json={"hours": 1}).json()["audience"] == "circle"
    db = SessionLocal(); assert db.get(M.Post, pid).audience == "circle"
    k = db.get(M.KV, ("ctool", f"soft:{pid}")); k.value = {**k.value, "publicAt": 1}; db.commit()
    assert promote_due(db) == 1; db.expire_all(); assert db.get(M.Post, pid).audience == "public"; db.close()
    assert client.delete(f"/posts/{pid}/soft-launch", headers=riya).status_code == 404


def test_best_openings(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "creatorTools", True)
    r = client.get("/me/best-openings", headers=riya).json(); assert "items" in r and r["method"]


def test_own_things_can_be_taken_away_and_reviews_go_with_their_people(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "creatorTools", True)
    from app.db import SessionLocal
    from app import models as M
    from app.erase_extra import has_part
    fan = login(client, "fan7@demo.vibeloop.app"); me = client.get("/me", headers=fan).json()
    s = client.post("/me/series", headers=riya, json={"title": "Short one"}).json()["id"]
    r = client.post("/me/research", headers=riya, json={"claim": "Tea grows in hills", "sourceUrl": "https://example.org/t", "sourceDate": "2025-01-01"}).json()["id"]
    client.put("/me/outlines/gone1", headers=riya, json={"title": "To delete", "sections": []}); client.put("/me/outlines/stays", headers=riya, json={"title": "To keep", "sections": []})
    assert {"gone1", "stays"} <= {x["id"] for x in client.get("/me/outlines", headers=riya).json()["items"]}      # the second one was really saved
    for path in (f"/me/series/{s}", f"/me/research/{r}", "/me/outlines/gone1"):
        assert client.delete(path, headers=fan).status_code == 404 and client.delete(path, headers=riya).status_code == 200 and client.delete(path, headers=riya).status_code == 404, path
    assert client.get(f"/series/{s}", headers=fan).status_code == 404
    a = client.post("/posts", headers=riya, json={"kind": "thought", "text": "Look at this"}).json()["id"]; b = client.post("/posts", headers=riya, json={"kind": "thought", "text": "It came from that"}).json()["id"]
    client.put(f"/posts/{b}/source", headers=riya, json={"fromPostId": a}); assert client.get(f"/posts/{a}/lineage", headers=riya).json()["reusedIn"] == [b]
    q = client.post("/posts", headers=riya, json={"kind": "thought", "text": "Only for me", "audience": "quiet"}).json()["id"]
    assert client.post(f"/posts/{q}/review-request", headers=riya, json={"reviewer": me["handle"]}).status_code == 409      # they couldn't open it
    rid = client.post(f"/posts/{a}/review-request", headers=riya, json={"reviewer": me["handle"]}).json()["id"]
    assert [x["with"] for x in client.get("/me/reviews", headers=fan).json()["toMe"] if x["id"] == rid]
    with SessionLocal() as db: k = [x.key for x in db.query(M.KV).filter_by(ns="ctool") if x.key.startswith("rev:") and rid in str(x.value)]
    assert len(k) == 1 and has_part(k[0], {"usr_riya"}) and has_part(k[0], {me["id"]})
