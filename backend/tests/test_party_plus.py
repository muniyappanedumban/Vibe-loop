"""Party: join by code with the host's yes, invites that never tell who owns a number, people's own choice, admin limits."""
from app import config
from app.cache import cache
from app.config_resolver import BASE
from tests.conftest import login
from tests.test_v4 import upload
from tests.test_v6 import tok, recv_until
from tests.test_hush_media import MP4

def on(m, *keys):
    m.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in keys: m.setitem(BASE["features"], k, True)
    cache.clear()

def start(client, riya):
    v = upload(client, riya, "clip.mp4", MP4, durationSec=20)
    pid = client.post("/posts", headers=riya, json={"kind": "motion", "text": "one", "mediaUrl": v["url"]}).json()["id"]
    with client.websocket_connect(f"/ws?token={tok(riya)}") as wr:
        wr.receive_json(); wr.send_json({"type": "party.start", "convId": "cv_u1", "postId": pid}); recv_until(wr, "party.state")

def test_off_by_default(client, riya):
    assert all(BASE["features"][k] is False for k in ("partyJoin", "partyInvite", "partyRaji", "partyTalk", "partyWindow"))
    assert client.post("/party/join", headers=riya, json={"code": "ABCDEFG"}).status_code == 404

def test_code_waiting_room_and_host_tools(client, riya, monkeypatch):
    on(monkeypatch, "partyJoin"); start(client, riya)
    code = client.post("/conv/cv_u1/party/code", headers=riya).json()["code"]
    u4 = login(client, "u4@demo.vibeloop.app")
    assert client.get("/conv/cv_u1/party", headers=u4).status_code == 404
    assert client.post("/party/join", headers=u4, json={"code": code}).json()["state"] == "waiting"
    w = client.get("/conv/cv_u1/party/waiting", headers=riya).json(); assert [x["id"] for x in w["waiting"]] == ["u4"]
    assert client.get("/conv/cv_u1/party/waiting", headers=u4).status_code == 403
    assert client.post("/conv/cv_u1/party/admit", headers=riya, json={"userId": "u4"}).json()["ok"]
    assert client.get("/conv/cv_u1/party", headers=u4).json()["guests"] == ["u4"]
    client.post("/conv/cv_u1/party/lock", headers=riya, json={"on": True})
    u2 = login(client, "u2@demo.vibeloop.app")
    assert client.post("/party/join", headers=u2, json={"code": code}).status_code == 403
    client.post("/conv/cv_u1/party/remove", headers=riya, json={"userId": "u4"})
    assert client.get("/conv/cv_u1/party", headers=u4).status_code == 404

def test_invites_and_limits(client, riya, admin, monkeypatch):
    on(monkeypatch, "partyInvite"); start(client, riya)
    u4 = login(client, "u4@demo.vibeloop.app")
    assert client.post("/conv/cv_u1/party/invite", headers=riya, json={"phone": "+919999999999"}).json() == {"sent": True}   # nobody: same answer
    client.put("/me/party/prefs", headers=u4, json={"invite": "nobody"})
    assert client.post("/conv/cv_u1/party/invite", headers=riya, json={"userId": "u4"}).json() == {"sent": True}
    assert client.get("/me/party/invites", headers=u4).json()["invites"] == []      # nobody may invite u4: still "sent"
    client.put("/me/party/prefs", headers=u4, json={"invite": "everyone"})
    client.post("/conv/cv_u1/party/invite", headers=riya, json={"userId": "u4"})
    assert [i["convId"] for i in client.get("/me/party/invites", headers=u4).json()["invites"]] == ["cv_u1"]
    assert client.post("/me/party/invites/cv_u1", headers=u4, json={"yes": True}).json()["convId"] == "cv_u1"
    lim = client.get("/admin/party/limits", headers=admin).json()["limits"]; assert lim == {"maxPeople": 8, "maxParties": 2000}
    r = client.put("/admin/party/limits", headers=admin, json={"limits": {**lim, "maxPeople": 3}, "was": lim, "reason": "small parties"})
    assert r.json()["limits"]["maxPeople"] == 3
    u2 = login(client, "u2@demo.vibeloop.app"); client.put("/me/party/prefs", headers=u2, json={"invite": "everyone"})
    client.post("/conv/cv_u1/party/invite", headers=riya, json={"userId": "u2"})
    assert client.post("/me/party/invites/cv_u1", headers=u2, json={"yes": True}).status_code == 409      # riya, u1, u4 = 3

