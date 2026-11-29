"""A campaign is one push per device when push is on and none when it is off, after commit, and a retry never repeats a delivered one."""
import pytest
from app import models as M, push, deadletter as DL, campaigns as C
from app.db import SessionLocal
from tests.test_campaigns import consent_all, mkt

TOK = ("ExponentPushToken[a]", "ExponentPushToken[b]")


@pytest.fixture()
def sent(client, monkeypatch):
    """Every device message handed to the push service, in order; `bad` tokens are refused for a temporary reason."""
    out, bad = [], set()
    class Res:
        status_code = 200
        def __init__(self, d): self.d = d
        def json(self): return {"data": self.d}
    def post(url, json=None, **k):
        out.extend(m["to"] for m in json)
        return Res([{"status": "error", "message": "MessageRateExceeded"} if m["to"] in bad else {"status": "ok"} for m in json])
    monkeypatch.setattr(push.httpx, "post", post, raising=False); monkeypatch.setattr(push, "SYNC", True)
    consent_all()
    with SessionLocal() as db:
        db.add_all(M.PushToken(token=t, user_id="u4", platform="android", provider="expo") for t in TOK); db.commit()
    out.clear(); out_bad = bad
    return out, out_bad


def run(client, admin, push_on):
    c = client.post("/admin/campaigns", json={"title": "Diwali drop", "body": "New stickers", "push": push_on}, headers=admin).json()
    r = client.post(f"/admin/campaigns/{c['id']}/approve", headers=mkt(client, "u5")); assert r.status_code == 200 and r.json()["targeted"] >= 1
    return c["id"]


def test_push_off_sends_no_push(client, admin, sent):
    run(client, admin, False); assert sent[0] == []

def test_push_on_sends_exactly_one_per_device(client, admin, sent):
    cid = run(client, admin, True); assert sorted(sent[0]) == sorted(TOK)
    d = client.get(f"/admin/campaigns/{cid}/delivery", headers=admin).json()["push"]; assert d["accepted"] == 2 and d["peopleWithDevice"] == 1

def test_a_retry_goes_only_to_the_device_that_failed(client, admin, sent):
    out, bad = sent; bad.add(TOK[1]); run(client, admin, True); assert sorted(out) == sorted(TOK)
    with SessionLocal() as db:
        out.clear(); db.query(DL.DeadLetter).update({"next_at": 0}); db.commit(); DL.run_once(db); assert out == [TOK[1]]   # refused again
        out.clear(); bad.clear(); db.query(DL.DeadLetter).update({"next_at": 0}); db.commit(); DL.run_once(db); assert out == [TOK[1]]
        out.clear(); db.query(DL.DeadLetter).update({"next_at": 0}); db.commit(); DL.run_once(db); assert out == []            # done: never again

def test_nothing_is_pushed_if_the_campaign_is_rolled_back(client, admin, sent):
    with SessionLocal() as db:
        c = C.Campaign(title="t", body="b", push=True, segment={}, status="scheduled", created_by="usr_admin", created_handle="@a", approved_by="@b"); db.add(c); db.flush()
        assert C.send(db, c) >= 1; db.rollback()
    assert sent[0] == []

def test_running_the_scheduler_again_sends_nothing_more(client, admin, sent):
    run(client, admin, True); n = len(sent[0])
    with SessionLocal() as db: C.send_due(db)
    assert len(sent[0]) == n

def test_the_social_push_switch_still_stops_it(client, admin, sent):
    with SessionLocal() as db: u = db.get(M.User, "u4"); u.settings = {**(u.settings or {}), "push": {"social": False}}; db.commit()
    run(client, admin, True); assert sent[0] == []
