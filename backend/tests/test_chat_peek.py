"""GET /conv/{id}/messages?peek=1 returns the usual rows and changes nothing for anyone."""
from sqlalchemy import select
from conftest import login
from app import models as M
from app.db import SessionLocal


def setup(client, riya):
    other = login(client, "u4@demo.vibeloop.app"); third = login(client, "u3@demo.vibeloop.app")
    ids = [client.get("/me", headers=h).json()["id"] for h in (other, third)]
    c = client.post("/conv", headers=riya, json={"members": ids, "title": "Peek"}).json()["id"]
    now = M.now_ms()
    with SessionLocal() as db:
        for i in range(8): db.add(M.ChatMsg(id=f"pk{i}", conv_id=c, sender=ids[0], kind="text", text=str(i), at=now - 10_000 + i // 2))   # pairs share a millisecond
        db.add(M.ChatMsg(id="pk_gone", conv_id=c, sender=ids[0], kind="text", text="expired", at=now - 9_000, expires_at=now - 1))
        db.add(M.ChatMsg(id="pk_later", conv_id=c, sender=ids[0], kind="text", text="scheduled", at=now - 9_000, send_at=now + 9_000_000))
        db.commit()
    return c, riya, other, third


def snap(client, c, *heads):
    unread = [next(x for x in client.get("/conv", headers=h).json() if x["id"] == c)["unread"] for h in heads]      # first: the chat list marks delivered (receipts.caught_up)
    with SessionLocal() as db:
        rec = sorted((r.message_id, r.user_id, r.delivered_at, r.read_at) for r in db.scalars(select(M.MessageReceipt)) if r.message_id.startswith("pk"))
        state = db.get(M.Conv, c).state
    return rec, state, unread


def test_peek_changes_nothing_and_tells_nobody(client, riya, monkeypatch):
    c, a, o, t = setup(client, riya); sent = []
    monkeypatch.setattr("app.realtime.publish", lambda ids, ev: sent.append(ev))
    before = snap(client, c, a, o, t); sent.clear()
    assert before[2][0] == 8 and not any(r[3] for r in before[0])      # delivered by the list, read by nobody
    for h in (a, o, t):
        for q in ("", "&limit=3", f"&before={M.now_ms()}&beforeId=pk9"):
            assert client.get(f"/conv/{c}/messages?peek=1{q}", headers=h).status_code == 200
    assert sent == [] and snap(client, c, a, o, t) == before
    # an ordinary read still marks (so the check above can fail)
    client.get(f"/conv/{c}/messages", headers=a); after = snap(client, c, a, o, t)
    assert after[1] != before[1] and after[2][0] == 0      # lastRead moved (delivered was already said by the list)


def test_peek_follows_the_same_rules(client, riya):
    c, a, *_ = setup(client, riya); assert client.post("/messages/pk7/hide", headers=a).status_code == 200
    plain = lambda l: [(m["id"], m["text"], m["from"]) for m in l]  # noqa: E731
    peek = client.get(f"/conv/{c}/messages?peek=1", headers=a).json()
    assert [m["id"] for m in peek] == [f"pk{i}" for i in range(7)]                     # hidden, expired and scheduled rows are absent
    assert plain(peek) == plain(client.get(f"/conv/{c}/messages", headers=a).json())
    got, cur = [], ""
    for _ in range(10):
        page = client.get(f"/conv/{c}/messages?peek=1&limit=3{cur}", headers=a).json()
        if not page: break
        got = [m["id"] for m in page] + got; cur = f"&before={page[0]['at']}&beforeId={page[0]['id']}"
    assert got == [f"pk{i}" for i in range(7)]


def test_peek_is_for_members_only(client, riya):
    c, *_ = setup(client, riya)
    assert client.get(f"/conv/{c}/messages?peek=1", headers=login(client, "u5@demo.vibeloop.app")).status_code == 404
