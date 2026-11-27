"""#97 Glow Live: switch, media-server plug, tokens (format + grants), audience, blocks, teens, comments, end, emergency stop."""
import jwt
from app import routes_live as L, models as M
from app.db import SessionLocal
from app.security import make_access

CFG = {"url": "wss://live.example.test", "apiKey": "APIkey123", "apiSecret": "s" * 32}

def person(uid, teen=False):
    with SessionLocal() as db:
        db.merge(M.User(id=uid, email=f"{uid}@t.example", handle=f"@{uid}", name=uid, role="user", password_hash="!x", hue=10, profile={"teen": True} if teen else {}))
        db.commit(); return {"Authorization": f"Bearer {make_access(db.get(M.User, uid))}"}

def on(c, admin, plug=True):
    assert c.put("/admin/config/base", headers=admin, json={"screens": {"Live": True}}).status_code == 200
    if plug: assert c.put("/admin/integrations", headers=admin, json={"livekit": CFG}).status_code == 200

def test_off_and_no_server(client, admin, riya):
    assert client.post("/live", json={"title": "Hello live"}, headers=riya).status_code == 403
    on(client, admin, plug=False)
    assert client.post("/live", json={"title": "Hello live"}, headers=riya).status_code == 503   # never fakes a broadcast

def test_tokens_audience_comments_end(client, admin, riya, monkeypatch):
    on(client, admin); closed = []
    monkeypatch.setattr(L, "close_room", lambda cfg, room: closed.append(room) or True)
    s = client.post("/live", json={"title": "Chai talk", "audience": "everyone"}, headers=riya).json()
    tok = jwt.decode(s["token"], CFG["apiSecret"], algorithms=["HS256"])
    assert tok["iss"] == CFG["apiKey"] and tok["video"]["room"] == f"live_{s['id']}" and tok["video"]["canPublish"] is True and tok["exp"] - tok["nbf"] <= 7200
    assert client.post("/live", json={"title": "Second one"}, headers=riya).status_code == 409
    v = person("usr_live_v")
    j = client.post(f"/live/{s['id']}/join", headers=v).json()
    assert jwt.decode(j["token"], CFG["apiSecret"], algorithms=["HS256"])["video"]["canPublish"] is False
    assert s["id"] in [x["id"] for x in client.get("/live", headers=v).json()]
    assert client.post(f"/live/{s['id']}/comments", json={"text": "Hi!"}, headers=v).status_code == 200
    assert [c["text"] for c in client.get(f"/live/{s['id']}/comments", headers=riya).json()] == ["Hi!"]
    assert client.post(f"/live/{s['id']}/viewers", json={"viewers": 12}, headers=v).status_code == 403
    assert client.post(f"/live/{s['id']}/viewers", json={"viewers": 12}, headers=riya).json()["peakViewers"] == 12
    assert client.post(f"/live/{s['id']}/end", headers=v).status_code == 403
    e = client.post(f"/live/{s['id']}/end", headers=riya).json(); assert e["status"] == "ended" and e["roomClosed"] and closed == [f"live_{s['id']}"]
    assert client.post(f"/live/{s['id']}/join", headers=v).status_code == 410

def test_followers_only_blocks_teens_and_emergency_stop(client, admin, riya, monkeypatch):
    on(client, admin); monkeypatch.setattr(L, "close_room", lambda cfg, room: True)
    assert client.post("/live", json={"title": "Teen live"}, headers=person("usr_live_t", teen=True)).status_code == 403
    s = client.post("/live", json={"title": "Fans only", "audience": "followers"}, headers=riya).json()
    v = person("usr_live_f")
    assert client.post(f"/live/{s['id']}/join", headers=v).status_code == 403
    with SessionLocal() as db: db.add(M.Edge(user_id="usr_live_f", kind="follow", target="usr_riya")); db.commit()
    assert client.post(f"/live/{s['id']}/join", headers=v).status_code == 200
    with SessionLocal() as db: db.add(M.Edge(user_id="usr_riya", kind="block", target="usr_live_f")); db.commit()
    assert client.post(f"/live/{s['id']}/join", headers=v).status_code == 404
    assert client.post(f"/admin/live/{s['id']}/stop", json={"reason": "unsafe content"}, headers=riya).status_code == 403
    st = client.post(f"/admin/live/{s['id']}/stop", json={"reason": "unsafe content"}, headers=admin).json(); assert st["status"] == "stopped"
    assert s["id"] in [x["id"] for x in client.get("/admin/live?status=stopped", headers=admin).json()]

def test_close_room_calls_the_media_server(monkeypatch):
    seen = {}
    class R: status_code = 200
    def post(url, json, timeout, headers): seen.update(url=url, body=json, auth=headers["Authorization"]); return R()
    import httpx; monkeypatch.setattr(httpx, "post", post)
    assert L.close_room(CFG, "live_x") is True
    assert seen["url"] == "https://live.example.test/twirp/livekit.RoomService/DeleteRoom" and seen["body"] == {"room": "live_x"}
    assert jwt.decode(seen["auth"][7:], CFG["apiSecret"], algorithms=["HS256"])["video"]["roomAdmin"] is True


def test_live_reactions(client, admin, riya, monkeypatch):
    """EM-13-078: fixed set, running totals, per-viewer rate limit, ended/blocked refused."""
    on(client, admin); monkeypatch.setattr(L, "close_room", lambda cfg, room: True)
    from app.ratelimit import limiter; limiter.reset()
    s = client.post("/live", json={"title": "React test"}, headers=riya).json()
    v = person("usr_live_r")
    for k in ("heart", "heart", "fire"): r = client.post(f"/live/{s['id']}/reactions", json={"key": k}, headers=v)
    assert r.json()["totals"]["heart"] == 2 and r.json()["totals"]["fire"] == 1
    assert client.post(f"/live/{s['id']}/reactions", json={"key": "poop"}, headers=v).status_code == 422
    codes = [client.post(f"/live/{s['id']}/reactions", json={"key": "clap"}, headers=v).status_code for _ in range(25)]
    assert 429 in codes                                                  # flood stopped
    assert client.get(f"/live/{s['id']}/reactions", headers=riya).json()["totals"]["clap"] == codes.count(200)
    client.post(f"/live/{s['id']}/end", headers=riya)
    assert client.post(f"/live/{s['id']}/reactions", json={"key": "wow"}, headers=v).status_code == 410
