"""EM-21-031 dead-letter queue: temporary push failures are kept, retried with backoff, dropped after the last attempt;
staff can list / retry / drop; permanent errors (DeviceNotRegistered) are not queued."""
from app import deadletter as D, models as M, push
from app.db import SessionLocal

class Resp:
    def __init__(self, code, data): self.status_code, self._d = code, data
    def json(self): return self._d

def token(uid="usr_riya"):
    with SessionLocal() as db:
        db.add(M.PushToken(user_id=uid, token="ExponentPushToken[dl]", platform="android", provider="expo")); db.commit()

def test_push_failure_is_queued_retried_and_dropped(client, admin, monkeypatch):
    token(); monkeypatch.setattr(push, "SYNC", True)
    monkeypatch.setattr(push.httpx, "post", lambda *a, **k: Resp(503, {}))
    push._send("usr_riya", "account", "Hello", "World", {}, force=True)
    with SessionLocal() as db:
        d = db.scalars(D.select(D.DeadLetter)).all(); assert len(d) == 1 and d[0].source == "push" and d[0].status == "open"
        d[0].next_at = 0; db.commit()
        assert D.run_once(db) == 1                                                       # still failing -> rescheduled
        dl = db.get(D.DeadLetter, d[0].id); assert dl.attempts == 1 and dl.status == "open" and dl.next_at > M.now_ms()
        assert db.scalar(D.select(D.func.count()).select_from(D.DeadLetter)) == 1         # the retry did not queue a second copy
    monkeypatch.setattr(push.httpx, "post", lambda *a, **k: Resp(200, {"data": [{"status": "ok", "id": "t1"}]}))
    r = client.post(f"/admin/dead-letters/{dl.id}/retry", headers=admin).json(); assert r["status"] == "done"
    assert client.get("/admin/dead-letters?status=done", headers=admin).json()[0]["id"] == dl.id

def test_drop_after_last_attempt_and_permanent_errors(client, admin, riya, monkeypatch):
    token(); monkeypatch.setattr(push, "SYNC", True)
    monkeypatch.setattr(push.httpx, "post", lambda *a, **k: Resp(200, {"data": [{"status": "error", "details": {"error": "DeviceNotRegistered"}}]}))
    push._send("usr_riya", "account", "Hi", "x", {}, force=True)
    with SessionLocal() as db: assert db.scalar(D.select(D.func.count()).select_from(D.DeadLetter)) == 0
    with SessionLocal() as db:
        db.add(D.DeadLetter(source="push", ref="r", payload={"uid": "usr_riya", "kind": "account", "title": "t", "body": "b"}, attempts=len(D.BACKOFF_MIN) - 1, next_at=0)); db.commit()
        monkeypatch.setattr(push.httpx, "post", lambda *a, **k: Resp(503, {}))
        D.run_once(db); assert db.scalars(D.select(D.DeadLetter)).one().status == "dropped"
    did = client.get("/admin/dead-letters?status=dropped", headers=admin).json()[0]["id"]
    assert client.post(f"/admin/dead-letters/{did}/drop", headers=riya).status_code == 403
