from app.db import SessionLocal
from app import models as M
from tests.conftest import login


def _setup(c, riya):
    sid = c.post("/sparks", json={"hue": 10, "text": "mod test", "hours": 1}, headers=riya).json()["id"]
    q = c.post(f"/sparks/{sid}/stickers", json={"kind": "question"}, headers=riya).json()
    z = c.post(f"/sparks/{sid}/stickers", json={"kind": "quiz", "prompt": "Pick", "options": ["a", "b"], "correct": 0}, headers=riya).json()
    return sid, q["id"], z["id"]


def test_staff_only(client, riya):
    sid, q, _ = _setup(client, riya)
    assert client.get("/admin/stickers", headers=riya).status_code == 403
    assert client.post(f"/admin/stickers/{q}/hide", headers=riya).status_code == 403
    assert client.get(f"/admin/stickers/{q}/responses", headers=riya).status_code == 403
    assert client.get("/admin/stickers").status_code == 401


def test_list_filters_and_reports(client, riya, admin):
    sid, q, z = _setup(client, riya)
    bob = login(client, "u4@demo.vibeloop.app")
    client.post(f"/stickers/{q}/answer", json={"text": "rude answer"}, headers=bob)
    assert client.post("/reports", json={"target": f"sticker:{q}", "reason": "abuse"}, headers=bob).status_code == 200
    r = client.get("/admin/stickers", headers=admin).json()
    assert r["total"] >= 2 and {"items", "total", "limit", "offset"} <= set(r)
    item = next(i for i in r["items"] if i["id"] == q)
    assert item["status"] == "active" and item["reports"] == 1 and item["responses"] == 1
    assert item["author"]["id"] == "usr_riya" and item["blink"]["id"] == sid and "_mod" not in item["config"]
    assert [i["id"] for i in client.get("/admin/stickers?reported=true", headers=admin).json()["items"]] == [q]
    assert all(i["kind"] == "quiz" for i in client.get("/admin/stickers?kind=quiz", headers=admin).json()["items"])
    assert client.get("/admin/stickers?limit=1&offset=1", headers=admin).json()["items"][0]["id"] != client.get("/admin/stickers?limit=1", headers=admin).json()["items"][0]["id"]
    resp = client.get(f"/admin/stickers/{q}/responses", headers=admin).json()
    assert resp[0]["value"] == {"text": "rude answer"} and resp[0]["handle"]


def test_hide_remove_restore(client, riya, admin):
    sid, q, z = _setup(client, riya)
    bob = login(client, "u4@demo.vibeloop.app")
    client.post("/reports", json={"target": f"sticker:{q}", "reason": "abuse"}, headers=bob)
    h = client.post(f"/admin/stickers/{q}/hide", json={"note": "rude"}, headers=admin).json()
    assert h["status"] == "hidden" and h["moderatedBy"] and h["note"] == "rude"
    assert client.post(f"/admin/stickers/{q}/hide", headers=admin).status_code == 409
    assert q not in [x["id"] for x in client.get(f"/sparks/{sid}/stickers", headers=bob).json()]
    own = {x["id"]: x for x in client.get(f"/sparks/{sid}/stickers", headers=riya).json()}
    assert own[q]["moderation"] == "hidden"
    assert client.post(f"/stickers/{q}/answer", json={"text": "x"}, headers=bob).status_code == 404
    db = SessionLocal(); st = db.query(M.Report).filter_by(target=f"sticker:{q}").one().status; aud = [x.action for x in db.query(M.Audit).all()]; db.close()
    assert st == "removed" and "sticker.hide" in aud
    assert client.post(f"/admin/stickers/{z}/remove", headers=admin).json()["status"] == "removed"
    assert z not in [x["id"] for x in client.get(f"/sparks/{sid}/stickers", headers=riya).json()]  # removed: hidden from the author too
    assert client.get("/admin/stickers?status=removed", headers=admin).json()["items"][0]["id"] == z
    assert client.post(f"/admin/stickers/{q}/restore", headers=admin).json()["status"] == "active"
    assert q in [x["id"] for x in client.get(f"/sparks/{sid}/stickers", headers=bob).json()]
    assert client.post("/admin/stickers/stk_nope/hide", headers=admin).status_code == 404
    assert client.post(f"/admin/stickers/{q}/delete", headers=admin).status_code == 422
