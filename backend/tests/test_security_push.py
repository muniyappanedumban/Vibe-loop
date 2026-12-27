"""Security pushes always go out, retries included; every security event that matters sends one. Most of this needs no database."""
import pytest
from app import models as M, push
from app.db import SessionLocal
from tests.conftest import login


class Resp:
    status_code = 200
    def __init__(self, n): self.n = n
    def json(self): return {"data": [{"status": "ok"} for _ in range(self.n)]}


class FakeDB:
    """Just enough of a Session for push._send."""
    user = None; info = {}
    def scalars(self, q): return self
    def all(self): return [M.PushToken(token="ExponentPushToken[a]", user_id="u", platform="ios", provider="expo")]
    def get(self, model, k): return FakeDB.user if model is M.User else None
    def scalar(self, q): return None
    def execute(self, q): return self
    def add(self, o): pass
    flush = commit = rollback = close = lambda self: None
    def refresh(self, *a, **k): pass


NIGHT = {"quietHours": {"on": True, "from": 0, "to": 24, "tzOffsetMin": 0}}
HELD = {"quiet hours": {"quietHours": {"on": True, "from": 1, "to": 1}}, "category off": {"push": {"account": False}}, "focus": {"focus": {"active": "sleep"}}, "none": {}}


@pytest.fixture
def sent(monkeypatch):
    out = []
    monkeypatch.setattr(push, "SessionLocal", FakeDB); monkeypatch.setattr(push, "SYNC", True)
    from app import session_end
    monkeypatch.setattr(session_end, "live", lambda db, u: [] if u.suspended else db.all())   # which phones count is test_push_session's
    from app import config_resolver as CR, focus_modes as FM, realtime, routes_integrations as RI
    monkeypatch.setattr(RI, "get_config", lambda db, k: {}); monkeypatch.setattr(realtime, "feature", lambda *a: True)
    from app import user_app; monkeypatch.setattr(user_app, "setting", lambda *a, **k: None)      # the admin settings a push reads (sandbox, preview): none set
    monkeypatch.setattr(push, "in_quiet_hours", lambda s, now=None: bool((s.get("quietHours") or {}).get("on")))
    monkeypatch.setattr(FM, "gate", lambda db, u, m, d: (u.settings.get("focus") or {}).get("active") is None)
    monkeypatch.setattr(CR, "resolve", lambda *a, **k: {"modules": {"chat": True, "social": True}})      # no side is switched off
    from app import notif_rules as NR
    for n, v in (("is_priority", False), ("allow", True), ("hold_for_digest", False), ("style", ("default", "default"))): monkeypatch.setattr(NR, n, lambda *a, _v=v: _v)
    monkeypatch.setattr(push.httpx, "post", lambda url, json=None, **k: out.extend(json) or Resp(len(json)))
    return out


@pytest.fixture(autouse=True)
def open_slot(monkeypatch):
    if hasattr(push, "_security_slot"): monkeypatch.setattr(push, "_security_slot", lambda *a: 0)


def user(**s): FakeDB.user = M.User(id="u", settings=s, profile={}, suspended=False)


@pytest.mark.parametrize("why", list(HELD))
def test_unit_a_security_push_is_never_held(sent, why): user(**HELD[why]); push.queue("u", "security", "t", "b"); assert len(sent) == 1


@pytest.mark.parametrize("why", list(HELD))
def test_unit_a_retried_security_push_is_never_held(sent, why):
    """What the dead-letter queue calls: no force."""
    user(**HELD[why]); push._send("u", "security", "t", "b", {}, module=None, _retrying=True); assert len(sent) == 1


@pytest.mark.parametrize("why", ["quiet hours", "category off", "focus"])
def test_unit_control_other_account_pushes_are_still_held(sent, why): user(**HELD[why]); push.queue("u", "approval", "t", "b"); assert not sent


def test_unit_a_suspended_account_gets_none(sent): user(); FakeDB.user.suspended = True; push.queue("u", "security", "t", "b"); assert not sent


def test_unit_table_is_text_only():
    from app.security_push import EVENTS, text_for
    for t, b in EVENTS.values(): assert t and b and len(t) <= 100 and len(b) <= 180 and "{" not in t + b
    assert text_for("sessions_revoked", "by staff @x") and text_for("sessions_revoked", "3 device(s)") is None and text_for("sign_in") is None


