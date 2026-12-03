"""Add-ons batch 11 (Glow): Playlist Pins, Two-Truths Game, Bucket Board, Throwback Thursday, Vibe Swap, Shoutout Swap — plus switches."""
from sqlalchemy import select
from tests.conftest import login
from app.db import SessionLocal
from app import models as M
from app.addons.routes_addons_b11 import B11SwapPair

DAY = 86_400_000
def u(c, id): return login(c, f"{id}@demo.vibeloop.app")
def cfg(client, admin, body): r = client.put("/admin/config/base", json=body, headers=admin); assert r.status_code == 200, r.text
def off(client, admin, key): cfg(client, admin, {"addons": {"glow": {key: False}}})

def db_do(fn):
    db = SessionLocal()
    try: r = fn(db); db.commit(); return r
    finally: db.close()

def test_playlist_pins(client, riya, admin):
    bad = {"url": "http://open.spotify.com/track/abc", "title": "Song", "mood": "chill"}
    assert client.post("/addons/b11/pins", headers=riya, json=bad).status_code == 400  # not https
    assert client.post("/addons/b11/pins", headers=riya, json={**bad, "url": "https://evil.example.com/x"}).status_code == 400
    assert client.post("/addons/b11/pins", headers=riya, json={**bad, "url": "https://open.spotify.com/track/abc", "mood": "angry"}).status_code == 400
    assert client.post("/addons/b11/pins", headers=riya, json={**bad, "title": ""}).status_code == 422
    p = client.post("/addons/b11/pins", headers=riya, json={"url": "https://open.spotify.com/track/abc", "title": "Kesariya", "artist": "Arijit", "mood": "romantic"})
    assert p.status_code == 200, p.text; p = p.json()
    assert client.post(f"/addons/b11/pins/{p['id']}/save", headers=riya).status_code == 400  # own pin
    o = u(client, "u1")
    assert client.post(f"/addons/b11/pins/{p['id']}/save", headers=o).json()["saved"] is True
    assert [x["id"] for x in client.get("/addons/b11/pins/saved", headers=o).json()] == [p["id"]]
    top = client.get("/addons/b11/pins/top", headers=o).json(); assert top[0]["id"] == p["id"] and top[0]["weekSaves"] == 1
    assert client.get("/addons/b11/pins?mood=romantic", headers=o).json()["pins"][0]["id"] == p["id"]
    assert client.delete(f"/addons/b11/pins/{p['id']}", headers=o).status_code == 404  # not the owner
    cfg(client, admin, {"addons": {"glow": {"playlistPinsPerDay": 1}}})
    assert client.post("/addons/b11/pins", headers=riya, json={"url": "https://youtu.be/xyz", "title": "Two", "mood": "hype"}).status_code == 429
    assert client.delete(f"/admin/addons/b11/pins/{p['id']}", headers=riya).status_code == 403
    off(client, admin, "playlistPins"); assert client.get("/addons/b11/pins", headers=riya).status_code == 403

def test_two_truths(client, riya, admin):
    assert client.post("/addons/b11/truths", headers=riya, json={"statements": ["a b c", "d e f"], "lie": 0}).status_code == 422
    assert client.post("/addons/b11/truths", headers=riya, json={"statements": ["Same one", "same one", "Other"], "lie": 0}).status_code == 400
    g = client.post("/addons/b11/truths", headers=riya, json={"statements": ["I met a tiger", "I can juggle", "I hate chai"], "lie": 2}).json()
    assert g["lie"] == 2  # the author sees it
    o, stranger = u(client, "u1"), u(client, "u2")
    db_do(lambda db: db.add(M.Edge(user_id="u1", kind="follow", target="usr_riya")))
    seen = client.get(f"/addons/b11/truths/{g['id']}", headers=o).json(); assert seen["lie"] is None and seen["counts"] is None
    assert client.get(f"/addons/b11/truths/{g['id']}", headers=stranger).status_code == 404  # not a follower
    assert client.post(f"/addons/b11/truths/{g['id']}/guess", headers=stranger, json={"pick": 1}).status_code == 404
    assert client.post(f"/addons/b11/truths/{g['id']}/guess", headers=riya, json={"pick": 2}).status_code == 400
    assert client.post(f"/addons/b11/truths/{g['id']}/guess", headers=o, json={"pick": 3}).status_code == 422
    assert client.post(f"/addons/b11/truths/{g['id']}/reveal", headers=o).status_code == 403
    cfg(client, admin, {"addons": {"glow": {"twoTruthsRevealAt": 1}}})
    r = client.post(f"/addons/b11/truths/{g['id']}/guess", headers=o, json={"pick": 2}).json()
    assert r["revealed"] and r["lie"] == 2 and r["gotIt"] is True and r["counts"] == [0, 0, 1]
    assert client.post(f"/addons/b11/truths/{g['id']}/guess", headers=o, json={"pick": 1}).status_code == 409
    assert any(x["id"] == g["id"] for x in client.get("/addons/b11/truths", headers=o).json())
    assert client.delete(f"/addons/b11/truths/{g['id']}", headers=o).status_code == 403
    off(client, admin, "twoTruths"); assert client.get("/addons/b11/truths", headers=riya).status_code == 403

