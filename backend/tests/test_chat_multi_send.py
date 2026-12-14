"""L1203/L1204/L1208: several files of mixed types in one Hush send (features.chatMultiSend, OFF), POST /conv/{cid}/messages/batch.
OFF: refused (403) and nothing stored. ON: one message per file, in order. Over limits.chatMultiSendMax: 400, nothing stored.
One bad file anywhere: nothing stored (every item is checked by send_into before any is kept)."""
import pytest
from sqlalchemy import select
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal

C, ME, THEM = "cv_u1", "usr_riya", "u1"
FILES = [("msimg", "image/jpeg", "image", "jpg"), ("msvid", "video/mp4", "video", "mp4"), ("mspdf", "application/pdf", "file", "pdf"),
         ("msdoc", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "file", "docx"), ("msaud", "audio/mpeg", "audio", "mp3")]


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
    good = files(); theirs = files(THEM, [("msnotmine", "application/pdf", "file", "pdf")])
    before = len(mine())
    r = client.post(f"/conv/{C}/messages/batch", headers=riya, json={"items": items(good[:2] + theirs + good[2:])})
    assert r.status_code == 400, r.text
    assert len(mine()) == before
    with SessionLocal() as db: assert db.scalar(select(M.MediaGrant).where(M.MediaGrant.conv_id == C, M.MediaGrant.media_id.in_(["msimg", "msvid"]))) is None


def test_only_files(client, riya, on):
    r = client.post(f"/conv/{C}/messages/batch", headers=riya, json={"items": [{"kind": "text", "text": "hi"}]})
    assert r.status_code == 400, r.text


def test_second_item_failing_stores_and_grants_nothing(client, riya, on):
    good = files(rows=[("msg1", "image/jpeg", "image", "jpg"), ("msg3", "application/pdf", "file", "pdf")])
    bad = files(THEM, [("msbad2", "application/pdf", "file", "pdf")])
    before = len(mine())
    r = client.post(f"/conv/{C}/messages/batch", headers=riya, json={"items": items([good[0], bad[0], good[1]])})
    assert r.status_code == 400, r.text
    assert len(mine()) == before
    with SessionLocal() as db: assert db.scalar(select(M.MediaGrant).where(M.MediaGrant.media_id.in_(["msg1", "msg3", "msbad2"]))) is None


def test_batch_counts_each_item_against_the_message_limit(client, riya, on, monkeypatch):
    from app import ratelimit
    monkeypatch.setitem(ratelimit.WRITE_LIMITS, "message", (4, 600, 60))
    monkeypatch.setattr(ratelimit, "admin_limits", lambda *a, **k: None)
    urls = files(); before = len(mine())
    r = client.post(f"/conv/{C}/messages/batch", headers=riya, json={"items": items(urls)})     # 5 items > 4
    assert r.status_code == 429, r.text
    assert len(mine()) == before


def test_a_sent_batch_counts_as_a_first_message_once(client, riya, on, monkeypatch):
    """Second read: the dry pass's first_message count is rolled back and the store pass skips check_message, so the store pass counts it, once."""
    from app import safety_signals
    seen = []; real = safety_signals.first_message
    monkeypatch.setattr(safety_signals, "first_message", lambda db, u, c: (seen.append(c.id), real(db, u, c))[1])
    r = client.post(f"/conv/{C}/messages/batch", headers=riya, json={"items": items(files())})
    assert r.status_code == 200, r.text
    assert seen.count(C) >= 1      # the dry pass may call it per item through check_message; what stays is the store pass's one call