H = 3_600_000


def test_unit_limit_rule():
    v, out = {}, []
    for i in range(12): r, v = push.slot(v, 1000 + i); out.append(r)
    assert out == [0, 0, 0, 0, 0] + [None] * 7 and v["held"] == 7
    r, v = push.slot(v, 1000 + H - 1); assert r is None and v["held"] == 8                  # still inside the hour
    r, v = push.slot(v, 1004 + H + 1); assert r == 8 and v["held"] == 0                      # the next one carries the count
    r, v = push.slot(v, 1004 + H + 2); assert r == 0


def test_unit_never_more_than_the_limit_in_any_hour():
    v, sent_at = {}, []
    for now in range(0, 5 * H, 60_000):
        r, v = push.slot(v, now)
        if r is not None: sent_at.append(now)
    assert all(sum(t <= x < t + H for x in sent_at) <= push.SECURITY_PER_HOUR for t in sent_at) and len(sent_at) >= 5 * push.SECURITY_PER_HOUR - 1 and len(v["at"]) <= push.SECURITY_PER_HOUR


@pytest.mark.parametrize("v", [{}, {"at": None, "held": None}, {"at": [10 * H], "held": 0}])
def test_unit_odd_or_future_rows_do_not_silence_anyone(v): assert push.slot(v, 5 * H)[0] is not None


def test_unit_held_ones_are_not_sent_and_the_count_is(sent, monkeypatch):
    user(); monkeypatch.setattr(push, "_security_slot", lambda *a: None); push.queue("u", "security", "t", "b"); assert not sent
    monkeypatch.setattr(push, "_security_slot", lambda *a: 7); push.queue("u", "security", "t", "b" * 400); assert "7 more like this" in sent[0]["body"] and len(sent[0]["body"]) <= 180


def test_unit_if_the_limit_cannot_be_checked_it_is_sent(sent, monkeypatch):
    def boom(*a): raise RuntimeError("db down")
    user(); monkeypatch.setattr(push, "_security_slot", boom); push.queue("u", "security", "t", "b"); assert len(sent) == 1


def test_unit_other_kinds_are_not_limited_here(sent, monkeypatch):
    def boom(*a): raise AssertionError("not for this kind")
    user(); monkeypatch.setattr(push, "_security_slot", boom); push.queue("u", "approval", "t", "b"); assert len(sent) == 1


# Every SecurityEvent kind in the code: pushed from the table, pushed by its own code, or quiet on purpose (with the reason).
OWN_PUSH = {"new_device", "mfa_failed", "password_guessing"}
QUIET = {"password_wrong": "one wrong password is an everyday slip; many of them are password_guessing, which tells the person",
    "device_renamed": "a name the person gave their own device; nothing about access changes", "sign_out": "a sign-out on that phone, told later: the person just did it, and only their own code can say it", "sign_in": "new devices have their own push", "session_revoked": "the person just did it on a device they hold", "sessions_revoked": "by the person; by staff is pushed", "email_change_failed": "the start was pushed",
         "step_up": "normal use", "step_up_failed": "normal use; 2-step failures have their own alert", "deletion_cancelled": "the person just did it", "appeal_sent": "the person just did it", "appeal_decided": "notify() pushes it",
         "restricted": "shown in Account standing", "account_mode": "not a security change", "profile_change": "the person just did it; it stands in My activity", "settings_change": "the person just did it; it stands in My activity", "account_deactivated": "the person just did it; its push tokens are removed", "account_reactivated": "a sign-in, which has its own alert", "device_approved": "the request was pushed", "device_denied": "the request was pushed"}


