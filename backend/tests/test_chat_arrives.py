"""Do chat messages and calls always arrive? Two things at the same moment: both count."""
from app import models as M
from app.db import SessionLocal
from tests.test_v6 import u, tok, recv_until


def _conv(**kw):
    with SessionLocal() as db:
        c = M.Conv(title="t", group=True, members=["usr_riya", "u1", "u2"], **kw); db.add(c); db.commit(); return c.id


def test_two_people_change_one_chat_at_once(client):
    from app.routes_chat import set_state
    cid = _conv(state={"usr_riya": {"lastRead": 5}, "u1": {"lastRead": 5}, "u2": {}})
    with SessionLocal() as a, SessionLocal() as b:
        x, y = a.get(M.Conv, cid), b.get(M.Conv, cid)      # both read it before either saves
        set_state(x, "usr_riya", muted=True, lastRead=50); set_state(y, "u1", locked=True); set_state(y, "usr_riya", lastRead=20, pinned=True)
        x.members = [*x.members, "u3"]; y.members = [m for m in y.members if m != "u2"]
        a.commit(); b.commit()
    with SessionLocal() as db:
        c = db.get(M.Conv, cid); assert c.state == {"usr_riya": {"lastRead": 50, "muted": True, "pinned": True}, "u1": {"lastRead": 5, "locked": True}, "u2": {}}
        assert c.members == ["usr_riya", "u1", "u3"]


def test_a_late_read_mark_does_not_bring_back_somebody_who_left(client):
    from app.routes_chat import set_state
    cid = _conv(state={"usr_riya": {}, "u2": {"lastRead": 1}})
    with SessionLocal() as a, SessionLocal() as b:
        x, y = a.get(M.Conv, cid), b.get(M.Conv, cid)
        x.state = {"usr_riya": {}}; x.members = ["usr_riya", "u1"]; set_state(y, "u2", lastRead=9); a.commit(); b.commit()
    with SessionLocal() as db: c = db.get(M.Conv, cid); assert "u2" not in c.state and "u2" not in c.members


def test_reading_up_to_a_message_leaves_the_later_ones_unread(client):
    from app import receipts
    cid = _conv(state={}); t = M.now_ms() - 10_000
    with SessionLocal() as db:
        for i in range(3): db.add(M.ChatMsg(id=f"arr_{cid}_{i}", conv_id=cid, sender="u1", kind="text", text="x", at=t + i * 1000))
        db.commit(); me = db.get(M.User, "usr_riya")
        receipts.mark(db, me, cid, f"arr_{cid}_1", "read"); assert db.get(M.Conv, cid).state["usr_riya"]["lastRead"] == t + 1999
        rows = {r.message_id[-1]: r.read_at for r in db.query(M.MessageReceipt).filter(M.MessageReceipt.user_id == me.id, M.MessageReceipt.message_id.like(f"arr_{cid}_%"))}
        assert set(rows) == {"0", "1"} and all(rows.values())
        receipts.save(db, me.id, [f"arr_{cid}_{i}" for i in (2, 1)], 7, 7); db.commit(); db.expire_all()      # the same row twice: the first time stays
        assert db.get(M.MessageReceipt, (f"arr_{cid}_1", me.id)).read_at == rows["1"] and db.get(M.MessageReceipt, (f"arr_{cid}_2", me.id)).read_at == 7
        receipts.mark(db, me, cid, f"arr_{cid}_2", "read"); assert db.get(M.Conv, cid).state["usr_riya"]["lastRead"] >= t + 10_000


def test_both_call_at_once(client, riya):
    a1 = u(client, "u1")
    with client.websocket_connect(f"/ws?token={tok(riya)}") as rws, client.websocket_connect(f"/ws?token={tok(a1)}") as ws:
        recv_until(rws, "hello"); recv_until(ws, "hello")
        rws.send_json({"type": "call.invite", "callId": "call_both1", "to": "u1", "media": "audio", "sdp": "v=0"}); recv_until(rws, "call.ringing")
        ws.send_json({"type": "call.invite", "callId": "call_both2", "to": "usr_riya", "media": "audio", "sdp": "v=0"})
        e = recv_until(ws, "error"); assert (e["code"], e["callId"]) == ("calling_you", "call_both1")
        ws.send_json({"type": "call.wake", "callId": "call_both1"}); recv_until(rws, "call.wake")
        ws.send_json({"type": "call.answer", "callId": "call_both1", "sdp": "a"}); recv_until(rws, "call.answer")
        rws.send_json({"type": "call.end", "callId": "call_both1"}); assert recv_until(ws, "call.end")["status"] == "ended"


def test_a_call_changes_once_and_a_forgotten_ring_becomes_missed(client):
    from app import calls
    with SessionLocal() as db:
        db.add(M.Call(id="call_race", caller_id="usr_riya", callee_id="u1", media="audio")); db.add(M.Call(id="call_weeks", caller_id="usr_riya", callee_id="u1", media="audio", started_at=M.now_ms() - 20 * 86_400_000)); db.add(M.Call(id="call_old", caller_id="usr_riya", callee_id="u1", media="audio", started_at=M.now_ms() - 61_000)); db.commit()
    with SessionLocal() as a, SessionLocal() as b:
        x, y = a.get(M.Call, "call_race"), b.get(M.Call, "call_race")
        assert calls.move(a, x, "ringing", "answered"); a.commit()
        assert not calls.move(b, y, "ringing", "rejected") and y.status == "answered"; b.commit()
        assert calls.move(a, x, "answered", "ended"); a.commit()
    with SessionLocal() as a, SessionLocal() as b:
        first, late = a.get(M.Call, "call_old"), b.get(M.Call, "call_old")
        assert calls.sweep(a) >= 1; calls.missed(b, late); b.commit()
        assert first.status == late.status == "missed" and calls.sweep(a) == 0
        n = [x for x in a.query(M.Notice).filter(M.Notice.user_id == "u1") if (x.params or {}).get("callId") == "call_old"]; assert len(n) == 1
        assert a.get(M.Call, "call_weeks").status == "missed" and not [x for x in a.query(M.Notice).filter(M.Notice.user_id == "u1") if (x.params or {}).get("callId") == "call_weeks"]      # weeks old: no notice
