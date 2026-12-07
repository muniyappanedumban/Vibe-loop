"""One-tap pause: at most seven days, whatever is stored, and account / security alerts always arrive."""
import pytest
from app import push
from app.push import CATEGORY, PAUSE_MAX_MIN, paused_until

NOW, MAX = 1_800_000_000_000, PAUSE_MAX_MIN * 60_000


def test_pause_is_bounded_and_bad_values_are_no_pause():
    assert paused_until({"pushPausedUntil": NOW + 1}, NOW) == NOW + 1 and paused_until({"pushPausedUntil": NOW + MAX}, NOW) == NOW + MAX
    for v in (NOW, NOW - 1, NOW + MAX + 1, 10 ** 14, 10 ** 30, float("inf"), float("nan"), float(NOW + 5), True, "1800000000001", [NOW + 1], {}, None, 0, -1):
        assert paused_until({"pushPausedUntil": v}, NOW) is None, v
    assert paused_until({}, NOW) is None and paused_until(None, NOW) is None

@pytest.mark.parametrize("kind", ["security", "login", "new_device", "account", "approval", "test", "copyright", "something_new"])
def test_account_and_unknown_kinds_are_never_paused(kind): assert CATEGORY.get(kind, "account") == "account"


def test_budget_bad_values_are_no_limit():
    for v in (0, -1, 61, 10 ** 9, "5", 5.0, True, None, [5], {}): assert push.push_budget({"push": {"budgetPerHour": v}}) is None, v
    assert push.push_budget({"push": {"budgetPerHour": 5}}) == 5
    for s in (None, {}, {"push": None}, {"push": "x"}): assert push.push_budget(s) is None

def _sent(monkeypatch, uid, kind):
    """Runs the real gate; True if it got as far as sending."""
    from app import models as M
    from app.db import SessionLocal
    with SessionLocal() as db: before = db.query(M.PushSend).filter(M.PushSend.user_id == uid).count()
    push._send(uid, kind, "t", "b", {})
    with SessionLocal() as db: return db.query(M.PushSend).filter(M.PushSend.user_id == uid).count() > before

@pytest.mark.parametrize("until,message", [(None, True), ("in", False), ("far", True), ("text", True)])
def test_through_the_gate(client, riya, monkeypatch, until, message):
    from app import models as M
    from app.db import SessionLocal
    now = M.now_ms(); val = {None: None, "in": now + 3_600_000, "far": 10 ** 14, "text": "forever"}[until]
    with SessionLocal() as db:
        x = db.get(M.User, "usr_riya"); x.settings = {**(x.settings or {}), "pushPausedUntil": val}
        db.add(M.PushToken(user_id="usr_riya", token="fcm-test-token", provider="fcm", platform="android")); db.commit()
    assert _sent(monkeypatch, "usr_riya", "security") is True                                 # whatever is stored
    assert _sent(monkeypatch, "usr_riya", "comment") is message
    for kind in ("addon", "jobs"): assert _sent(monkeypatch, "usr_riya", kind) is message      # no category, but nothing about the account

def test_api_limits(client, riya):
    assert client.put("/me/push-pause", headers=riya, json={"minutes": PAUSE_MAX_MIN + 1}).status_code == 422
    r = client.put("/me/push-pause", headers=riya, json={"minutes": PAUSE_MAX_MIN}).json()["pausedUntil"]; assert client.get("/me/push-prefs", headers=riya).json()["pausedUntil"] == r
    assert client.put("/me/push-pause", headers=riya, json={"minutes": None}).json()["pausedUntil"] is None