def test_people_chat_and_host_tools(client, riya, monkeypatch):
    on(monkeypatch, "partyJoin", "partyHost"); start(client, riya)
    u1 = login(client, "u1@demo.vibeloop.app"); u4 = login(client, "u4@demo.vibeloop.app")
    assert client.get("/conv/cv_u1/party/people", headers=u4).status_code == 404
    code = client.post("/conv/cv_u1/party/code", headers=riya).json()["code"]; client.post("/party/join", headers=u4, json={"code": code})
    client.post("/conv/cv_u1/party/admit", headers=riya, json={"userId": "u4"})
    ppl = {p["id"]: p for p in client.get("/conv/cv_u1/party/people", headers=u4).json()["people"]}
    assert ppl["u4"]["guest"] and not ppl["u1"]["guest"] and [i for i, p in ppl.items() if p["host"]] not in ([], ["u4"], ["u1"])
    with client.websocket_connect(f"/ws?token={tok(u1)}") as w1, client.websocket_connect(f"/ws?token={tok(u4)}") as w4:
        w1.receive_json(); w4.receive_json()
        w1.send_json({"type": "party.say", "convId": "cv_u1", "text": "hi"}); assert recv_until(w1, "error")["code"] == "disabled"
        on(monkeypatch, "partyTalk")
        w1.send_json({"type": "party.say", "convId": "cv_u1", "text": " hi ", "re": {"name": "R", "text": "x", "no": 1}})
        got = recv_until(w4, "party.say"); assert got["text"] == "hi" and got["re"] == {"name": "R", "text": "x"} and got["userId"] == "u1"
        w1.send_json({"type": "party.sync", "convId": "cv_u1", "playing": True, "pos": 5}); assert recv_until(w1, "error")["code"] == "forbidden"
        assert client.post("/conv/cv_u1/party/control", headers=u1, json={"on": True}).status_code == 403
        assert client.post("/conv/cv_u1/party/control", headers=riya, json={"on": True}).json()["ok"]
        w1.send_json({"type": "party.sync", "convId": "cv_u1", "playing": True, "pos": 5})
        while (s := recv_until(w4, "party.sync")["state"])["pos"] < 5: pass
        assert s["playing"]
        client.post("/conv/cv_u1/party/mute-all", headers=riya, json={"on": True})
        w1.send_json({"type": "party.say", "convId": "cv_u1", "text": "hello"}); assert "muted" in recv_until(w1, "error")["message"]
        client.post("/conv/cv_u1/party/mute-all", headers=riya, json={"on": False}); client.post("/edges/block/u1", headers=u4).raise_for_status()
        w1.send_json({"type": "party.say", "convId": "cv_u1", "text": "not for u4"}); assert recv_until(w1, "party.say")["text"] == "not for u4"
        w1.send_json({"type": "party.react", "convId": "cv_u1", "moji": 7})
        seen = [];
        while not seen or seen[-1]["type"] != "party.react": seen.append(w4.receive_json())
        assert not [e for e in seen if e["type"] == "party.say"]
    assert client.post("/conv/cv_u1/party/leave", headers=u4).json()["ok"]; assert client.get("/conv/cv_u1/party", headers=u4).status_code == 404

def test_the_position_moves_on_by_itself():
    from app import models as M
    from app.party_plus import shown
    assert shown({"pos": 5.0, "at": M.now_ms() - 10_000, "playing": True})["pos"] >= 15; assert shown({"pos": 5.0, "at": 1, "playing": False})["pos"] == 5.0

def test_party_break_host_only(client, riya, monkeypatch):
    """vl6 preview idea 23 partyBreak (OFF): the host calls a break; the party pauses and everyone sees when it ends; 0 ends it."""
    assert BASE["features"]["partyBreak"] is False
    start(client, riya)
    assert client.post("/conv/cv_u1/party/break", headers=riya, json={"minutes": 5}).status_code == 404
    on(monkeypatch, "watchParty", "partyBreak")
    u1 = login(client, "u1@demo.vibeloop.app")
    assert client.post("/conv/cv_u1/party/break", headers=u1, json={"minutes": 5}).status_code in (403, 404)
    assert client.post("/conv/cv_u1/party/break", headers=riya, json={"minutes": 20}).status_code == 422
    r = client.post("/conv/cv_u1/party/break", headers=riya, json={"minutes": 5}).json(); assert r["breakUntil"] > 0
    st = client.get("/conv/cv_u1/party", headers=riya).json(); assert st["breakUntil"] == r["breakUntil"] and st["playing"] is False
    assert client.post("/conv/cv_u1/party/break", headers=riya, json={"minutes": 0}).json()["breakUntil"] == 0

def test_party_highlights_count_reactions(client, riya, monkeypatch):
    """vl6 preview idea 24 partyHighlights (OFF): reactions are counted per 10 s of the video only while the switch is on."""
    assert BASE["features"]["partyHighlights"] is False
    start(client, riya); on(monkeypatch, "watchParty")
    with client.websocket_connect(f"/ws?token={tok(riya)}") as w:
        w.receive_json(); w.send_json({"type": "party.react", "convId": "cv_u1", "moji": 1})
        w.send_json({"type": "party.say", "convId": "cv_u1", "text": "x"}); w.receive_json()
    assert not client.get("/conv/cv_u1/party", headers=riya).json().get("peaks")
    on(monkeypatch, "partyHighlights")
    with client.websocket_connect(f"/ws?token={tok(riya)}") as w:
        w.receive_json()
        for _ in range(3): w.send_json({"type": "party.react", "convId": "cv_u1", "moji": 1})
        w.send_json({"type": "party.say", "convId": "cv_u1", "text": "x"}); w.receive_json()
    assert client.get("/conv/cv_u1/party", headers=riya).json()["peaks"] == {"0": 3}