def kinds_in_code():
    import ast, pathlib
    out, odd = set(), set()
    for p in pathlib.Path(M.__file__).parent.rglob("*.py"):
        if p.name in ("rights.py", "routes_subs.py", "plan_extras.py", "hood_plus.py", "routes_recon.py", "plan_now.py", "plan_pause.py", "film_songs.py", "play_billing.py", "plan_terms.py", "plan_give.py", "plan_seats.py"): continue      # their event()/_event() is another table (hood_plus: a town's event; routes_recon: a payment session's history; plan_now, plan_pause, play_billing, plan_terms, plan_give, plan_seats: a subscription's; film_songs: a song's rights)
        for n in ast.walk(ast.parse(p.read_text())):
            if isinstance(n, ast.Call) and len(n.args) >= 3 and (n.func.id if isinstance(n.func, ast.Name) else "") in ("event", "sec_event", "_event"):
                vals = [x.value for x in ast.walk(n.args[2]) if isinstance(x, ast.Constant) and isinstance(x.value, str)]
                if vals: out |= set(vals)
                elif p.name not in ("routes_recovery.py", "routes_trust.py", "routes_password.py", "routes_security.py"): odd.add(p.name)      # thin wrappers passing their own argument on
    return out, odd


def test_unit_every_event_kind_is_decided():
    from app.security_push import EVENTS
    kinds, odd = kinds_in_code(); kinds = {k for k in kinds if k.replace("_", "").isalnum()}
    assert len(kinds) > 18 and not odd, (sorted(kinds), odd)
    assert not (kinds - set(EVENTS) - OWN_PUSH - set(QUIET)), sorted(kinds - set(EVENTS) - OWN_PUSH - set(QUIET))


def test_unit_after_commit_only_and_once(monkeypatch):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    import app.security_push  # noqa: F401
    monkeypatch.setattr(push, "SYNC", True); q = []; monkeypatch.setattr(push, "queue", lambda *a, **k: q.append((a, k)))
    eng = create_engine("sqlite://"); M.SecurityEvent.__table__.create(eng); n = iter(range(1, 99))
    ev = lambda kind, detail="": M.SecurityEvent(id=next(n), user_id="u", kind=kind, detail=detail, ip="1.2.3.4")   # noqa: E731
    with Session(eng) as db:
        db.add(ev("2fa_off", "SECRET")); db.flush(); assert not q
        db.rollback(); db.commit(); assert not q
        db.add(ev("2fa_off", "SECRET")); db.add(ev("sign_in")); db.commit(); db.commit()
    assert [a[1] for a, _ in q] == ["security"] and q[0][1] == {"force": True} and "SECRET" not in str(q) and "1.2.3.4" not in str(q)


def test_unit_a_queue_failure_does_not_break_the_change(monkeypatch):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    import app.security_push  # noqa: F401
    def boom(*a, **k): raise RuntimeError("x")
    monkeypatch.setattr(push, "SYNC", True); monkeypatch.setattr(push, "queue", boom); eng = create_engine("sqlite://"); M.SecurityEvent.__table__.create(eng)
    with Session(eng) as db: db.add(M.SecurityEvent(id=1, user_id="u", kind="2fa_off", detail="", ip="")); db.commit(); assert db.query(M.SecurityEvent).count() == 1


def test_unit_the_commit_never_waits_for_a_second_connection(monkeypatch, tmp_path):
    """The request still holds its connection inside after_commit: with a pool of one, a lookup there waits the whole pool timeout."""
    import threading, time
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    from sqlalchemy.pool import QueuePool
    import app.security_push  # noqa: F401
    q, came = [], threading.Event()
    monkeypatch.setattr(push, "SYNC", False); monkeypatch.setattr(push, "queue", lambda *a, **k: (q.append(a[2]), came.set()))
    eng = create_engine(f"sqlite:///{tmp_path}/p.db", poolclass=QueuePool, pool_size=1, max_overflow=0, pool_timeout=4, connect_args={"check_same_thread": False}); M.SecurityEvent.__table__.create(eng)
    with Session(eng) as db:
        t = time.monotonic(); db.add(M.SecurityEvent(id=1, user_id="u", kind="2fa_off", detail="", ip="")); db.commit(); took = time.monotonic() - t
    assert took < 1, f"the commit waited {took:.1f} s"
    assert came.wait(3) and q == ["Two-factor sign-in was turned off"]; time.sleep(0.2); assert len(q) == 1
    came.clear()
    with Session(eng) as db:   # and an event that a savepoint took back is looked up there too
        try:
            with db.begin_nested(): db.add(M.SecurityEvent(id=2, user_id="u", kind="2fa_on", detail="", ip="")); db.flush(); raise ValueError
        except ValueError: pass
        db.commit()
    assert not came.wait(0.7) and len(q) == 1