def test_bucket_board(client, riya, admin):
    assert client.post("/addons/b11/bucket", headers=riya, json={"text": "x"}).status_code == 422
    i = client.post("/addons/b11/bucket", headers=riya, json={"text": "See the northern lights"}).json()
    assert client.post("/addons/b11/bucket", headers=riya, json={"text": "see the Northern Lights"}).status_code == 409
    friend, stranger = u(client, "u1"), u(client, "u2")
    assert client.post(f"/addons/b11/bucket/{i['id']}/metoo", headers=stranger).status_code == 403  # friends only
    assert client.post(f"/addons/b11/bucket/{i['id']}/metoo", headers=riya).status_code == 400
    assert client.post(f"/addons/b11/bucket/{i['id']}/metoo", headers=friend).json()["meToo"] == 1
    assert any(x["id"] == i["id"] for x in client.get("/addons/b11/bucket/friends", headers=friend).json())
    assert client.get("/addons/b11/bucket", headers=riya).json()["items"][0]["meTooBy"][0]["id"] == "u1"
    db_do(lambda db: db.add_all([M.MediaFile(id="b11ph", owner_id="usr_riya", mime="image/jpeg", size=10, kind="image"),
                                 M.MediaFile(id="b11other", owner_id="u1", mime="image/jpeg", size=10, kind="image")]))
    assert client.post(f"/addons/b11/bucket/{i['id']}/done", headers=riya, json={"photoUrl": "/media/b11other.jpg"}).status_code == 400
    assert client.post(f"/addons/b11/bucket/{i['id']}/done", headers=riya, json={"photoUrl": "https://x.com/a.jpg"}).status_code == 422
    assert client.post(f"/addons/b11/bucket/{i['id']}/done", headers=friend, json={"photoUrl": "/media/b11ph.jpg"}).status_code == 404
    d = client.post(f"/addons/b11/bucket/{i['id']}/done", headers=riya, json={"photoUrl": "/media/b11ph.jpg"}).json()
    assert d["done"] and d["photoUrl"] == "/media/b11ph.jpg"
    assert db_do(lambda db: db.get(M.MediaFile, "b11ph").public) is True
    assert client.get("/addons/b11/bucket/user/usr_riya", headers=stranger).json()["done"] == 1
    off(client, admin, "bucketBoard"); assert client.get("/addons/b11/bucket", headers=riya).status_code == 403

def test_throwback_thursday(client, riya, admin):
    assert client.get("/addons/b11/throwback", headers=riya).json()["prompt"] is None
    assert client.post("/admin/addons/b11/throwback", headers=riya, json={"text": "Your first ever post"}).status_code == 403
    pr = client.post("/admin/addons/b11/throwback", headers=admin, json={"text": "Your oldest food post"}).json()
    assert client.post("/admin/addons/b11/throwback", headers=admin, json={"text": "Another one this week"}).status_code == 409
    mine = db_do(lambda db: db.scalar(select(M.Post.id).where(M.Post.author_id == "usr_riya", M.Post.hidden == False)))  # noqa: E712
    other = db_do(lambda db: db.scalar(select(M.Post.id).where(M.Post.author_id == "u1")))
    assert client.post(f"/addons/b11/throwback/{pr['id']}/entry", headers=riya, json={"postId": mine, "caption": "Old times"}).status_code == 400  # too new
    def age(db): db.get(M.Post, mine).at -= 400 * DAY
    db_do(age)
    assert any(p["id"] == mine for p in client.get("/addons/b11/throwback-posts", headers=riya).json())
    if other: assert client.post(f"/addons/b11/throwback/{pr['id']}/entry", headers=riya, json={"postId": other, "caption": "Not mine"}).status_code == 404
    e = client.post(f"/addons/b11/throwback/{pr['id']}/entry", headers=riya, json={"postId": mine, "caption": "Where it all began"})
    assert e.status_code == 200, e.text
    now = client.get("/addons/b11/throwback", headers=u(client, "u1")).json()
    assert now["prompt"]["id"] == pr["id"] and now["entries"][0]["post"]["id"] == mine
    off(client, admin, "throwbackThursday"); assert client.get("/addons/b11/throwback", headers=riya).status_code == 403

