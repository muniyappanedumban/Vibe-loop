"""V7-CHAT: delete for me + per-chat media / files / links gallery."""
from tests.test_v4 import upload, real_zip
from tests.test_signature import u
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def test_hide_and_media_gallery(client, riya):
    u1 = u(client, "u1")
    img = upload(client, riya, "a.png", PNG)["url"]; doc = upload(client, riya, "plan.docx", real_zip(office=True))["url"]
    p = client.post("/conv/cv_u1/messages", headers=riya, json={"kind": "file", "text": "beach", "attachment": {"url": img}}).json()
    d = client.post("/conv/cv_u1/messages", headers=riya, json={"kind": "file", "text": "", "attachment": {"url": doc}}).json()
    l = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "see https://example.com/menu ok"}).json()
    t = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "plain"}).json()
    med = client.get("/conv/cv_u1/media?kind=media", headers=u1).json()["items"]; ids = [x["id"] for x in med]
    mp = next(x for x in med if x["id"] == p["id"]); assert mp["caption"] == "beach" and mp["attachment"]["kind"] == "image" and d["id"] not in ids
    fids = [x["id"] for x in client.get("/conv/cv_u1/media?kind=files", headers=u1).json()["items"]]
    assert d["id"] in fids and p["id"] not in fids
    links = client.get("/conv/cv_u1/media?kind=links", headers=u1).json()["items"]
    assert links[0]["id"] == l["id"] and links[0]["links"] == ["https://example.com/menu"]
    # delete for me: gone for u1 only
    assert client.post(f"/messages/{t['id']}/hide", headers=u1).json()["ok"]
    client.post(f"/messages/{p['id']}/hide", headers=u1)
    assert t["id"] not in [m["id"] for m in client.get("/conv/cv_u1/messages", headers=u1).json()]
    assert t["id"] in [m["id"] for m in client.get("/conv/cv_u1/messages", headers=riya).json()]
    assert p["id"] not in [x["id"] for x in client.get("/conv/cv_u1/media?kind=media", headers=u1).json()["items"]]
    assert p["id"] in [x["id"] for x in client.get("/conv/cv_u1/media?kind=media", headers=riya).json()["items"]]
    # not a member
    assert client.get("/conv/cv_u1/media", headers=u(client, "u2")).status_code == 404
    assert client.post(f"/messages/{t['id']}/hide", headers=u(client, "u2")).status_code in (403, 404)
