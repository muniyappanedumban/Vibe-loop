"""L1330 Tribe Polls (features.townPolls, OFF): /towns/{tid}/polls. OFF: 403. ON: who may start polls is a Hood setting (default owner and admins);
one vote per member; results; close time and closing; bans and blocks; erasure takes the person's polls and their votes."""
import pytest
from app import models as M, erase_extra as E, export_kv as X
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.town_kit import people, heads, hood, ban, block, OWNER, ADMIN, MEM, MEM2, OUT

Q = {"q": "Picnic day?", "options": ["Sat", "Sun"]}


@pytest.fixture()
def on(monkeypatch): monkeypatch.setitem(BASE["features"], "townPolls", True)

@pytest.fixture()
def kit(client):
    ids = people("tpl"); h = heads(client, ids); return ids, h, hood(client, ids, h)


def test_off_by_default_and_refused(client, kit):
    ids, h, tid = kit
    assert BASE["features"]["townPolls"] is False
    assert client.get(f"/towns/{tid}/polls", headers=h[MEM]).status_code == 403
    assert client.post(f"/towns/{tid}/polls", headers=h[OWNER], json=Q).status_code == 403
    assert client.post(f"/towns/{tid}/polls/x/vote", headers=h[MEM], json={"option": 0}).status_code == 403
    assert client.post(f"/towns/{tid}/polls/x/close", headers=h[OWNER]).status_code == 403
    assert client.delete(f"/towns/{tid}/polls/x", headers=h[OWNER]).status_code == 403
    assert client.put(f"/towns/{tid}/polls/settings", headers=h[OWNER], json={"who": "members"}).status_code == 403


def test_who_creates_is_a_hood_setting(client, kit, on):
    ids, h, tid = kit
    assert client.post(f"/towns/{tid}/polls", headers=h[MEM], json=Q).status_code == 403
    assert client.post(f"/towns/{tid}/polls", headers=h[ADMIN], json=Q).status_code == 200
    assert client.put(f"/towns/{tid}/polls/settings", headers=h[MEM], json={"who": "members"}).status_code == 403
    assert client.put(f"/towns/{tid}/polls/settings", headers=h[OWNER], json={"who": "members"}).status_code == 200
    assert client.post(f"/towns/{tid}/polls", headers=h[MEM], json=Q).status_code == 200
    assert client.post(f"/towns/{tid}/polls", headers=h[OUT], json=Q).status_code == 403
    assert client.post(f"/towns/{tid}/polls", headers=h[MEM], json={"q": "x", "options": ["only"]}).status_code == 422
    assert client.post(f"/towns/{tid}/polls", headers=h[MEM], json={**Q, "closesAt": 1}).status_code == 400


def test_one_vote_results_and_close(client, kit, on):
    ids, h, tid = kit
    pid = client.post(f"/towns/{tid}/polls", headers=h[OWNER], json=Q).json()["id"]
    r = client.post(f"/towns/{tid}/polls/{pid}/vote", headers=h[MEM], json={"option": 1}); assert r.status_code == 200 and r.json()["myVote"] == 1
    assert client.post(f"/towns/{tid}/polls/{pid}/vote", headers=h[MEM], json={"option": 0}).status_code == 409
    assert client.post(f"/towns/{tid}/polls/{pid}/vote", headers=h[OUT], json={"option": 0}).status_code == 403
    assert client.post(f"/towns/{tid}/polls/{pid}/vote", headers=h[MEM2], json={"option": 5}).status_code == 400
    got = client.get(f"/towns/{tid}/polls", headers=h[MEM2]).json()["items"][0]
    assert [o["votes"] for o in got["options"]] == [0, 1] and got["total"] == 1 and got["myVote"] is None
    assert client.post(f"/towns/{tid}/polls/{pid}/close", headers=h[MEM2]).status_code == 403
    assert client.post(f"/towns/{tid}/polls/{pid}/close", headers=h[ADMIN]).json()["closed"] is True
    assert client.post(f"/towns/{tid}/polls/{pid}/vote", headers=h[MEM2], json={"option": 0}).status_code == 409
    with SessionLocal() as db:       # a close time that has passed closes it too
        pid2 = "plpast"; db.add(M.KV(ns="townpoll", key=f"{tid}:{pid2}", value={"town": tid, "by": ids[OWNER], "q": "old", "options": [{"text": "a", "votes": 0}, {"text": "b", "votes": 0}], "voters": {}, "at": 1, "closesAt": 2})); db.commit()
    assert client.post(f"/towns/{tid}/polls/{pid2}/vote", headers=h[MEM2], json={"option": 0}).status_code == 409


