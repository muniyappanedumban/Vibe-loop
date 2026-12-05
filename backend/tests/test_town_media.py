"""L120 Town detail (features.townMedia, OFF): /towns/{tid}/cover and /towns/{tid}/media. OFF: 403. ON: owner and admins set a cover from their own
uploaded picture; members share their own photos and videos into the media tab (paged, newest first); removed or unmoderated files are left out;
bans, blocks, erasure."""
import pytest
from app import models as M, erase_extra as E, export_kv as X
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.town_kit import people, heads, hood, ban, block, upload, OWNER, ADMIN, MEM, MEM2, OUT


@pytest.fixture()
def on(monkeypatch): monkeypatch.setitem(BASE["features"], "townMedia", True)

@pytest.fixture()
def kit(client):
    ids = people("tmd"); h = heads(client, ids); return ids, h, hood(client, ids, h)


def test_off_by_default_and_refused(client, kit):
    ids, h, tid = kit
    assert BASE["features"]["townMedia"] is False
    pic = upload(ids[OWNER], "tmdoffpic")
    assert client.get(f"/towns/{tid}/cover", headers=h[MEM]).status_code == 403
    assert client.put(f"/towns/{tid}/cover", headers=h[OWNER], json={"url": pic}).status_code == 403
    assert client.delete(f"/towns/{tid}/cover", headers=h[OWNER]).status_code == 403
    assert client.get(f"/towns/{tid}/media", headers=h[MEM]).status_code == 403
    assert client.post(f"/towns/{tid}/media", headers=h[OWNER], json={"url": pic}).status_code == 403
    assert client.delete(f"/towns/{tid}/media/x", headers=h[OWNER]).status_code == 403


def test_cover_admins_only_own_picture(client, kit, on):
    ids, h, tid = kit
    pic, vid, theirs = upload(ids[ADMIN], "tmdcov1"), upload(ids[ADMIN], "tmdcov2", "video", "video/mp4"), upload(ids[MEM], "tmdcov3")
    assert client.get(f"/towns/{tid}/cover", headers=h[MEM]).json() == {"url": None}
    assert client.put(f"/towns/{tid}/cover", headers=h[MEM], json={"url": theirs}).status_code == 403
    assert client.put(f"/towns/{tid}/cover", headers=h[ADMIN], json={"url": theirs}).status_code == 400      # not their own upload
    assert client.put(f"/towns/{tid}/cover", headers=h[ADMIN], json={"url": vid}).status_code == 400
    r = client.put(f"/towns/{tid}/cover", headers=h[ADMIN], json={"url": pic}); assert r.status_code == 200 and "sig=" in r.json()["url"]
    assert client.get(f"/towns/{tid}/cover", headers=h[OUT]).json()["url"]      # an open Hood: its cover shows to anyone who can see it
    assert client.delete(f"/towns/{tid}/cover", headers=h[MEM]).status_code == 403
    assert client.delete(f"/towns/{tid}/cover", headers=h[OWNER]).json() == {"url": None}


def test_media_tab_members_paged_moderated(client, kit, on):
    ids, h, tid = kit
    urls = [upload(ids[MEM], f"tmdm{i}") for i in range(3)]
    assert client.post(f"/towns/{tid}/media", headers=h[OUT], json={"url": upload(ids[OUT], "tmdout")}).status_code == 403
    assert client.post(f"/towns/{tid}/media", headers=h[MEM], json={"url": upload(ids[MEM], "tmddoc", "file", "application/pdf")}).status_code == 400
    assert client.post(f"/towns/{tid}/media", headers=h[MEM2], json={"url": urls[0]}).status_code == 400       # someone else's file
    got = [client.post(f"/towns/{tid}/media", headers=h[MEM], json={"url": u}).json()["id"] for u in urls]
    assert client.get(f"/towns/{tid}/media", headers=h[OUT]).status_code == 403
    p1 = client.get(f"/towns/{tid}/media?limit=2", headers=h[MEM2]).json()
    assert [x["id"] for x in p1["items"]] == [got[2], got[1]] and p1["next"]
    p2 = client.get(f"/towns/{tid}/media?limit=2&before={p1['next']}", headers=h[MEM2]).json()
    assert [x["id"] for x in p2["items"]] == [got[0]]
    with SessionLocal() as db: db.get(M.MediaFile, "tmdm1").scan_status = "blocked"; db.commit()      # taken down by moderation
    assert got[1] not in [x["id"] for x in client.get(f"/towns/{tid}/media", headers=h[MEM2]).json()["items"]]
    assert client.delete(f"/towns/{tid}/media/{got[0]}", headers=h[MEM2]).status_code == 403
    assert client.delete(f"/towns/{tid}/media/{got[0]}", headers=h[ADMIN]).status_code == 200
    block(ids[MEM2], ids[MEM])
    assert client.get(f"/towns/{tid}/media", headers=h[MEM2]).json()["items"] == []
    ban(tid, ids[MEM2], ids[OWNER])
    assert client.get(f"/towns/{tid}/media", headers=h[MEM2]).status_code == 403


def test_erasure(client, kit, on):
    ids, h, tid = kit
    assert E.BY_OWNER.get("townmedia") == "by" and E.BY_OWNER.get("towncover") == "by" and "townmedia" in X.GIVEN and "towncover" in X.GIVEN
    client.post(f"/towns/{tid}/media", headers=h[MEM], json={"url": upload(ids[MEM], "tmder1")})
    client.post(f"/towns/{tid}/media", headers=h[MEM2], json={"url": upload(ids[MEM2], "tmder2")})
    client.put(f"/towns/{tid}/cover", headers=h[ADMIN], json={"url": upload(ids[ADMIN], "tmder3")})
    with SessionLocal() as db:
        assert X.export(db, ids[MEM])[0]["townmedia"][0]["url"] == "/media/tmder1.bin"
        E.run(db, ids[MEM]); E.run(db, ids[ADMIN]); db.commit()
        left = [r.value["by"] for r in db.query(M.KV).filter(M.KV.ns == "townmedia") if r.key.startswith(f"{tid}:")]
        assert left == [ids[MEM2]] and db.get(M.KV, ("towncover", tid)) is None


def test_public_captions_are_looked_at(client, kit, on, monkeypatch):
    from app import safety_words
    seen = []; monkeypatch.setattr(safety_words, "look", lambda db, u, app, text, ref: seen.append((app, text, ref)))
    ids, h, tid = kit
    r = client.post(f"/towns/{tid}/media", headers=h[MEM], json={"url": upload(ids[MEM], "tmdcap"), "caption": "caption words"}); assert r.status_code == 200, r.text
    assert seen == [("hush", "caption words", f"hood:{tid}:{r.json()['id']}")]
