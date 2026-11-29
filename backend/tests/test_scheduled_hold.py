"""A scheduled 1:1 message stays hidden when either person blocked the other before it was released; the sender sees their own."""
import pytest
from app import models as M, realtime as R, scheduled_notices as S
from app.db import SessionLocal
from tests.conftest import login

ME, HER, CV, TEXT = "usr_riya", "u1", "cv_u1", "zebra tomorrow"
WAYS = pytest.mark.parametrize("a,b", [(ME, HER), (HER, ME)])


@pytest.fixture
def mid(client):
    """One message whose time has come but which has not been released yet."""
    with SessionLocal() as db:
        db.merge(M.KV(ns=S.NS, key=S.START, value={"at": M.now_ms() - 3_600_000}))
        t = M.now_ms() - 1000; m = M.ChatMsg(conv_id=CV, sender=ME, text=TEXT + " https://x.example", at=t, send_at=t); db.add(m); db.commit(); return m.id


def block(a, b, on=True):
    with SessionLocal() as db:
        if on: db.add(M.Edge(user_id=a, kind="block", target=b))
        else: db.query(M.Edge).filter_by(user_id=a, kind="block", target=b).delete()
        db.commit()


def release():
    with SessionLocal() as db: S.release_due(db)


def hdr(client, uid): return login(client, "riya@vibeloop.app" if uid == ME else f"{uid}@demo.vibeloop.app")


def seen(client, uid, mid):
    """Where this person can find the message."""
    h = hdr(client, uid); out = set()
    conv = next(c for c in client.get("/conv", headers=h).json() if c["id"] == CV)
    if TEXT in ((conv["last"] or {}).get("text") or ""): out.add("last")
    if conv["unread"]: out.add("unread")
    if any(m["id"] == mid for m in client.get("/search/messages?q=zebra", headers=h).json()): out.add("search")
    if any(x.get("id") == mid or x.get("messageId") == mid for x in (client.get(f"/conv/{CV}/media?kind=links", headers=h).json().get("items") or [])): out.add("links")
    if TEXT in client.get("/me/hush-export", headers=h).text: out.add("export")
    if client.post("/speakup", headers=h, json={"category": "spam", "targetType": "message", "targetId": mid, "details": "please check this"}).status_code < 300: out.add("report")
    if client.post(f"/messages/{mid}/star", headers=h).status_code == 200: out.add("by id")
    if any(m["id"] == mid for m in client.get(f"/conv/{CV}/messages", headers=h).json()): out.add("list")   # last: marks the chat read
    return out


def read_all(uid):
    from app.routes_chat import set_state
    with SessionLocal() as db: c = db.get(M.Conv, CV); set_state(c, uid, lastRead=M.now_ms() - 2000); db.commit()


def test_control_without_a_block(client, mid):
    release(); read_all(HER); assert seen(client, HER, mid) == {"last", "unread", "search", "links", "export", "report", "by id", "list"}   # every probe works


@WAYS
def test_blocked_before_release_hidden_everywhere(client, mid, a, b):
    read_all(HER); block(a, b); release(); assert seen(client, HER, mid) == set()


@WAYS
def test_hidden_between_send_time_and_release(client, mid, a, b):
    read_all(HER); block(a, b); assert seen(client, HER, mid) == set()


@WAYS
def test_sender_still_sees_their_own(client, mid, a, b):
    block(a, b); release(); assert {"last", "search", "list"} <= seen(client, ME, mid)


@WAYS
def test_unblocking_later_does_not_reveal_it(client, mid, a, b):
    read_all(HER); block(a, b); release(); block(a, b, on=False); assert seen(client, HER, mid) == set()


def test_cleanup_of_old_claims_does_not_reveal_it(client, mid):
    read_all(HER); block(HER, ME); release(); block(HER, ME, on=False)
    with SessionLocal() as db:
        old = M.now_ms() - S.KEEP_MS - 1000
        for k in (S.START, mid): db.get(M.KV, (S.NS, k)).value = {"at": old}
        db.commit(); S.cleanup(db); assert db.get(M.KV, (S.NS, mid)) is None and db.get(M.KV, (S.HOLD, mid))
    assert seen(client, HER, mid) == set()


def test_blocking_after_release_takes_nothing_back(client, mid):
    release(); read_all(HER); block(HER, ME); assert {"list", "search"} <= seen(client, HER, mid)


def test_old_message_is_not_hidden_by_a_later_block(client, mid):
    with SessionLocal() as db: db.get(M.KV, (S.NS, S.START)).value = {"at": M.now_ms()}; db.commit()
    read_all(HER); block(HER, ME); assert "list" in seen(client, HER, mid)


def test_an_ordinary_message_is_never_held(client, riya):
    client.post(f"/conv/{CV}/messages", headers=riya, json={"text": "plain zebra"}); block(HER, ME)
    assert any(m["text"] == "plain zebra" for m in client.get(f"/conv/{CV}/messages", headers=hdr(client, HER)).json())


def test_groups_are_unchanged(client, mid):
    with SessionLocal() as db: db.get(M.ChatMsg, mid).conv_id = "cv_weekend"; db.commit()
    block(HER, ME); release()
    with SessionLocal() as db: assert db.get(M.KV, (S.HOLD, mid)) is None
    assert any(m["id"] == mid for m in client.get("/conv/cv_weekend/messages", headers=hdr(client, HER)).json())


def test_nothing_realtime_no_notice_no_receipt(client, mid, monkeypatch):
    out = []; monkeypatch.setattr(R.hub, "publish", lambda uids, e: out.append((set(uids), e))); monkeypatch.setattr(R.hub, "online", lambda uid: True)
    block(HER, ME); release()
    assert not [e for u, e in out if HER in u and e["type"].startswith(("message", "notice"))] and [e for u, e in out if ME in u and e["type"] == "message.new"]
    with SessionLocal() as db:
        assert db.get(M.MessageReceipt, (mid, HER)) is None
        assert not db.query(M.Notice).filter(M.Notice.user_id == HER, M.Notice.body.contains("zebra")).count()


def test_reading_past_it_leaves_no_receipt(client, mid):
    block(HER, ME); release()
    with SessionLocal() as db: db.add(M.ChatMsg(id="cm_later", conv_id=CV, sender=ME, text="x")); db.commit()
    from app import receipts
    with SessionLocal() as db: receipts.mark(db, db.get(M.User, HER), CV, "cm_later", "read")
    with SessionLocal() as db: assert db.get(M.MessageReceipt, ("cm_later", HER)) and db.get(M.MessageReceipt, (mid, HER)) is None


def test_a_reply_does_not_quote_it(client, mid, riya):
    read_all(HER); block(HER, ME); release()
    with SessionLocal() as db: db.add(M.ChatMsg(id="cm_reply", conv_id=CV, sender=ME, text="and this", reply_to=mid)); db.commit()
    assert "zebra" not in client.get(f"/conv/{CV}/messages", headers=hdr(client, HER)).text


def test_giving_up_on_a_release_still_holds_it(client, mid):
    block(HER, ME)
    with SessionLocal() as db:
        db.merge(M.KV(ns=S.TRY, key=mid, value={"n": len(S.BACKOFF_MIN), "next": 0})); db.commit(); S._failed(db, mid, "X")
        assert db.get(M.KV, (S.HOLD, mid))
