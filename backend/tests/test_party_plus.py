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
    assert all(BASE["features"][k] is False for k in ("partyJoin", "partyInvite", "partyRaji"))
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
