"""The admin's defaults for new accounts reach a new account, by every way in, and nobody else. And every way in has the same door: kill switch, admin switch, age."""
import datetime as dt
import pytest
from types import SimpleNamespace as N
from fastapi import HTTPException
from sqlalchemy import select
from app import main, models as M, new_accounts as A, routes_identity as I, user_app, v2common as V

ADULT, TEEN, CHILD = "1990-01-01", f"{dt.date.today().year - 15}-01-01", f"{dt.date.today().year - 9}-01-01"
REQ = N(client=N(host="127.0.0.9"), headers={})
class saved:
    """What the admin saved; everything else as it is. Beside it, what isn't proved here (bot check, codes, rate limits) is out of the way."""
    def __init__(self, **v): self.v = {k.replace("__", "."): x for k, x in v.items()}
    def __enter__(self):
        from app import botcheck, routes_security, refresh_tokens, routes_trust
        real = user_app.setting
        def ask(db, path, *a):
            if path in self.v:
                if self.v[path] == "BROKEN": raise ValueError(path)
                return self.v[path]
            return real(db, path, *a)
        self.keep = [(user_app, "setting", real), (botcheck, "check", botcheck.check), (routes_security, "start_session", routes_security.start_session), (refresh_tokens, "issue", refresh_tokens.issue), (refresh_tokens, "sid_of", refresh_tokens.sid_of), (I, "issue_otp", I.issue_otp), (I, "enforce", I.enforce), (main, "enforce", main.enforce), (I, "client_ip", I.client_ip)]
        for m, n, f in ((user_app, "setting", ask), (botcheck, "check", lambda *a: None), (routes_security, "start_session", lambda *a, **k: "tok"), (refresh_tokens, "issue", lambda *a: "rt"), (refresh_tokens, "sid_of", lambda t: "sid"), (I, "issue_otp", lambda db, u, *a: db.commit() or {"sent": True}), (I, "enforce", lambda *a, **k: None), (main, "enforce", lambda *a, **k: None), (I, "client_ip", lambda r: "127.0.0.9")): setattr(m, n, f)
        self.keep += [(routes_trust, "ua", routes_trust.ua)]; routes_trust.ua = ask
    def __exit__(self, *a):
        for m, n, f in self.keep: setattr(m, n, f)
n = [0]
def by_password(db, birth): return main.signup(main.SignUp(email=f"na{n[0]}@b.co", password="Strong1pass", name="N", handle=f"nauser{n[0]}", birthDate=birth), REQ, db)
def by_code(db, birth): return I.register(I.RegisterIn(handle=f"nauser{n[0]}", name="N", email=f"na{n[0]}@b.co", birthDate=birth), REQ, db)
WAYS = {"password": by_password, "code": by_code}
def make(S, way, birth=ADULT):
    n[0] += 1
    with S() as db:
        try: WAYS[way](db, birth)
        except HTTPException as e: db.rollback(); assert db.scalar(select(M.User).where(M.User.email == f"na{n[0]}@b.co")) is None; return e.status_code
        u = db.scalar(select(M.User).where(M.User.email == f"na{n[0]}@b.co")); p = V.prof(u); h = (u.settings or {}).get("hush") or {}
        return N(private=p["social_private"], who=p["who_can_message"], receipts=p["chat_read_receipts"], seen=u.last_seen_visible, typing=h.get("typingVisible"), fade=h.get("defaultFadeSec"), hidden=p["hidden"], teen=bool(p.get("teen")), birth=p.get("birthDate"))
TODAY = dict(private=False, who="everyone", receipts=True, typing=None, fade=None, hidden=False, teen=False)
def same(r, **over): assert not isinstance(r, int), r; want = {**TODAY, **over}; got = {k: getattr(r, k) for k in want}; assert got == want, got

def as_today_without_a_saved_value(S):
    with saved():
        for w in WAYS: r = make(S, w); same(r); assert r.seen is not False
def each_default_reaches_the_new_account(S):
    for w in WAYS:
        for k, v, over in (("defaults.glow.privateProfile", True, {"private": True}), ("defaults.hush.whoCanMessage", "friends", {"who": "friends"}), ("defaults.hush.whoCanMessage", "nobody", {"who": "nobody"}), ("defaults.hush.readReceipts", False, {"receipts": False}),
                           ("defaults.hush.typing", False, {"typing": False}), ("defaults.hush.fadeTimer", "1h", {"fade": 3600}), ("defaults.hush.fadeTimer", "24h", {"fade": 86400}), ("defaults.hush.fadeTimer", "7d", {"fade": 604800}), ("defaults.hush.lastSeen", "friends", {"seen": False}), ("defaults.hush.lastSeen", "nobody", {"seen": False})):
            with saved(**{k.replace(".", "__"): v}): same(make(S, w), **over)
