# Blink Chains, Canvas posts, Personas, Watch-party.
from tests.conftest import login
from tests.test_v4 import upload
from tests.test_v6 import tok, recv_until
from tests.test_hush_media import MP4
def u(c, id): return login(c, f"{id}@demo.vibeloop.app")
M4A = b"\x00\x00\x00\x18ftypM4A \x00\x00\x00\x00M4A mp42isom" + b"\x00" * 64

def test_blink_chain(client, riya):
    root = client.post("/sparks", headers=riya, json={"text": "chai spots", "chainOpen": True}).json(); assert root["chainOpen"]
    shut = client.post("/sparks", headers=riya, json={"text": "solo"}).json()
    u1, u2 = u(client, "u1"), u(client, "u2")
    assert client.post("/sparks", headers=u1, json={"text": "nope", "chainOf": shut["id"]}).status_code == 403  # not open
    f = client.post("/sparks", headers=u1, json={"text": "mine: Annapoorna", "chainOf": root["id"]}).json(); assert f["chainId"] == root["id"]
    assert client.post("/sparks", headers=u2, json={"text": "x", "chainOf": root["id"]}).status_code == 403  # not a friend/follower
    ch = client.get(f"/chains/{f['id']}", headers=riya).json(); assert [x["id"] for x in ch["frames"]] == [root["id"], f["id"]]
    assert client.post(f"/chains/{root['id']}/close", headers=riya).json()["ok"]
    assert client.post("/sparks", headers=u1, json={"text": "late", "chainOf": root["id"]}).status_code == 403

def test_canvas_post(client, riya):
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "layers"}).json()["id"]
    a = upload(client, riya, "song.m4a", M4A, durationSec=30)
    p = client.put(f"/posts/{pid}/canvas", headers=riya, json={"audio": {"url": a["url"], "title": "my hum"}, "caption": {"text": "Monday mood", "color": "#FFC23D", "y": 0.2}}).json()
    assert p["canvas"]["audio"]["title"] == "my hum" and p["canvas"]["caption"]["color"] == "#FFC23D"
    assert client.put(f"/posts/{pid}/canvas", headers=u(client, "u1"), json={}).status_code == 404
    assert client.put(f"/posts/{pid}/canvas", headers=riya, json={"caption": {"text": "x", "color": "red"}}).status_code == 400

def test_personas(client, riya):
    p = client.put("/me/personas", headers=riya, json={"close": {"name": "Riyu", "bio": "chai gang only"}, "work": {"name": "Riya K. (Creator)", "bio": "Bookings: DM"}, "workIds": ["u2"]}).json()
    assert p["close"]["name"] == "Riyu" and p["workIds"] == ["u2"]
    assert client.get("/users/usr_riya/face", headers=u(client, "u1")).json()["face"] == "close"   # Inner Circle
    assert client.get("/users/usr_riya/face", headers=u(client, "u2")).json()["name"] == "Riya K. (Creator)"
    assert client.get("/users/usr_riya/face", headers=u(client, "u4")).json()["face"] == "public"

def test_watch_party(client, riya):
    v = upload(client, riya, "clip.mp4", MP4, durationSec=20)
    pid = client.post("/posts", headers=riya, json={"kind": "motion", "text": "sunset", "mediaUrl": v["url"]}).json()["id"]
    a1 = u(client, "u1")
    with client.websocket_connect(f"/ws?token={tok(a1)}") as w1, client.websocket_connect(f"/ws?token={tok(riya)}") as wr:
        w1.receive_json(); wr.receive_json()
        wr.send_json({"type": "party.start", "convId": "cv_u1", "postId": pid})
        assert recv_until(wr, "party.state")["state"]["postId"] == pid
        st = recv_until(w1, "party.start")["state"]; assert st["mediaUrl"] == v["url"] and st["playing"] is True      # it plays from the start, for both
        wr.send_json({"type": "party.sync", "convId": "cv_u1", "playing": True, "pos": 4.5})
        e = recv_until(w1, "party.sync"); assert e["state"]["playing"] and 4.5 <= e["state"]["pos"] < 60
        wr.send_json({"type": "party.sync", "convId": "cv_u1", "playing": False, "pos": 7.0})          # pause reaches the other phone at the same place
        e = recv_until(w1, "party.sync"); assert e["state"]["playing"] is False and e["state"]["pos"] == 7.0
        wr.send_json({"type": "party.sync", "convId": "cv_u1", "playing": True, "pos": 7.0}); assert recv_until(w1, "party.sync")["state"]["playing"] is True
        w1.send_json({"type": "party.react", "convId": "cv_u1", "moji": 42}); assert recv_until(wr, "party.react")["moji"] == 42
        assert 4.5 <= client.get("/conv/cv_u1/party", headers=a1).json()["pos"] < 60
        wr.send_json({"type": "party.end", "convId": "cv_u1"}); recv_until(w1, "party.end")
    assert client.get("/conv/cv_u1/party", headers=a1).json() is None

def test_watch_party_host_tools(client, riya, monkeypatch):
    from app import config
    from app.cache import cache
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "partyHost", True); cache.clear()
    v = upload(client, riya, "clip.mp4", MP4, durationSec=20)
    pid = client.post("/posts", headers=riya, json={"kind": "motion", "text": "one", "mediaUrl": v["url"]}).json()["id"]
    p2 = client.post("/posts", headers=riya, json={"kind": "motion", "text": "two", "mediaUrl": v["url"]}).json()["id"]
    a1 = u(client, "u1")
    with client.websocket_connect(f"/ws?token={tok(a1)}") as w1, client.websocket_connect(f"/ws?token={tok(riya)}") as wr:
        w1.receive_json(); wr.receive_json()
        wr.send_json({"type": "party.start", "convId": "cv_u1", "postId": pid}); recv_until(wr, "party.state")
        w1.send_json({"type": "party.sync", "convId": "cv_u1", "playing": True, "pos": 3}); assert recv_until(w1, "error")["message"] == "Only the host can do that"
        wr.send_json({"type": "party.next", "convId": "cv_u1", "postId": p2}); assert recv_until(wr, "party.state")["state"]["next"] == [p2]
        wr.send_json({"type": "party.start", "convId": "cv_u1", "postId": p2}); s = recv_until(wr, "party.state")["state"]
        assert s["postId"] == p2 and s["next"] == []
        wr.send_json({"type": "party.end", "convId": "cv_u1"}); recv_until(w1, "party.end")
