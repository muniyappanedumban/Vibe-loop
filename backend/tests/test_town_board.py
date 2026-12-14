"""L1025/L1329 Tribe Board (features.townBoard, OFF; limits.townBoardPosts 20): /towns/{tid}/board/posts. OFF: 403 and the old board as it was.
ON: owner and admins post, edit, pin, remove; members read; comments only when the Hood turns them on; bans and blocks; erasure."""
import pytest
from app import models as M, erase_extra as E, export_kv as X
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.town_kit import people, heads, hood, ban, block, OWNER, ADMIN, MEM, MEM2, OUT


@pytest.fixture()
def on(monkeypatch): monkeypatch.setitem(BASE["features"], "townBoard", True)

@pytest.fixture()
def kit(client):
    ids = people("tbd"); h = heads(client, ids); return ids, h, hood(client, ids, h)


def test_off_by_default_and_refused(client, kit):
    ids, h, tid = kit
    assert BASE["features"]["townBoard"] is False
    assert client.get(f"/towns/{tid}/board/posts", headers=h[MEM]).status_code == 403
    assert client.post(f"/towns/{tid}/board/posts", headers=h[OWNER], json={"text": "hi"}).status_code == 403
    assert client.put(f"/towns/{tid}/board/settings", headers=h[OWNER], json={"comments": True}).status_code == 403
    assert client.patch(f"/towns/{tid}/board/posts/x", headers=h[OWNER], json={"pinned": True}).status_code == 403
    assert client.get(f"/towns/{tid}/board/posts/x/comments", headers=h[MEM]).status_code == 403
    for i in range(22): assert client.post(f"/towns/{tid}/board", headers=h[OWNER], json={"text": f"old {i}"}).status_code == 200   # the old board: no limit while OFF


def test_staff_post_edit_pin_remove_members_read(client, kit, on):
    ids, h, tid = kit
    assert client.post(f"/towns/{tid}/board/posts", headers=h[MEM], json={"text": "me too"}).status_code == 403
    assert client.get(f"/towns/{tid}/board/posts", headers=h[OUT]).status_code == 403          # not a member
    a = client.post(f"/towns/{tid}/board/posts", headers=h[OWNER], json={"text": "first"}).json()["id"]
    b = client.post(f"/towns/{tid}/board/posts", headers=h[ADMIN], json={"text": "second"}).json()["id"]
    assert client.patch(f"/towns/{tid}/board/posts/{a}", headers=h[MEM], json={"pinned": True}).status_code == 403
    r = client.patch(f"/towns/{tid}/board/posts/{a}", headers=h[ADMIN], json={"pinned": True, "text": "first, edited"}); assert r.status_code == 200 and r.json()["editedAt"]
    got = client.get(f"/towns/{tid}/board/posts", headers=h[MEM]).json()
    assert [x["id"] for x in got["items"]] == [a, b] and got["items"][0]["pinned"] and got["items"][0]["text"] == "first, edited" and got["canPost"] is False
    assert client.delete(f"/towns/{tid}/board/posts/{b}", headers=h[MEM]).status_code == 403
    assert client.delete(f"/towns/{tid}/board/posts/{b}", headers=h[ADMIN]).status_code == 200
    assert [x["id"] for x in client.get(f"/towns/{tid}/board/posts", headers=h[MEM]).json()["items"]] == [a]


def test_limit(client, kit, on, monkeypatch):
    ids, h, tid = kit
    from app import town_board
    monkeypatch.setattr(town_board, "cap", lambda db, u: 2)
    for i in range(2): assert client.post(f"/towns/{tid}/board/posts", headers=h[OWNER], json={"text": f"p{i}"}).status_code == 200
    assert client.post(f"/towns/{tid}/board/posts", headers=h[OWNER], json={"text": "p3"}).status_code == 409
    assert client.post(f"/towns/{tid}/board", headers=h[OWNER], json={"text": "old way"}).status_code == 409   # the older path keeps the limit while ON


