"""L736 Inside Joke: OFF = 404; members only; one drawing or one VibeMoji with short words; 30 at most; only who added it or an admin removes it."""
from app import models as M
from app.config_resolver import BASE


def test_group_stickers(client, riya, monkeypatch):
    from app.db import SessionLocal
    from app.cache import cache
    from tests.conftest import login
    db = SessionLocal(); c = M.Conv(group=True, members=["usr_riya", "u1"], title="Inside", created_by="usr_riya"); db.add(c); db.commit(); cid = c.id; email = db.get(M.User, "u2").email; db.close()
    body = {"text": "the samosa incident", "art": "chai"}
    assert client.post(f"/conv/{cid}/stickers", headers=riya, json=body).status_code == 404       # OFF
    monkeypatch.setitem(BASE["features"], "groupStickers", True); cache.clear()
    it = client.post(f"/conv/{cid}/stickers", headers=riya, json=body); assert it.status_code == 200, it.text
    got = client.get(f"/conv/{cid}/stickers", headers=riya).json()["items"][0]
    assert got["text"] == "the samosa incident" and got["mine"] is True and "by" not in got
    db = SessionLocal(); assert "usr_riya" not in str(db.get(M.KV, ("groupstk", cid)).value); db.close()      # no person's id stored
    assert client.get(f"/conv/{cid}/stickers", headers=login(client, email)).status_code in (403, 404)   # not a member
    assert client.post(f"/conv/{cid}/stickers", headers=riya, json={"text": "x", "art": "chai", "moji": 3}).status_code == 422
    assert client.post(f"/conv/{cid}/stickers", headers=riya, json={"text": "x", "art": "nope"}).status_code == 422
    assert client.delete(f"/conv/{cid}/stickers/{it.json()['id']}", headers=riya).json()["removed"] is True
