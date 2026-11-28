from app import notes as N
from app.db import SessionLocal
from app import models as M

def test_notes(client, riya, admin):
    f = client.post("/me/notes/folders", json={"name": "Ideas"}, headers=riya).json()
    a = client.post("/me/notes", json={"title": "Reel idea", "body": "sunset loop", "tags": ["Reels", "todo"], "folder": f["id"], "pinned": True, "remindAt": 1}, headers=riya).json()
    p = client.post("/me/notes", json={"title": "PIN", "body": "1234", "private": True}, headers=riya).json()
    assert p["body"] == "1234"
    db = SessionLocal()
    try:
        raw = next(x for x in db.get(M.KV, ("notes", "usr_riya")).value["items"] if x["id"] == p["id"])
        assert raw["body"] != "1234"  # encrypted at rest
        assert N.remind_due(db) == 1
    finally: db.close()
    client.post("/me/notes", json={"url": "https://vibeloop.app/blog", "title": "Blog"}, headers=riya)
    assert client.post("/me/notes", json={"url": "javascript:alert(1)"}, headers=riya).status_code == 400
    s = client.patch(f"/me/notes/usr_riya/{a['id']}", json={"shared": ["u1"]}, headers=riya)
    assert s.status_code == 200
    assert client.patch(f"/me/notes/usr_riya/{p['id']}", json={"shared": ["u1"]}, headers=riya).status_code == 400
    items = client.get("/me/notes", headers=riya).json()["items"]; assert items[0]["id"] == a["id"]  # pinned first
    assert [n["id"] for n in client.get("/me/notes?q=sunset", headers=riya).json()["items"]] == [a["id"]]
    assert client.get("/me/notes?tag=reels", headers=riya).json()["items"]
    md = client.get("/me/notes/export", headers=riya); assert "## Reel idea" in md.text
    client.put("/admin/catalog10k/switch", json={"changes": [{"key": "M037.A07", "app": "global", "on": False}]}, headers=admin)
    assert client.get("/me/notes?q=x", headers=riya).status_code == 403