def test_comments_off_until_turned_on_and_blocks(client, kit, on):
    ids, h, tid = kit
    bid = client.post(f"/towns/{tid}/board/posts", headers=h[OWNER], json={"text": "news"}).json()["id"]
    assert client.post(f"/towns/{tid}/board/posts/{bid}/comments", headers=h[MEM], json={"text": "hey"}).status_code == 403
    assert client.put(f"/towns/{tid}/board/settings", headers=h[MEM], json={"comments": True}).status_code == 403
    assert client.put(f"/towns/{tid}/board/settings", headers=h[OWNER], json={"comments": True}).status_code == 200
    c1 = client.post(f"/towns/{tid}/board/posts/{bid}/comments", headers=h[MEM], json={"text": "hey"}).json()["id"]
    client.post(f"/towns/{tid}/board/posts/{bid}/comments", headers=h[MEM2], json={"text": "yo"})
    assert client.post(f"/towns/{tid}/board/posts/{bid}/comments", headers=h[OUT], json={"text": "x"}).status_code == 403
    block(ids[MEM], ids[MEM2])
    assert [c["text"] for c in client.get(f"/towns/{tid}/board/posts/{bid}/comments", headers=h[MEM]).json()] == ["hey"]
    assert len(client.get(f"/towns/{tid}/board/posts/{bid}/comments", headers=h[ADMIN]).json()) == 2     # who keeps order sees everything
    assert client.delete(f"/towns/{tid}/board/posts/{bid}/comments/{c1}", headers=h[MEM2]).status_code == 403
    assert client.delete(f"/towns/{tid}/board/posts/{bid}/comments/{c1}", headers=h[MEM]).status_code == 200
    ban(tid, ids[MEM2], ids[OWNER])
    assert client.get(f"/towns/{tid}/board/posts", headers=h[MEM2]).status_code == 403
    client.delete(f"/towns/{tid}/board/posts/{bid}", headers=h[OWNER])
    with SessionLocal() as db: assert not [r for r in db.query(M.KV).filter(M.KV.ns == "townboardc") if r.key.startswith(f"{bid}:")]


def test_erased_with_the_person(client, kit, on):
    ids, h, tid = kit
    assert E.BY_OWNER.get("townboardc") == "by" and "townboardc" in X.GIVEN
    bid = client.post(f"/towns/{tid}/board/posts", headers=h[OWNER], json={"text": "news"}).json()["id"]
    client.put(f"/towns/{tid}/board/settings", headers=h[OWNER], json={"comments": True})
    client.post(f"/towns/{tid}/board/posts/{bid}/comments", headers=h[MEM], json={"text": "mine"})
    client.post(f"/towns/{tid}/board/posts/{bid}/comments", headers=h[MEM2], json={"text": "theirs"})
    with SessionLocal() as db:
        assert X.export(db, ids[MEM])[0]["townboardc"][0]["text"] == "mine"
        E.run(db, ids[MEM]); db.commit()
        left = [r.value["by"] for r in db.query(M.KV).filter(M.KV.ns == "townboardc") if r.key.startswith(f"{bid}:")]
    assert left == [ids[MEM2]]


def test_public_board_text_is_looked_at_and_leaving_people_are_hidden(client, kit, on, monkeypatch):
    from app import safety_words
    seen = []; monkeypatch.setattr(safety_words, "look", lambda db, u, app, text, ref: seen.append((app, text, ref)))
    ids, h, tid = kit
    bid = client.post(f"/towns/{tid}/board/posts", headers=h[OWNER], json={"text": "board words"}).json()["id"]
    assert client.put(f"/towns/{tid}/board/settings", headers=h[OWNER], json={"comments": True}).status_code == 200
    cid = client.post(f"/towns/{tid}/board/posts/{bid}/comments", headers=h[MEM2], json={"text": "comment words"}).json()["id"]
    assert ("hush", "board words", f"hood:{tid}:{bid}") in seen and ("hush", "comment words", f"hood:{tid}:{cid}") in seen
    with SessionLocal() as db: p = db.get(M.User, ids[MEM2]); p.settings = {**(p.settings or {}), "deleteAt": M.now_ms() + 86_400_000}; db.commit()
    assert client.get(f"/towns/{tid}/board/posts/{bid}/comments", headers=h[MEM]).json() == []