def test_vibe_swap(client, riya, admin):
    o = u(client, "u1")
    assert client.post("/addons/b11/swap/rec", headers=riya, json={"kind": "song", "title": "x"}).status_code == 404  # no partner yet
    assert client.post("/admin/addons/b11/swap/pair", headers=admin, json={}).status_code == 409  # nobody opted in
    assert client.post("/addons/b11/swap/join", headers=riya).json()["ok"]
    assert client.post("/addons/b11/swap/join", headers=o).json()["ok"]
    assert client.post("/admin/addons/b11/swap/pair", headers=riya, json={}).status_code == 403
    r = client.post("/admin/addons/b11/swap/pair", headers=admin, json={}).json(); assert r["pairs"] == 1
    assert client.post("/admin/addons/b11/swap/pair", headers=admin, json={}).status_code == 409
    assert client.post("/addons/b11/swap/rec", headers=riya, json={"kind": "weird", "title": "x"}).status_code == 400
    assert client.post("/addons/b11/swap/rec", headers=riya, json={"kind": "film", "title": "x", "url": "javascript:alert(1)"}).status_code == 400
    a = client.post("/addons/b11/swap/rec", headers=riya, json={"kind": "film", "title": "Lunchbox", "note": "Quiet and lovely"}).json()
    assert a["partner"]["id"] == "u1" and a["theirs"] is None
    assert client.get("/addons/b11/swap", headers=o).json()["pair"]["theirs"] is None  # locked until both send
    b = client.post("/addons/b11/swap/rec", headers=o, json={"kind": "song", "title": "Kun Faya Kun"}).json()
    assert b["complete"] and b["theirs"]["title"] == "Lunchbox"
    assert client.post("/addons/b11/swap/join", headers=riya).json()["month"] != a["month"]  # paired → next month
    assert db_do(lambda db: len(db.scalars(select(B11SwapPair)).all())) == 1
    off(client, admin, "vibeSwap"); assert client.get("/addons/b11/swap", headers=riya).status_code == 403

def test_shoutout_swap(client, riya, admin):
    o = u(client, "u3")
    assert client.post("/addons/b11/shoutouts", headers=riya, json={"to": "usr_riya"}).status_code == 400
    assert client.post("/addons/b11/shoutouts", headers=riya, json={"to": "nobody-here"}).status_code == 404
    assert any(m["user"]["id"] == "u3" for m in client.get("/addons/b11/shoutouts/matches", headers=riya).json())
    s = client.post("/addons/b11/shoutouts", headers=riya, json={"to": "u3", "note": "Collab week?"}).json()
    assert client.post("/addons/b11/shoutouts", headers=riya, json={"to": "u3"}).status_code == 409
    assert client.post(f"/addons/b11/shoutouts/{s['id']}", headers=riya, json={"action": "accept"}).status_code == 403
    assert client.post(f"/addons/b11/shoutouts/{s['id']}", headers=u(client, "u2"), json={"action": "accept"}).status_code == 404
    assert client.post(f"/addons/b11/shoutouts/{s['id']}", headers=o, json={"action": "yes"}).status_code == 422
    assert client.post(f"/addons/b11/shoutouts/{s['id']}", headers=o, json={"action": "done"}).status_code == 409
    assert client.post(f"/addons/b11/shoutouts/{s['id']}", headers=o, json={"action": "accept"}).json()["status"] == "accepted"
    assert client.post(f"/addons/b11/shoutouts/{s['id']}", headers=riya, json={"action": "done"}).json()["status"] == "accepted"
    assert client.post(f"/addons/b11/shoutouts/{s['id']}", headers=o, json={"action": "done"}).json()["status"] == "done"
    cfg(client, admin, {"addons": {"glow": {"shoutoutRangePct": 5}}})
    def many(db): db.add_all([M.Edge(user_id=f"m{i}", kind="follow", target="u4") for i in range(12)])
    db_do(many)
    assert client.post("/addons/b11/shoutouts", headers=riya, json={"to": "u4"}).status_code == 400  # out of range
    off(client, admin, "shoutoutSwap"); assert client.get("/addons/b11/shoutouts", headers=riya).status_code == 403

def test_admin_overview(client, riya, admin):
    assert client.get("/admin/addons/b11", headers=riya).status_code == 403
    r = client.get("/admin/addons/b11", headers=admin).json()
    assert r["module"] == "glow" and len(r["items"]) == 6 and all(i["flag"].startswith("addons.glow.") for i in r["items"])
