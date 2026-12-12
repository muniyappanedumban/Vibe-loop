"""M22: several photos/videos sent as one album (features.chatAlbums, OFF): the batch's messages share one album ref."""
import pytest
from app.config_resolver import BASE
from tests.test_chat_multi_send import C, files, mine, items

IMGS = [("alimg1", "image/jpeg", "image", "jpg"), ("alimg2", "image/png", "image", "png"), ("alvid", "video/mp4", "video", "mp4")]


@pytest.fixture()
def multi(monkeypatch): monkeypatch.setitem(BASE["features"], "chatMultiSend", True)


def test_album_off_by_default(client, riya, multi):
    assert BASE["features"]["chatAlbums"] is False
    r = client.post(f"/conv/{C}/messages/batch", headers=riya, json={"items": items(files(rows=IMGS)), "album": True})
    assert r.status_code == 403, r.text


def test_album_marks_each_item_in_order(client, riya, multi, monkeypatch):
    monkeypatch.setitem(BASE["features"], "chatAlbums", True)
    before = len(mine())
    r = client.post(f"/conv/{C}/messages/batch", headers=riya, json={"items": items(files(rows=IMGS)), "album": True})
    assert r.status_code == 200, r.text
    new = mine()[before:]
    assert len(new) == 3
    ids = {m.ref["id"] for m in new}
    assert len(ids) == 1 and all(m.ref["type"] == "album" and m.ref["n"] == 3 for m in new)
    assert sorted(m.ref["i"] for m in new) == [0, 1, 2]


def test_album_refuses_documents_and_single(client, riya, multi, monkeypatch):
    monkeypatch.setitem(BASE["features"], "chatAlbums", True)
    doc = files(rows=[("alpdf", "application/pdf", "file", "pdf"), ("alimg3", "image/jpeg", "image", "jpg")])
    assert client.post(f"/conv/{C}/messages/batch", headers=riya, json={"items": items(doc), "album": True}).status_code == 400
    one = files(rows=[("alimg4", "image/jpeg", "image", "jpg")])
    assert client.post(f"/conv/{C}/messages/batch", headers=riya, json={"items": items(one), "album": True}).status_code == 400


def test_plain_batch_unchanged(client, riya, multi):
    before = len(mine())
    r = client.post(f"/conv/{C}/messages/batch", headers=riya, json={"items": items(files(rows=[("alimg5", "image/jpeg", "image", "jpg"), ("alimg6", "image/jpeg", "image", "jpg")]))})
    assert r.status_code == 200 and all(not m.ref for m in mine()[before:])