def test_bans_blocks_and_remove(client, kit, on):
    ids, h, tid = kit
    client.put(f"/towns/{tid}/polls/settings", headers=h[OWNER], json={"who": "members"})
    pid = client.post(f"/towns/{tid}/polls", headers=h[MEM2], json=Q).json()["id"]
    block(ids[MEM], ids[MEM2])
    assert client.get(f"/towns/{tid}/polls", headers=h[MEM]).json()["items"] == []
    assert client.post(f"/towns/{tid}/polls/{pid}/vote", headers=h[MEM], json={"option": 0}).status_code == 404
    assert len(client.get(f"/towns/{tid}/polls", headers=h[ADMIN]).json()["items"]) == 1
    assert client.delete(f"/towns/{tid}/polls/{pid}", headers=h[MEM]).status_code == 403
    ban(tid, ids[MEM2], ids[OWNER])
    assert client.get(f"/towns/{tid}/polls", headers=h[MEM2]).status_code == 403
    assert client.delete(f"/towns/{tid}/polls/{pid}", headers=h[ADMIN]).status_code == 200


def test_erasure_takes_polls_and_votes(client, kit, on):
    ids, h, tid = kit
    assert "townpoll" in X.GIVEN
    client.put(f"/towns/{tid}/polls/settings", headers=h[OWNER], json={"who": "members"})
    mine = client.post(f"/towns/{tid}/polls", headers=h[MEM], json=Q).json()["id"]
    other = client.post(f"/towns/{tid}/polls", headers=h[OWNER], json=Q).json()["id"]
    client.post(f"/towns/{tid}/polls/{other}/vote", headers=h[MEM], json={"option": 0})
    client.post(f"/towns/{tid}/polls/{other}/vote", headers=h[MEM2], json={"option": 1})
    with SessionLocal() as db:
        assert X.export(db, ids[MEM])[0]["townpoll"][0]["q"] == Q["q"]
        E.run(db, ids[MEM]); db.commit()
        assert db.get(M.KV, ("townpoll", f"{tid}:{mine}")) is None
        v = db.get(M.KV, ("townpoll", f"{tid}:{other}")).value
    assert ids[MEM] not in v["voters"] and [o["votes"] for o in v["options"]] == [0, 1]


def test_public_poll_text_is_looked_at_and_votes_are_rate_limited(client, kit, on, monkeypatch):
    from app import safety_words, ratelimit
    seen = []; monkeypatch.setattr(safety_words, "look", lambda db, u, app, text, ref: seen.append((app, text, ref)))
    ids, h, tid = kit
    pid = client.post(f"/towns/{tid}/polls", headers=h[OWNER], json=Q).json()["id"]
    assert seen == [("hush", "Picnic day? Sat Sun", f"hood:{tid}:{pid}")]
    monkeypatch.setitem(ratelimit.WRITE_LIMITS, "react", (1, 1000, 600)); monkeypatch.setattr(ratelimit, "admin_limits", lambda *a, **k: None)
    assert client.post(f"/towns/{tid}/polls/{pid}/vote", headers=h[MEM], json={"option": 0}).status_code == 200
    assert client.post(f"/towns/{tid}/polls/{pid}/vote", headers=h[MEM], json={"option": 1}).status_code == 429