def a_wide_or_unreadable_value_is_todays(S):
    for k, vs in (("defaults.glow.privateProfile", (False, None, "yes", 1, "BROKEN")), ("defaults.hush.whoCanMessage", ("everyone", None, "all", 5, "BROKEN")), ("defaults.hush.readReceipts", (True, None, 0, "off", "BROKEN")), ("defaults.hush.typing", (True, None, 0, "BROKEN")), ("defaults.hush.fadeTimer", ("off", None, 3600, "2h", [], "BROKEN")), ("defaults.hush.lastSeen", ("everyone", None, 0, "BROKEN"))):
        for v in vs:
            with saved(**{k.replace(".", "__"): v}): r = make(S, "code"); same(r); assert r.seen is not False, (k, v)
def a_teen_is_never_made_wider(S):
    # Sign-up is 18+ on this base whatever is saved (routes_trust.may_sign_up), so a 15-year-old gets no account at all, by every way in, even with wide defaults (was: made with teen defaults, when 13+ could sign up).
    with saved(defaults__hush__whoCanMessage="everyone", defaults__glow__privateProfile=False, safety__minAge=13):
        for w in WAYS: assert make(S, w, TEEN) == 403
def nobody_else_is_touched(S):
    with S() as db: before = {u.id: (u.profile, u.settings, u.last_seen_visible) for u in db.scalars(select(M.User))}
    with saved(defaults__glow__privateProfile=True, defaults__hush__whoCanMessage="nobody", defaults__hush__readReceipts=False, defaults__hush__lastSeen="nobody", defaults__hush__typing=False, defaults__hush__fadeTimer="1h"): make(S, "code"); make(S, "password")
    with S() as db: assert before == {u.id: (u.profile, u.settings, u.last_seen_visible) for u in db.scalars(select(M.User)) if u.id in before}
def what_a_person_chooses_later_stays(S):
    with saved(defaults__glow__privateProfile=True):
        make(S, "code")
        with S() as db:
            u = db.scalar(select(M.User).where(M.User.email == f"na{n[0]}@b.co")); I.patch_profile(I.ProfilePatch(social_private=False), u, db); assert V.prof(u)["social_private"] is False
def the_same_door_for_every_way_in(S):
    for w in WAYS:
        with saved(): assert make(S, w, CHILD) == 403 and make(S, w, None) == 400 and make(S, w, "nonsense") == 400 and make(S, w, "2999-01-01") == 400; same(make(S, w))
        with saved(access__signupOpen=False): assert make(S, w) == 403
        with saved():
            with S() as db: db.merge(M.KV(ns="kill", key="signups", value={"on": True})); db.commit()
            assert make(S, w) == 503
            with S() as db: db.merge(M.KV(ns="kill", key="signups", value={"on": False})); db.commit()
            same(make(S, w))
        with saved(safety__ageGate=False): assert make(S, w, None) == 400      # the date is asked always: the switch no longer turns it off (was: an account without a date)
        with saved(): assert make(S, w).birth == ADULT

def paid_loops_need_their_switch(S):
    from app import realtime
    keep = realtime.feature; on = [True]; realtime.feature = lambda db, u, f: on[0] if f == "paidLoops" else keep(db, u, f)
    def do(f):
        with S() as db:
            try: return f(db.get(M.User, "usr_riya"), db)
            except HTTPException as e: db.rollback(); return e.status_code
    new = lambda i, paid: do(lambda u, db: main.create_loop(main.LoopIn(id=i, title="A loop", template="t", paidOnly=paid, draft={}), u, db)["paidOnly"])
    put = lambda i, **kw: do(lambda u, db: main.patch_loop(i, main.LoopPatch(**kw), u, db)["paidOnly"])
    try:
        assert new("pl_on1", True) is True and new("pl_free", False) is False and put("pl_free", paidOnly=True) is True and put("pl_free", paidOnly=False) is False
        on[0] = False
        assert new("pl_x", True) == 403 and do(lambda u, db: db.get(M.Loop, "pl_x")) is None and new("pl_free2", False) is False
        assert put("pl_free", paidOnly=True) == 403 and put("pl_free", paidOnly=False) is False and put("pl_free", silent=True) is False and put("pl_on1", paidOnly=True) is True and put("pl_on1", silent=True) is True and put("pl_on1", paidOnly=False) is False and put("pl_on1", paidOnly=True) == 403
    finally: realtime.feature = keep

CASES = [paid_loops_need_their_switch, as_today_without_a_saved_value, each_default_reaches_the_new_account, a_wide_or_unreadable_value_is_todays, a_teen_is_never_made_wider, nobody_else_is_touched, what_a_person_chooses_later_stays, the_same_door_for_every_way_in]
@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)

def test_an_account_is_made_nowhere_else():
    """A third way in would need the same door and the same defaults."""
    import pathlib, re
    root = pathlib.Path(main.__file__).parent
    assert sorted(f"{p.name}" for p in root.rglob("*.py") if p.name != "seed.py" for _ in re.findall(r"= M\.User\(", p.read_text())) == ["main.py", "review_account.py", "routes_identity.py"]   # review_account.py (#389): staff-made store-review account, no date (never a known adult), signs in by password only while staff set one