# ---------- over HTTP ----------
@pytest.fixture
def q(monkeypatch):
    monkeypatch.setattr(push, "SYNC", True); out = []; real = push.queue
    monkeypatch.setattr(push, "queue", lambda uid, kind, title, body, data=None, force=False: out.append((uid, kind, title)) if kind == "security" else real(uid, kind, title, body, data, force))
    return out


def titles(q, uid="usr_riya"): return [t for u, _, t in q if u == uid]


def test_staff_2fa_reset_and_sign_out_everywhere(client, riya, admin, q):
    assert client.post("/admin/users/usr_riya/2fa-reset", headers=admin).status_code == 200; assert "Two-factor sign-in was reset by LoopVib support" in titles(q)
    assert client.post("/admin/users/usr_riya/sessions/revoke", headers=admin).status_code == 200; assert "LoopVib signed you out everywhere" in titles(q)


def test_deletion(client, riya, q):
    assert client.post("/me/delete", headers=riya, json={"confirm": client.get("/me", headers=riya).json()["handle"]}).status_code == 200
    assert "Your account is scheduled to be deleted" in titles(q)


def test_turning_2fa_off(client, riya, q, monkeypatch):
    from app import routes_security as SEC
    with SessionLocal() as db: db.get(M.User, "usr_riya").totp_secret = "x"; db.commit()
    monkeypatch.setattr(SEC, "check_second_factor", lambda *a: "totp")
    assert client.post("/me/2fa/disable", headers=riya, json={"code": "123456"}).status_code == 200; assert titles(q).count("Two-factor sign-in was turned off") == 1


@pytest.mark.parametrize("action,n", [("revoke", 1), ("grant", 0)])
def test_guardian(client, admin, q, action, n):
    with SessionLocal() as db: u = db.get(M.User, "u1"); u.profile = {**(u.profile or {}), "teen": True, "birthDate": "2012-01-01"}; db.commit()
    r = client.post("/admin/users/u1/guardian-consent", headers=admin, json={"action": action, "note": "parent asked for it"}); assert r.status_code == 200, r.text
    assert titles(q, "u1").count("Guardian consent withdrawn") == n


def test_the_limit_is_per_account_and_alert_and_shared(client, monkeypatch):
    monkeypatch.undo()
    got = [push._security_slot("usr_riya", "A") for _ in range(8)]; assert got == [0] * push.SECURITY_PER_HOUR + [None] * (8 - push.SECURITY_PER_HOUR)
    assert push._security_slot("usr_riya", "B") == 0 and push._security_slot("u1", "A") == 0


def test_two_workers_at_once_never_exceed_it(client, monkeypatch):
    import threading
    monkeypatch.undo(); out = []; b = threading.Barrier(8)
    def go(): b.wait(); out.append(push._security_slot("usr_riya", "race"))
    ts = [threading.Thread(target=go) for _ in range(8)]; [t.start() for t in ts]; [t.join(20) for t in ts]
    assert len(out) == 8 and sum(x is not None for x in out) == push.SECURITY_PER_HOUR


@pytest.mark.parametrize("ahead", [0, 2_000, 10_000, 24 * H])
def test_unit_stamps_from_the_future_count_and_hold_for_an_hour_at_most(ahead):
    now = 10 * H; r, v = push.slot({"at": [now + ahead] * push.SECURITY_PER_HOUR, "held": 0}, now)
    assert r is None and v == {"at": [now] * push.SECURITY_PER_HOUR, "held": 1}
    assert push.slot(v, now + H - 1)[0] is None and push.slot(v, now + H + 1)[0] == 1


