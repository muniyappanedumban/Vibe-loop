"""L1203/L1204/L1208: several files of mixed types in one Hush send (features.chatMultiSend, OFF), POST /conv/{cid}/messages/batch.
OFF: refused (403) and nothing stored. ON: one message per file, in order. Over limits.chatMultiSendMax: 400, nothing stored.
One bad file anywhere: nothing stored (every item is checked by send_into before any is kept)."""
import pytest
from sqlalchemy import select
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal

C, ME, THEM = "cv_u1", "usr_riya", "u1"
FILES = [("ms_img", "image/jpeg", "image", "jpg"), ("ms_vid", "video/mp4", "video", "mp4"), ("ms_pdf", "application/pdf", "file", "pdf"),
         ("ms_doc", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "file", "docx"), ("ms_aud", "audio/mpeg", "audio", "mp3")]


def files(owner=ME, rows=FILES):
    with SessionLocal() as db:
        for i, mime, kind, ext in rows: db.add(M.MediaFile(id=i, owner_id=owner, mime=mime, size=100, kind=kind, name=f"{i}.{ext}"))
        db.commit()
    return [f"/media/{i}.{ext}" for i, _, _, ext in rows]


def mine():
    with SessionLocal() as db:
        return list(db.scalars(select(M.ChatMsg).where(M.ChatMsg.conv_id == C, M.ChatMsg.sender == ME, M.ChatMsg.kind == "file").order_by(M.ChatMsg.at, M.ChatMsg.id)))


def items(urls, caption="look"):
    return [{"id": f"msb_{n:02d}", "kind": "file", "text": caption if n == 0 else "", "attachment": {"url": u}} for n, u in enumerate(urls)]


@pytest.fixture()
def on(monkeypatch):
    monkeypatch.setitem(BASE["features"], "chatMultiSend", True)


def test_off_by_default_and_refused(client, riya):
    assert BASE["features"]["chatMultiSend"] is False
    before = len(mine())
    r = client.post(f"/conv/{C}/messages/batch", headers=riya, json={"items": items(files())})
    assert r.status_code == 403, r.text
    assert len(mine()) == before


def test_on_sends_each_file_in_order(client, riya, on):
    urls = files(); before = len(mine())
    r = client.post(f"/conv/{C}/messages/batch", headers=riya, json={"items": items(urls)})
    assert r.status_code == 200, r.text
    assert [x["id"] for x in r.json()["items"]] == [f"msb_{n:02d}" for n in range(len(urls))]
    got = mine()[before:]
    assert [m.attachment["url"] for m in got] == urls and [m.id for m in got] == [f"msb_{n:02d}" for n in range(len(urls))]
    assert got[0].text == "look" and all(m.text == "" for m in got[1:])


def test_over_the_max_is_refused_and_nothing_stored(client, riya, on, monkeypatch):
    monkeypatch.setitem(BASE["limits"], "chatMultiSendMax", 3)
    before = len(mine())
    r = client.post(f"/conv/{C}/messages/batch", headers=riya, json={"items": items(files())})
    assert r.status_code == 400, r.text
    assert len(mine()) == before


def test_a_forbidden_file_in_the_middle_stores_nothing(client, riya, on):
    good = files(); theirs = files(THEM, [("ms_not_mine", "application/pdf", "file", "pdf")])
    before = len(mine())
    r = client.post(f"/conv/{C}/messages/batch", headers=riya, json={"items": items(good[:2] + theirs + good[2:])})
    assert r.status_code == 400, r.text
    assert len(mine()) == before
    with SessionLocal() as db: assert db.scalar(select(M.MediaGrant).where(M.MediaGrant.conv_id == C, M.MediaGrant.media_id.in_(["ms_img", "ms_vid"]))) is None


def test_only_files(client, riya, on):
    r = client.post(f"/conv/{C}/messages/batch", headers=riya, json={"items": [{"kind": "text", "text": "hi"}]})
    assert r.status_code == 400, r.text
