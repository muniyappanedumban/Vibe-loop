# GIFs from uploads only (EM-12-017): own uploads, tag search, shared pack needs a moderator.
import base64
from tests.test_v4 import upload
from tests.conftest import login
from app.config_resolver import BASE

GIF = base64.b64decode("R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAICRAEAOw==")

def test_off_by_default(client, riya):
    assert client.get("/gifs", headers=riya).status_code == 404

def test_gif_flow(client, riya, admin, monkeypatch):
    monkeypatch.setitem(BASE["features"], "gifLibrary", True)
    g = upload(client, riya, "dance.gif", GIF)
    assert client.post("/gifs", headers=admin, json={"url": g["url"]}).status_code == 404              # not your upload
    r = client.post("/gifs", headers=riya, json={"url": g["url"], "tags": ["Dance", "party"], "share": True}); assert r.status_code == 200, r.text
    gid = r.json()["id"]; assert r.json()["shared"] == "pending"
    assert client.post("/gifs", headers=riya, json={"url": g["url"]}).status_code == 409
    assert [x["id"] for x in client.get("/gifs?q=dan", headers=riya).json()["mine"]] == [gid]
    assert client.get("/gifs?q=dan", headers=admin).json()["shared"] == []                               # not approved yet
    assert client.post(f"/admin/gifs/{gid}/review", headers=riya, json={"approve": True}).status_code in (401, 403)
    assert any(x["id"] == gid for x in client.get("/admin/gifs/pending", headers=admin).json())
    assert client.post(f"/admin/gifs/{gid}/review", headers=admin, json={"approve": True}).json()["shared"] == "approved"
    assert [x["id"] for x in client.get("/gifs?q=party", headers=admin).json()["shared"]] == [gid]
    assert client.get(g["url"]).status_code == 200
    u1 = login(client, "u1@demo.vibeloop.app")   # someone else can send riya's approved GIF in a chat
    r = client.post("/conv/cv_u1/messages", headers=u1, json={"text": "", "kind": "file", "attachment": {"url": g["url"]}}); assert r.status_code == 200, r.text
    rejected = upload(client, riya, "x.gif", GIF); rid = client.post("/gifs", headers=riya, json={"url": rejected["url"], "share": True}).json()["id"]
    assert client.post("/conv/cv_u1/messages", headers=u1, json={"text": "", "attachment": {"url": rejected["url"]}}).status_code == 400   # pending: not sendable by others
    assert client.delete(f"/gifs/{gid}", headers=riya).status_code == 200
    assert client.get("/gifs", headers=admin).json()["shared"] == []