@pytest.mark.parametrize("apart", [1_000, 6_000, 60_000, H // 2])
def test_unit_two_servers_whose_clocks_differ_never_forget_each_others(apart):
    """The slot rule alone, if a time ever came from two clocks again. Less than an hour apart; further apart it can't hold, which is why the time is the database's."""
    v, sent = {}, 0
    for i in range(40):
        r, v = push.slot(v, 100 * H + i * 1000 + (apart if i % 2 else 0)); sent += r is not None
    assert sent == push.SECURITY_PER_HOUR


@pytest.mark.parametrize("at", [["x"], [None], [float("nan")], [float("inf")], [True], [[1]], [{}], "abc", 5, None, [-10**18]])
def test_unit_things_that_are_no_times_are_dropped_and_the_row_is_repaired(at):
    r, v = push.slot({"at": at, "held": 0}, 5 * H); assert r == 0 and v == {"at": [5 * H], "held": 0}


@pytest.mark.parametrize("row", [None, [], ["x"], "text", 5, True])
def test_unit_a_row_that_is_no_dict_is_empty_and_repaired(row): assert push.slot(row, 5 * H) == (0, {"at": [5 * H], "held": 0})


@pytest.mark.parametrize("held", ["x", None, -3, float("nan"), True, [1]])
def test_unit_an_odd_count_is_none(held): assert push.slot({"at": [], "held": held}, 5 * H)[0] == 0


def test_unit_the_time_is_the_databases_and_read_after_the_lock(monkeypatch):
    """The fake database answers the row first and its clock second; this server's own clock is far off and must not matter."""
    row = M.KV(ns="sec_push", key="k", value={"at": [1_050_000] * push.SECURITY_PER_HOUR, "held": 0}); asked, waits = [], []
    class DB:
        def get_bind(self): return type("B", (), {"dialect": type("D", (), {"name": "postgresql"})})
        def execute(self, q): (waits if "SET LOCAL lock_timeout" in str(q) else asked).append("insert")
        def scalar(self, q): sql = str(q); asked.append("clock" if "clock_timestamp" in sql else "row"); return 1_060_000 if asked[-1] == "clock" else row
        def commit(self): asked.append("commit")
        def close(self): pass
    monkeypatch.undo(); monkeypatch.setattr(push, "SessionLocal", DB); monkeypatch.setattr(M, "now_ms", lambda: 10 ** 13)
    assert push._security_slot("u", "t") is None and row.value["held"] == 1 and asked == ["insert", "row", "clock", "commit"]


def test_the_databases_clock(client):
    import time
    with SessionLocal() as db: assert abs(push._db_ms(db) - time.time() * 1000) < 5_000
    with SessionLocal() as db: a = push._db_ms(db); time.sleep(0.05); assert push._db_ms(db) >= a + 40      # it moves inside one transaction


def test_unit_the_mark():      # the same two are in mobile/test/pushOpen.test.ts
    assert push.mark("ExponentPushToken[abcDEF123_-xyz]", "usr_0123456789ab") == "dGA24eqfnzugbheTrHPIix" and push.mark("ExponentPushToken[q]", "usr_riya") == "1iafmHBgQan3fDFpVPnBQP"
@pytest.mark.parametrize("data", [{}, {"route": "Devices"}, {"for": "somebody else"}])
def test_unit_every_push_says_whose_it_is(sent, data, monkeypatch):
    """Per token, and without the person's id. A phone with several accounts opens it as that one and as no other."""
    toks = [M.PushToken(token=t, user_id="u", platform="ios", provider="expo") for t in ("ExponentPushToken[a]", "ExponentPushToken[b]")]
    from app import session_end
    monkeypatch.setattr(session_end, "live", lambda db, u: toks)
    user(); push.queue("u", "security", "t", "b", data); assert [m["data"]["for"] for m in sent] == [push.mark(t.token, "u") for t in toks] and len({m["data"]["for"] for m in sent}) == 2
    assert all(m["data"].get(k) == v for m in sent for k, v in data.items() if k != "for")
def senders(root, files=None):
    """Who hands something to the push provider: EXPO_URL by its name or as push.EXPO_URL, or the address itself, in a call; def and async def."""
    import ast, pathlib
    out = set()
    for p in files or pathlib.Path(root).rglob("*.py"):
        for f in ast.walk(ast.parse(p.read_text())):
            if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for n in [x for c in ast.walk(f) if isinstance(c, ast.Call) for a in (*c.args, *[k.value for k in c.keywords]) for x in ast.walk(a)]:
                    if isinstance(n, ast.Name) and n.id == "EXPO_URL" or isinstance(n, ast.Attribute) and n.attr == "EXPO_URL" or isinstance(n, ast.Constant) and isinstance(n.value, str) and "exp.host/--/api/v2/push/send" in n.value: out.add((p.name, f.name))
    return out
def test_unit_there_is_one_place_that_sends(tmp_path):
    """_send (says whose it is); the goodbye and the reachability check, which open nothing. Another would have to say it too."""
    import pathlib
    at = senders(pathlib.Path(M.__file__).parent); assert at == {("push.py", "_ask_expo"), ("push.py", "_farewell"), ("routes_integrations.py", "test_expo")}, at
    for code in ("def f():\n httpx.post(EXPO_URL)", "def f():\n httpx.post(push.EXPO_URL)", "async def f():\n await c.post(url=push.EXPO_URL)", "def f():\n httpx.post('https://exp.host/--/api/v2/push/send')"):
        p = tmp_path / "x.py"; p.write_text(code); assert senders(None, [p]) == {("x.py", "f")}, code


def test_safety_alerts_also_go_by_mail_to_a_confirmed_address_when_switched_on(client, riya, monkeypatch):
    """A new sign-in and a change to how the account is protected: one mail each, five an hour at most, no device, code or address in it. OFF, or an address nobody confirmed: none."""
    from app import config, security_push as SP
    from app.config_resolver import BASE
    from app.providers import smtp
    from app.routes_security import event
    monkeypatch.undo()      # the real hourly limit
    assert BASE["features"]["securityMail"] is False
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setattr(push, "_submit", lambda f, *a: f(*a))
    out = []; monkeypatch.setattr(smtp, "config", lambda db: {"host": "x"}); monkeypatch.setattr(smtp, "send_note", lambda c, **k: out.append(k) or {"ok": True})
    def happens(kind, ok=True):
        with SessionLocal() as db:
            u = db.get(M.User, "usr_riya"); u.email_verified = ok; event(db, u, kind, "Pixel 9 of Meera", "10.0.0.7"); db.commit(); return u.email
    happens("new_device"); happens("2fa_off"); assert out == []                                   # the switch is off
    monkeypatch.setitem(BASE["features"], "securityMail", True)
    happens("new_device", ok=False); assert out == []                                             # not a confirmed address
    to = happens("new_device"); happens("2fa_off")
    assert [m["to"] for m in out] == [to, to] and out[0]["subject"] == "LoopVib: " + SP.NEW_DEVICE[0] and "Two-factor sign-in was turned off" in out[1]["body"]
    assert not any(w in m["body"] for m in out for w in ("Pixel", "Meera", "10.0.0", to))
    happens("sign_in"); assert len(out) == 2                                                      # an ordinary sign-in is no alarm
    for _ in range(8): happens("new_device")
    assert len([m for m in out if m["subject"].endswith(SP.NEW_DEVICE[0])]) == push.SECURITY_PER_HOUR


def test_a_safety_mail_that_fails_is_kept_and_tried_again_without_the_address(client, riya, monkeypatch):
    from app import config, deadletter as DL
    from app.config_resolver import BASE
    from app.providers import smtp
    from app.routes_security import event
    monkeypatch.undo(); monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setattr(push, "_submit", lambda f, *a: f(*a)); monkeypatch.setitem(BASE["features"], "securityMail", True)
    out, up = [], [False]; monkeypatch.setattr(smtp, "config", lambda db: {"host": "x"})
    monkeypatch.setattr(smtp, "send_note", lambda c, **k: out.append(k) or ({"ok": True} if up[0] else {"ok": False, "message": f"450 {k['to']} later"}))
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.email_verified = True; to = u.email; event(db, u, "new_device", "Pixel 9", "10.0.0.7"); db.commit()
    def letter():
        with SessionLocal() as db: return db.query(DL.DeadLetter).filter_by(source="mail").one()
    def due():
        with SessionLocal() as db: db.query(DL.DeadLetter).filter_by(source="mail").one().next_at = 0; db.commit(); DL.run_once(db)
    d = letter(); assert d.status == "open" and to not in str(d.payload) + d.error and len(out) == 1
    due(); assert (letter().status, letter().attempts, len(out)) == ("open", 1, 2)                  # still down: later again
    up[0] = True; due(); assert letter().status == "done" and out[-1]["to"] == to and "When: " in out[-1]["body"]
    due(); assert len(out) == 3                                                                      # sent once, not again
    with SessionLocal() as db: x = db.query(DL.DeadLetter).filter_by(source="mail").one(); x.status = "open"; db.get(M.User, "usr_riya").email_verified = False; db.commit()
    due(); assert letter().status == "dropped" and len(out) == 3                                     # nobody to tell any more
