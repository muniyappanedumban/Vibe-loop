"""A campaign is one push per device when push is on and none when it is off, after commit, and a retry never repeats a delivered one."""
import pytest
from app import models as M, push, deadletter as DL, campaigns as C
from app.db import SessionLocal
from tests.conftest import login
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

def again():
    with SessionLocal() as db: db.query(DL.DeadLetter).update({"next_at": 0}); db.commit(); DL.run_once(db)
def failed_once(client, admin, sent):
    out, bad = sent; bad.add(TOK[1]); cid = run(client, admin, True); out.clear(); bad.clear(); return out, cid

def test_consent_removed_content_stops_the_retry(client, admin, sent):
    out, _ = failed_once(client, admin, sent); h = login(client, "u4@demo.vibeloop.app")
    from app.consents import versions
    with SessionLocal() as db: v = versions(db)["marketing"]
    r = client.post("/me/consents", json={"document": "marketing", "version": v, "accepted": False}, headers=h); assert r.status_code == 200, r.text
    again(); assert out == []

def test_consent_still_given_is_retried(client, admin, sent):
    out, _ = failed_once(client, admin, sent); again(); assert out == [TOK[1]]   # the control for the test above

@pytest.mark.parametrize("to", [None, "u5"])
def test_a_device_no_longer_the_persons_gets_no_retry(client, admin, sent, to):
    out, _ = failed_once(client, admin, sent)
    with SessionLocal() as db:
        t = db.get(M.PushToken, TOK[1])
        if to: t.user_id = to
        else: db.delete(t)
        db.commit()
    again(); assert out == []

def test_the_queue_keeps_no_device_address(client, admin, sent):
    failed_once(client, admin, sent)
    with SessionLocal() as db: rows = [str(d.payload) for d in db.query(DL.DeadLetter)]
    assert rows and not any("ExponentPushToken" in r for r in rows)

@pytest.mark.parametrize("ok", [True, False])
def test_the_report_counts_a_retried_device_once(client, admin, sent, ok):
    out, cid = failed_once(client, admin, sent)
    if not ok: sent[1].add(TOK[1])
    again(); d = client.get(f"/admin/campaigns/{cid}/delivery", headers=admin).json()["push"]
    assert (d["accepted"], d["failed"], set(d["skipReasons"])) == ((2, 0, {"no_device"}) if ok else (1, 1, {"no_device"}))      # everybody else has no phone

def test_another_push_at_the_same_time_doesnt_make_a_failed_retry_look_sent(client, admin, sent, monkeypatch):
    out, _ = failed_once(client, admin, sent); sent[1].add(TOK[1]); real = push.httpx.post
    def post(*a, **k):
        with SessionLocal() as db: db.add(M.PushSend(user_id="u4", kind="message", provider="expo", status="sent")); db.commit()
        return real(*a, **k)
    monkeypatch.setattr(push.httpx, "post", post, raising=False); again()
    with SessionLocal() as db: assert [d.status for d in db.query(DL.DeadLetter)] == ["open"]

def letters():
    with SessionLocal() as db: return [(d.id, dict(d.payload)) for d in db.query(DL.DeadLetter).order_by(DL.DeadLetter.id)]
def put(did, **ch):
    with SessionLocal() as db: d = db.get(DL.DeadLetter, did); d.payload = {k: v for k, v in {**d.payload, **ch}.items() if v is not None}; db.commit()
def rows():
    with SessionLocal() as db: return [(r.id, r.status, r.error) for r in db.query(M.PushSend).filter(M.PushSend.kind.like("c:%"), M.PushSend.provider != "-").order_by(M.PushSend.id)]

def test_an_old_campaign_letter_without_a_device_goes_to_nobody(client, admin, sent):
    out, _ = failed_once(client, admin, sent); put(letters()[0][0], tokenKey=None); again(); assert out == []
def test_an_old_letter_of_another_kind_is_still_retried(client, admin, sent):
    out, _ = failed_once(client, admin, sent); put(letters()[0][0], tokenKey=None, kind="account", data={}); again(); assert sorted(out) == sorted(TOK)

@pytest.mark.parametrize("order", [[0, 1], [1, 0]])
def test_two_failed_devices_each_update_their_own_row(client, admin, sent, order):
    out, bad = sent; bad.update(TOK); run(client, admin, True); ls = letters(); before = rows(); assert len(ls) == 2 and [r[1] for r in before] == ["failed", "failed"]
    for k in order:
        with SessionLocal() as db: db.query(DL.DeadLetter).update({"next_at": M.now_ms() + 9e9}); db.get(DL.DeadLetter, ls[k][0]).next_at = 0; bad.clear() if k else bad.update(TOK); db.commit(); DL.run_once(db)
    want = {ls[0][1]["row"]: "failed", ls[1][1]["row"]: "sent"}; assert {i: s for i, s, _ in rows()} == want
def test_a_row_another_receipt_failed_is_not_turned_into_sent(client, admin, sent):
    out, _ = failed_once(client, admin, sent); ok = next(i for i, s, _ in rows() if s == "sent")
    with SessionLocal() as db: r = db.get(M.PushSend, ok); r.status, r.error = "failed", "InvalidCredentials"; db.commit()
    again(); assert {i: s for i, s, _ in rows()} == {ok: "failed", letters()[0][1]["row"]: "sent"}
def test_a_row_that_is_not_this_persons_is_never_changed(client, admin, sent):
    out, _ = failed_once(client, admin, sent)
    with SessionLocal() as db: x = M.PushSend(user_id="u5", kind="message", provider="expo", status="failed"); db.add(x); db.commit(); xid = x.id
    put(letters()[0][0], row=xid); again()
    with SessionLocal() as db: assert db.get(M.PushSend, xid).status == "failed"
    assert out == [TOK[1]]
@pytest.mark.parametrize("old", [True, False])
def test_another_providers_device_is_counted_once(client, admin, sent, old):
    with SessionLocal() as db: db.add(M.PushToken(token="fcm_x", user_id="u4", platform="android", provider="fcm")); db.commit()
    failed_once(client, admin, sent); n = sum(s == "skipped" for _, s, _ in rows()); assert n == 1
    if old: put(letters()[0][0], tokenKey=None, kind="account", data={})
    again()
    with SessionLocal() as db: assert db.query(M.PushSend).filter_by(provider="fcm").count() == 1
