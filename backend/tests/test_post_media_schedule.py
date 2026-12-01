"""Multi-photo posts (ordered media list, own uploads, admin cap) + scheduled posts (author-only until live)."""
from app import models as M
from app.db import SessionLocal
from app.routes_schedule import publish_due

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
MIN = 60_000


def up(client, h, n=1):
    return [client.post("/media", files={"file": (f"i{i}.png", PNG + bytes([i]))}, headers=h).json()["url"] for i in range(n)]


def viewer(client):
    r = client.post("/auth/signup", json={"email": "view@b.co", "birthDate": "1995-05-05", "password": "Strong1pass", "name": "Viewer", "handle": "viewer1"}); assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def post(client, h, **k):
    return client.post("/posts", headers=h, json={"kind": "photo", "text": "hello world", **k})


def test_multi_photo_order_and_validation(client, riya, admin):
    urls = up(client, riya, 3)
    r = post(client, riya, media=[{"url": u} for u in reversed(urls)]); assert r.status_code == 200, r.text
    p = r.json()
    assert [m["url"] for m in p["media"]] == list(reversed(urls)) and p["kind"] == "carousel" and p["mediaUrl"] == urls[-1]
    assert all(m["kind"] == "image" for m in p["media"]) and p["slides"] == 3
    # duplicate, someone else's upload, unknown file
    assert post(client, riya, media=[{"url": urls[0]}, {"url": urls[0]}]).status_code == 400
    other = up(client, admin)[0]
    assert post(client, riya, media=[{"url": other}]).status_code == 400
    assert post(client, riya, media=[{"url": "/media/nope.png"}]).status_code == 400
    assert post(client, riya, media=[{"url": "http://evil/x.png"}]).status_code == 422
    # admin cap
    assert client.put("/admin/config/base", json={"limits": {"maxPhotosPerPost": 2}}, headers=admin).status_code == 200
    assert post(client, riya, media=[{"url": u} for u in urls]).status_code == 400
    # viewer sees order in feed
    v = viewer(client)
    items = client.get("/feed?mode=fresh", headers=v).json()["items"]
    mine = next(i for i in items if i["id"] == p["id"])
    assert [m["url"] for m in mine["media"]] == list(reversed(urls))


def test_schedule_hidden_until_live(client, riya):
    v = viewer(client)
    now = M.now_ms()
    assert post(client, riya, publishAt=now + 10_000).status_code == 400          # too soon
    assert post(client, riya, publishAt=now + 31 * 86_400_000).status_code == 400  # > 30 days
    r = post(client, riya, text="future drop", publishAt=now + 5 * MIN); assert r.status_code == 200, r.text
    p = r.json(); assert p["scheduled"] and p["publishAt"]
    pid = p["id"]
    # hidden from others everywhere
    assert pid not in [i["id"] for i in client.get("/feed?mode=fresh", headers=v).json()["items"]]
    assert pid not in [i["id"] for i in client.get("/users/usr_riya/posts", headers=v).json()["items"]]
    assert pid not in [i["id"] for i in client.get("/search?q=future", headers=v).json()["posts"]]
    assert client.get(f"/posts/{pid}/comments", headers=v).status_code == 404
    assert client.post(f"/posts/{pid}/react", json={"key": "heart"}, headers=v).status_code == 404
    assert pid not in [i["id"] for i in client.get("/bootstrap", headers=v).json()["social"]["posts"]]
    # only the author can manage it
    assert client.patch(f"/posts/{pid}/schedule", json={"publishAt": now + 10 * MIN}, headers=v).status_code == 404
    assert client.post(f"/posts/{pid}/publish-now", headers=v).status_code == 404
    lst = client.get("/posts/scheduled", headers=riya).json()
    assert [i["id"] for i in lst["items"]] == [pid] and lst["enabled"] and lst["maxDays"] == 30
    assert client.get("/posts/scheduled", headers=v).json()["items"] == []
    r = client.patch(f"/posts/{pid}/schedule", json={"publishAt": now + 20 * MIN}, headers=riya); assert r.status_code == 200 and r.json()["publishAt"] == now + 20 * MIN
    assert client.patch(f"/posts/{pid}/schedule", json={"publishAt": now - MIN}, headers=riya).status_code == 400
    # publish now → visible + author notified
    r = client.post(f"/posts/{pid}/publish-now", headers=riya); assert r.status_code == 200 and not r.json()["scheduled"]
    assert pid in [i["id"] for i in client.get("/feed?mode=fresh", headers=v).json()["items"]]
    assert client.post(f"/posts/{pid}/publish-now", headers=riya).status_code == 404
    db = SessionLocal()
    try: assert db.query(M.Notice).filter(M.Notice.user_id == "usr_riya", M.Notice.title == "Your scheduled post is live").count() == 1
    finally: db.close()


def test_due_posts_publish_and_cancel(client, riya, admin):
    v = viewer(client)
    now = M.now_ms()
    a = post(client, riya, text="auto", publishAt=now + 2 * MIN).json()["id"]
    b = post(client, riya, text="cancel me", publishAt=now + 2 * MIN).json()["id"]
    assert client.delete(f"/posts/{b}/schedule", headers=riya).status_code == 200
    assert client.get("/admin/scheduled-posts", headers=admin).json()["items"][0]["id"] == a
    assert client.get("/admin/scheduled-posts", headers=riya).status_code == 403
    db = SessionLocal()
    try:
        db.get(M.Post, a).publish_at = now - 1; db.commit()
        assert publish_due(db) == 1 and publish_due(db) == 0
    finally: db.close()
    ids = [i["id"] for i in client.get("/feed?mode=fresh", headers=v).json()["items"]]
    assert a in ids and b not in ids
    assert client.get("/posts/scheduled", headers=riya).json()["items"] == []


def test_schedule_switch_off(client, riya, admin):
    assert client.put("/admin/config/base", json={"defaults": {"glow": {"schedulePosts": False}}}, headers=admin).status_code == 200
    r = post(client, riya, publishAt=M.now_ms() + 5 * MIN); assert r.status_code == 403
    assert post(client, riya).status_code == 200


def test_post_detail_guard(client, riya):
    v = viewer(client)
    pid = post(client, riya, text="later", publishAt=M.now_ms() + 5 * MIN).json()["id"]
    assert client.get(f"/posts/{pid}", headers=riya).json()["scheduled"] is True
    assert client.get(f"/posts/{pid}", headers=v).status_code == 404
    assert client.get("/posts/nope", headers=v).status_code == 404
