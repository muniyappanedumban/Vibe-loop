"""A phone's push token belongs to the sign-in that registered it: when that ends, in any way, the phone gets nothing more of that account."""
import ast, os, pathlib, re, subprocess, sys
import pytest
from sqlalchemy import event, select
from app import models as M, push, session_end
from app.config import ACCESS_TTL_MIN
from app.db import SessionLocal, engine
from tests.conftest import login
from tests.turns import blocked

APP = pathlib.Path(__file__).resolve().parent.parent / "app"
T = "ExponentPushToken[ses%s]"
EMAIL = "riya@vibeloop.app"
UID = "usr_riya"


@pytest.fixture(autouse=True)
def no_expo(monkeypatch):
    """Nothing leaves the machine: Expo's sender answers here. A case that looks at what was sent sets its own post over this one."""
    class R: status_code = 200; text = ""; json = staticmethod(lambda: {"data": []})
    monkeypatch.setattr(push.httpx, "post", lambda *a, **k: R()); monkeypatch.setattr(push, "SYNC", True)   # inline: a send on the pool could outlive this stub (the farewell of _signout_others did)


def reg(client, h, n): r = client.post("/push/token", headers=h, json={"token": T % n, "platform": "ios"}); assert r.status_code == 200, r.text
def done(r): assert r.status_code == 200, r.text; return r   # a case proves nothing when the action it is about was refused
def tokens(uid=UID):
    with SessionLocal() as db: return sorted(re.search(r"ses(\w+)", t).group(1) for t in db.scalars(select(M.PushToken.token).where(M.PushToken.user_id == uid, M.PushToken.token.like("%[ses%"))))
def live(uid=UID):
    with SessionLocal() as db: return sorted(re.search(r"ses(\w+)", t.token).group(1) for t in session_end.live(db, db.get(M.User, uid)) if "[ses" in t.token)
def sid(h): from app.refresh_tokens import sid_of; return sid_of(h["Authorization"][7:])
def old(n, uid=UID):
    with SessionLocal() as db: db.add(M.PushToken(token=T % n, user_id=uid, platform="ios", provider="expo")); db.commit()

@pytest.fixture()
def three(client):
    """Riya on phone 1 and phone 2, an old row without a session, and someone else."""
    a, b, o = login(client, EMAIL), login(client, EMAIL), login(client, "u1@demo.vibeloop.app")
    reg(client, a, "1"); reg(client, b, "2"); reg(client, o, "other"); old("old")
    yield a, b
    assert tokens("u1") == ["other"], "someone else's phone was touched"


def test_register_keeps_the_callers_session(client, three):
    a, b = three
    with SessionLocal() as db: assert db.get(M.PushToken, T % "1").session_id == sid(a) and db.get(M.PushToken, T % "2").session_id == sid(b)
    reg(client, b, "1")                                                          # signed in again on phone 1
    with SessionLocal() as db: assert db.get(M.PushToken, T % "1").session_id == sid(b)
    assert live() == ["1", "2", "old"]

def test_logout(client, three):
    assert client.post("/auth/logout", headers=three[0]).status_code == 200     # the app didn't know its push token
    assert tokens() == ["2"]

def test_revoke_one(client, three):
    assert client.delete(f"/me/sessions/{sid(three[0])}", headers=three[1]).status_code == 200
    assert tokens() == ["2"]

def test_revoke_others(client, three):
    r = client.post("/me/sessions/revoke-others", headers=three[1]); assert r.status_code == 200 and r.json()["revoked"] >= 1
    assert tokens() == ["2"] and client.get("/me", headers=three[0]).status_code == 401 and client.get("/me", headers=three[1]).status_code == 200

def test_logout_all(client, three):
    assert client.post("/auth/logout-all", headers=three[0]).status_code == 200
    assert tokens() == []
    with SessionLocal() as db: assert all(s.revoked_at for s in db.scalars(select(M.AuthSession).where(M.AuthSession.user_id == UID)))

def test_staff_revoke(client, three, admin):
    assert client.post(f"/admin/users/{UID}/sessions/revoke", headers=admin).status_code == 200
    assert tokens() == []

def test_theft(client, three):
    r = done(client.post("/auth/login", json={"email": EMAIL, "password": __import__("app.seed", fromlist=["x"]).DEMO_PASSWORD})).json()
    h = {"Authorization": f"Bearer {r['token']}"}; reg(client, h, "3")
    assert client.post("/auth/refresh", json={"refreshToken": r["refreshToken"]}).status_code == 200
    with SessionLocal() as db: k = db.get(M.KV, ("refresh", sid(h))); k.value = {**k.value, "rotAt": 1}; db.commit()
    assert client.post("/auth/refresh", json={"refreshToken": r["refreshToken"]}).status_code == 401
    assert tokens() == ["1", "2"]

def _direct(fn):
    with SessionLocal() as db: fn(db, db.get(M.User, UID)); db.commit()

def test_recovery_and_email_change(client, three):
    from app.routes_recovery import _signout_others
    _direct(_signout_others); assert tokens() == []

def test_two_factor_reset(client, three, admin):
    assert client.post(f"/admin/users/{UID}/2fa-reset", headers=admin).status_code == 200
    assert tokens() == []

def test_speakup_suspension(client, three):
    src = (APP / "routes_speakup.py").read_text(); i = src.index("u.suspended = True; u.token_version")
    assert "drop_tokens(db, uid)" in src[i:i + 200]

def test_suspended_or_deleted_gets_nothing(client, three):
    _direct(lambda db, u: setattr(u, "suspended", True)); assert live() == []
    _direct(lambda db, u: (setattr(u, "suspended", False), setattr(u, "settings", {"deletedAt": 1}))); assert live() == []


def test_registered_after_its_session_ended_is_not_sent_to(client, three):
    a, b = three; done(client.post("/auth/logout", headers=a))
    with SessionLocal() as db: db.add(M.PushToken(token=T % "late", user_id=UID, platform="ios", provider="expo", session_id=sid(a))); db.commit()
    assert live() == ["2"]

def test_session_of_someone_else_or_gone(client, three):
    with SessionLocal() as db:
        db.get(M.PushToken, T % "1").session_id = "ses_gone"; db.get(M.PushToken, T % "2").session_id = db.get(M.PushToken, T % "other").session_id; db.commit()
    assert live() == ["old"]

def _fam(h, **kv):
    with SessionLocal() as db: k = db.get(M.KV, ("refresh", sid(h))); k.value = {**k.value, **kv}; db.commit()

def test_expired_sign_in(client, three):
    a, b = three; now, ttl = M.now_ms(), ACCESS_TTL_MIN * 60_000
    _fam(a, exp=now - 1, rotAt=now - ttl - 1); assert live() == ["2", "old"]
    _fam(a, exp=now - 1, rotAt=now - ttl + 60_000); assert live() == ["1", "2", "old"]    # its access token still works
    _fam(a, exp=now + 60_000, rotAt=1); assert live() == ["1", "2", "old"]                # it can still renew

def test_token_version_counts(client, three):
    _direct(lambda db, u: setattr(u, "token_version", (u.token_version or 0) + 1)); assert live() == ["old"]

def test_sign_in_without_a_refresh_family(client, three):
    a, _ = three
    with SessionLocal() as db: db.delete(db.get(M.KV, ("refresh", sid(a)))); db.commit()
    assert live() == ["1", "2", "old"]
    with SessionLocal() as db: db.get(M.AuthSession, sid(a)).created_at = M.now_ms() - ACCESS_TTL_MIN * 60_000 - 1; db.commit()
    assert live() == ["2", "old"]

def test_one_query_however_many_phones(client, three):
    for i in range(5): reg(client, three[0], f"m{i}")
    with SessionLocal() as db:
        u = db.get(M.User, UID); n = []
        f = lambda *a: n.append(1)
        event.listen(engine, "before_cursor_execute", f)
        try: assert len(session_end.live(db, u)) >= 8
        finally: event.remove(engine, "before_cursor_execute", f)
    assert len(n) == 1

def test_send_uses_it(client, three, monkeypatch):
    sent = []
    class R: status_code = 200
    R.json = lambda self: {"data": [{"status": "ok"}] * 9}
    monkeypatch.setattr(push, "SYNC", True); monkeypatch.setattr(push.httpx, "post", lambda url, json=None, **k: (sent.extend(m["to"] for m in json), R())[1])
    with SessionLocal() as db: db.get(M.AuthSession, sid(three[0])).revoked_at = 1; db.commit()
    push._send(UID, "test", "x", "y", {}, force=True)
    assert sorted(x for x in sent if "[ses" in x) == [T % "2", T % "old"]

def test_dead_phones_dont_use_up_the_ten_places(client, three):
    a, b = three
    for i in range(7): reg(client, a, f"p{i}")                                   # 1, 2, old + 7 = 10
    assert client.post("/push/token", headers=b, json={"token": T % "more", "platform": "ios"}).status_code == 409
    with SessionLocal() as db: db.get(M.AuthSession, sid(a)).revoked_at = 1; db.commit()
    reg(client, b, "more"); assert tokens() == ["2", "more", "old"]

def test_old_rows_go_at_any_ending(client, three):
    assert "old" in tokens(); done(client.delete(f"/me/sessions/{sid(three[0])}", headers=three[1])); assert "old" not in tokens()


# ---- each phone for itself ----
@pytest.mark.parametrize("bad", [{"exp": None, "rotAt": None}, {"exp": "x", "rotAt": "y"}, {"tv": None}, {"tv": "0"}, {"exp": [], "rotAt": {}}, {"exp": True, "rotAt": True}])
def test_one_unreadable_family_silences_nobody_else(client, three, bad):
    _fam(three[0], **bad); assert {"2", "old"} <= set(live())

@pytest.mark.parametrize("value", [[], "x", 5, True, {}])
def test_a_family_that_is_no_dict(client, three, value):
    with SessionLocal() as db: db.get(M.KV, ("refresh", sid(three[0]))).value = value; db.commit()
    assert live() == ["1", "2", "old"]                                            # can't be renewed: as long as its access token
    with SessionLocal() as db: db.get(M.AuthSession, sid(three[0])).created_at = 1; db.commit()
    assert live() == ["2", "old"]

def test_tokens_of_a_session_that_older_code_ended_are_hidden(client, three):
    with SessionLocal() as db: db.get(M.AuthSession, sid(three[0])).revoked_at = 1; db.commit(); assert session_end.end(db, UID, [sid(three[0])]) == []; db.commit()
    assert "1" in tokens() and "1" not in live()

def test_two_people_on_one_phone_owner_and_session_move_together(client, three):
    o = login(client, "u1@demo.vibeloop.app"); w = []
    f = lambda c, cur, st, *a: w.append(st) if st.lower().startswith("update push_tokens") else None
    event.listen(engine, "before_cursor_execute", f)
    try: reg(client, o, "1")
    finally: event.remove(engine, "before_cursor_execute", f)
    assert len(w) == 1 and "user_id" in w[0] and "session_id" in w[0]
    with SessionLocal() as db: t = db.get(M.PushToken, T % "1"); assert (t.user_id, t.session_id) == ("u1", sid(o)); db.delete(t); db.commit()


# ---- the last line ----
@pytest.fixture()
def bye(monkeypatch):
    sent = []
    class R: status_code = 200
    R.json = lambda self: {"data": []}
    monkeypatch.setattr(push, "SYNC", True); monkeypatch.setattr(push.httpx, "post", lambda url, json=None, **k: (sent.extend(m for m in json if (m["title"], m["body"]) in push.BYES.values()), R())[1])
    sent_to = lambda: sorted(re.search(r"ses(\w+)", m["to"]).group(1) for m in sent if "[ses" in m["to"])
    return sent, sent_to

def test_bye_words_are_fixed_and_carry_nothing(client, three, bye):
    done(client.delete(f"/me/sessions/{sid(three[0])}", headers=three[1]))
    assert bye[1]() == ["1", "old"] and all((m["title"], m["body"], m["data"]) == (*push.BYE, {}) for m in bye[0])

def test_bye_sign_out_everywhere_tells_the_asking_phone_too(client, three, bye):
    done(client.post("/auth/logout-all", headers=three[0])); assert bye[1]() == ["1", "2", "old"]

def test_bye_revoke_others(client, three, bye): done(client.post("/me/sessions/revoke-others", headers=three[1])); assert bye[1]() == ["1", "old"]
def test_bye_staff(client, three, bye, admin): done(client.post(f"/admin/users/{UID}/sessions/revoke", headers=admin)); assert bye[1]() == ["1", "2", "old"]
def test_bye_2fa_reset(client, three, bye, admin):
    """Its line goes out in the event's own words (counted in test_dropped_phones_hear_the_event_in_its_own_words), so none in the general ones."""
    done(client.post(f"/admin/users/{UID}/2fa-reset", headers=admin)); assert tokens() == [] and bye[1]() == []
def test_no_bye_for_an_own_sign_out(client, three, bye): done(client.post("/auth/logout", headers=three[0])); assert bye[1]() == []
def test_bye_also_when_the_own_session_is_revoked_from_the_list(client, three, bye): done(client.delete(f"/me/sessions/{sid(three[0])}", headers=three[0])); assert bye[1]() == ["1", "old"]
@pytest.mark.parametrize("grace", [7, 0])
def test_bye_when_an_erasure_is_asked_for(client, three, bye, monkeypatch, grace):
    from app import routes_trust as RT
    real = RT.ua; monkeypatch.setattr(RT, "ua", lambda db, k: grace if k == "privacy.deletionGraceDays" else real(db, k))
    r = client.post("/me/delete", headers=three[0], json={"confirm": client.get("/me", headers=three[0]).json()["handle"]}); assert r.status_code == 200, r.text
    assert bye[1]() == ["1", "2", "old"] and {(m["title"], m["body"]) for m in bye[0]} == {push.BYES["deleting" if grace else "deleted"]}   # a copied sign-in shares phone 1's session
    if not grace:
        with SessionLocal() as db: assert not db.scalars(select(M.PushSend).where(M.PushSend.user_id == UID)).all() and not db.scalars(select(M.KV).where(M.KV.ns == "sec_push")).all()

def test_the_hourly_purge_tells_nobody(client, three, bye):
    from app.routes_trust import purge_user
    with SessionLocal() as db: purge_user(db, db.get(M.User, UID), "system"); db.commit()
    assert bye[1]() == [] and tokens() == []

def _race(client, h, first):
    """A registration with the old sign-in against an ending that has locked or changed the session."""
    import threading
    out = {}
    with SessionLocal() as db:
        first(db); t = threading.Thread(target=lambda: out.update(r=client.post("/push/token", headers=h, json={"token": T % "race", "platform": "ios"}).status_code)); t.start()
        waiting = blocked(t); yield db; db.commit()
    t.join(10); out["waited"] = waiting; yield out

def test_a_registration_during_the_ending_waits_and_is_refused(client, three):
    g = _race(client, three[0], lambda db: session_end.phones_of(db, UID, sid(three[0]))); db = next(g); session_end.end(db, UID); out = next(g)
    assert out == {"r": 401, "waited": True} and tokens() == []

def test_a_registration_that_landed_before_moves_along(client, three):
    reg(client, three[0], "race")
    with SessionLocal() as db:
        mine = session_end.phones_of(db, UID, sid(three[0])); session_end.end(db, UID); s = M.AuthSession(user_id=UID, device_id="d", device_name="d", ip=""); db.add(s); db.flush(); session_end.move_phones(db, mine, s.id); db.commit(); new = s.id
    assert tokens() == ["1", "race"]
    with SessionLocal() as db: assert db.get(M.PushToken, T % "race").session_id == new

def test_bye_only_after_the_outermost_commit(client, three, bye):
    with SessionLocal() as db: session_end.end(db, UID); db.rollback(); db.commit()
    with SessionLocal() as db:
        with db.begin_nested(): session_end.end(db, UID)
        db.rollback()
    with SessionLocal() as db: session_end.end(db, UID); db.flush(); db.close(); db.commit()
    assert bye[1]() == [] and len(tokens()) == 3
    with SessionLocal() as db:
        try:
            with db.begin_nested(): session_end.drop_tokens(db, UID, [], tell=True); raise ValueError
        except ValueError: pass
        db.commit()
    assert bye[1]() == [] and len(tokens()) == 3                                 # rolled back inside: nothing was dropped, nobody is told
    with SessionLocal() as db:
        session_end.end(db, UID)
        try:
            with db.begin_nested(): raise ValueError
        except ValueError: pass
        db.commit()
    assert bye[1]() == ["1", "2", "old"]                                         # an inner rollback of something else loses nothing

def test_bye_is_limited_per_phone(client, three, bye):
    for i in range(30): push.farewell(UID, [T % f"made{i}"])                      # made-up tokens don't use up a real phone's limit
    n = len(bye[0])
    for _ in range(push.SECURITY_PER_HOUR + 3): push.farewell(UID, [T % "x"])
    assert len(bye[0]) - n == push.SECURITY_PER_HOUR

def test_bye_is_recorded_as_the_push_service_answered(client, three, monkeypatch):
    class R: status_code = 200
    R.json = lambda self: {"data": [{"status": "ok"}, {"status": "error", "message": "bad"}]}
    monkeypatch.setattr(push, "SYNC", True); monkeypatch.setattr(push.httpx, "post", lambda *a, **k: R()); push.farewell(UID, [T % "q1", T % "q2", T % "q3"])
    with SessionLocal() as db: assert [(x.status, x.error) for x in db.scalars(select(M.PushSend).order_by(M.PushSend.id.desc()).limit(3))][::-1] == [("sent", ""), ("failed", "bad"), ("failed", "no ticket")]

def test_bye_also_with_push_switched_off(client, three, bye):
    _direct(lambda db, u: setattr(u, "settings", {"push": {"account": False}, "quietHours": {"on": True, "from": 0, "to": 23}})); push.farewell(UID, [T % "x"]); assert len(bye[0]) == 1

def test_a_failing_push_service_never_fails_the_sign_out(client, three, monkeypatch):
    monkeypatch.setattr(push, "SYNC", True)
    def boom(*a, **k): raise RuntimeError("x")
    monkeypatch.setattr(push.httpx, "post", boom)
    assert client.post("/auth/logout-all", headers=three[0]).status_code == 200 and tokens() == []

def test_email_change_keeps_this_phone_under_its_new_sign_in(client, three):
    a, _ = three
    with SessionLocal() as db:
        u = db.get(M.User, UID); mine = session_end.phones_of(db, UID, sid(a)); session_end.end(db, UID, by=sid(a))
        s = M.AuthSession(user_id=UID, device_id="d", device_name="d", ip=""); db.add(s); db.flush(); session_end.move_phones(db, mine, s.id); db.commit(); new = s.id
    assert tokens() == ["1"]
    with SessionLocal() as db: assert db.get(M.PushToken, T % "1").session_id == new
    src = (APP / "routes_recovery.py").read_text(); i = src.index("def change_confirm"); assert src.index("phones_of(db", i) < src.index("_signout_others(db", i) < src.index("start_session(db", i) < src.index("move_phones(db", i)

def _texts(monkeypatch):
    """Every push that goes out, also the ordinary security ones: (phone, title)."""
    got = []
    class R: status_code = 200
    R.json = lambda self: {"data": [{"status": "ok"}] * 20}
    monkeypatch.setattr(push, "SYNC", True); monkeypatch.setattr(push.httpx, "post", lambda url, json=None, **k: (got.extend((m["to"].split("ses")[-1].rstrip("]"), m["title"]) for m in json if "[ses" in m["to"]), R())[1])
    return got

def _change_email(client, h):
    from app import routes_recovery as RR
    with SessionLocal() as db: db.add(M.KV(ns="email_change", key=UID, value={"newEmail": "new@vibeloop.app", "exp": M.now_ms() + 60_000, "tries": 0, "starts": [], "cur": RR._h(UID, "cur", "123456"), "new": RR._h(UID, "new", "654321")})); db.commit()
    r = client.post("/me/email/change/confirm", headers=h, json={"currentCode": "123456", "newCode": "654321"}); assert r.status_code == 200, r.text

def test_email_change_one_line_for_every_phone(client, three, monkeypatch):
    got = _texts(monkeypatch); _change_email(client, three[0])
    assert sorted(got) == [("1", "Your sign-in email was changed"), ("2", push.BYE[0]), ("old", push.BYE[0])]

def test_dropped_phones_hear_the_event_in_its_own_words(client, three, admin, monkeypatch):
    from app.security_push import EVENTS
    got = _texts(monkeypatch); done(client.post(f"/admin/users/{UID}/2fa-reset", headers=admin))
    assert sorted(got) == [(x, EVENTS["2fa_reset_by_staff"][0]) for x in ("1", "2", "old")]

def test_theft_in_its_own_words_dropped_and_staying_phones(client, three, monkeypatch):
    from app import refresh_tokens as RT
    from app.security_push import EVENTS
    with SessionLocal() as db: u = db.get(M.User, UID); rt = RT.issue(db, u, sid(three[0])); db.commit()
    with SessionLocal() as db: u = db.get(M.User, UID); RT.issue(db, u, sid(three[0])); k = db.get(M.KV, ("refresh", sid(three[0]))); k.value = {**k.value, "rotAt": 1}; db.commit()
    got = _texts(monkeypatch); assert client.post("/auth/refresh", json={"refreshToken": rt}).status_code == 401
    assert sorted(got) == [(x, EVENTS["refresh_token_reuse"][0]) for x in ("1", "2", "old")]

def test_recovery_in_its_own_words(client, three, monkeypatch):
    from app.routes_recovery import _signout_others
    from app.security_push import EVENTS
    got = _texts(monkeypatch); _direct(lambda db, u: _signout_others(db, u, words="account_recovered"))
    assert sorted(got) == [(x, EVENTS["account_recovered"][0]) for x in ("1", "2", "old")] and 'words="account_recovered"' in (APP / "routes_recovery.py").read_text()

def _ev(db): db.add(M.SecurityEvent(user_id=UID, kind="password_changed", detail="", ip="")); db.flush()

def test_security_push_follows_the_outermost_commit(client, three, monkeypatch):
    monkeypatch.setattr(push, "SYNC", True); q = []; monkeypatch.setattr(push, "queue", lambda *a, **k: q.append(a[2])); W = "Your password was changed"
    with SessionLocal() as db: _ev(db); db.rollback(); db.commit()
    with SessionLocal() as db:
        with db.begin_nested(): _ev(db)
        assert q == []; db.rollback()
    with SessionLocal() as db: _ev(db); db.close(); db.commit()
    with SessionLocal() as db:
        try:
            with db.begin_nested(): _ev(db); raise ValueError
        except ValueError: pass
        db.commit()
    assert q == []
    with SessionLocal() as db: _ev(db); db.commit()
    assert q == [W]
    with SessionLocal() as db:
        with db.begin_nested(): _ev(db)
        db.commit()
    assert q == [W] * 2
    with SessionLocal() as db:
        _ev(db)
        try:
            with db.begin_nested(): raise ValueError
        except ValueError: pass
        db.commit()
    assert q == [W] * 3

@pytest.mark.parametrize("grace", [7, 0])
def test_deletion_event_only_where_it_can_still_be_stopped(client, three, monkeypatch, grace):
    from app import routes_trust as RT
    real = RT.ua; monkeypatch.setattr(RT, "ua", lambda db, k: grace if k == "privacy.deletionGraceDays" else real(db, k))
    got = _texts(monkeypatch); done(client.post("/me/delete", headers=three[0], json={"confirm": client.get("/me", headers=three[0]).json()["handle"]}))
    assert sorted(got) == [(x, push.BYES["deleting" if grace else "deleted"][0]) for x in ("1", "2", "old")]
    with SessionLocal() as db: assert len(db.scalars(select(M.SecurityEvent).where(M.SecurityEvent.user_id == UID, M.SecurityEvent.kind == "deletion_scheduled")).all()) == (1 if grace else 0)
    with SessionLocal() as db: assert db.scalar(select(M.Audit).where(M.Audit.action == "privacy.self_delete", M.Audit.detail == f"grace={grace}d")), "the audit entry is written either way"

def test_email_change_is_one_commit():
    src = (APP / "routes_recovery.py").read_text(); i = src.index("_signout_others(db, u, sid)"); assert src[i:src.index("out = {\"email\"", i)].count("db.commit()") == 1

@pytest.mark.parametrize("where", ["start_session", "issue", "move_phones", None])
def test_email_change_happens_whole_or_not_at_all(client, three, bye, monkeypatch, where):
    from app import refresh_tokens, routes_recovery as RR, routes_security
    h = three[0]
    def state():
        with SessionLocal() as db:
            u = db.get(M.User, UID)
            return (u.email, u.token_version, sorted((s.id, bool(s.revoked_at)) for s in db.scalars(select(M.AuthSession).where(M.AuthSession.user_id == UID))), tokens(),
                    bool(db.get(M.KV, ("recovery_cooldown", UID))), db.get(M.KV, ("email_change", UID)).value.get("newEmail"))
    with SessionLocal() as db: db.add(M.KV(ns="email_change", key=UID, value={"newEmail": "new@vibeloop.app", "exp": M.now_ms() + 60_000, "tries": 0, "starts": [], "cur": RR._h(UID, "cur", "123456"), "new": RR._h(UID, "new", "654321")})); db.commit()
    before = state(); body = {"currentCode": "123456", "newCode": "654321"}
    if where:
        def boom(*a, **k): raise RuntimeError("broken off")
        monkeypatch.setattr({"start_session": routes_security, "issue": refresh_tokens, "move_phones": session_end}[where], where, boom)
        with pytest.raises(RuntimeError): client.post("/me/email/change/confirm", headers=h, json=body)
        assert state() == before and bye[1]() == [] and client.get("/me", headers=h).status_code == 200
    else:
        r = client.post("/me/email/change/confirm", headers=h, json=body); assert r.status_code == 200, r.text
        new = {"Authorization": f"Bearer {r.json()['token']}"}
        assert state()[0] == "new@vibeloop.app" and tokens() == ["1"] and live() == ["1"] and client.get("/me", headers=new).status_code == 200 and client.get("/me", headers=h).status_code == 401

def test_two_confirms_at_once_give_one_new_sign_in(client, three, bye):
    from concurrent.futures import ThreadPoolExecutor
    from app import routes_recovery as RR
    for _ in range(5):
        h = login(client, EMAIL)
        with SessionLocal() as db:
            if k := db.get(M.KV, ("email_change", UID)): db.delete(k); db.flush()
            db.add(M.KV(ns="email_change", key=UID, value={"newEmail": EMAIL, "exp": M.now_ms() + 60_000, "tries": 0, "starts": [], "cur": RR._h(UID, "cur", "123456"), "new": RR._h(UID, "new", "654321")})); db.commit()
        go = lambda _: client.post("/me/email/change/confirm", headers=h, json={"currentCode": "123456", "newCode": "654321"})
        with ThreadPoolExecutor(2) as ex: rs = list(ex.map(go, range(2)))
        won = [r for r in rs if r.status_code == 200]; assert len(won) == 1 and {r.status_code for r in rs} - {200} <= {400, 401}, [r.text for r in rs]
        assert client.get("/me", headers={"Authorization": f"Bearer {won[0].json()['token']}"}).status_code == 200

def test_the_new_sign_in_push_only_after_the_commit(client, three, monkeypatch):
    from types import SimpleNamespace
    from app import routes_security as RS
    q = []; monkeypatch.setattr(push, "queue", lambda *a, **k: q.append(a[2])); req = SimpleNamespace(headers={"x-device-id": "never-seen", "x-device-name": "n"}, client=SimpleNamespace(host="1.2.3.4"))
    with SessionLocal() as db: RS.start_session(db, db.get(M.User, UID), req, "test"); assert q == []; db.rollback()
    with SessionLocal() as db: db.commit()
    assert q == []
    with SessionLocal() as db: RS.start_session(db, db.get(M.User, UID), req, "test"); db.commit()
    assert q == ["New sign-in to your account"]

def test_a_session_made_before_end_ends_too(client, three):
    with SessionLocal() as db:
        s = M.AuthSession(user_id=UID, device_id="d", device_name="d", ip=""); db.add(s); db.flush(); assert s.id in session_end.end(db, UID); db.rollback()


# ---- nobody goes around session_end ----
def _functions():
    for p in sorted(APP.glob("**/*.py")):
        for n in ast.walk(ast.parse(p.read_text())):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)): yield p.name, n

def test_only_session_end_ends_sessions():
    """Everything that looks like setting revoked_at, outside session_end; QR codes have a column of the same name."""
    ok = {"routes_qr.py", "routes_groups.py", "session_end.py", "models.py", "access.py"}   # access.py: AccessGrant.revoked_at, no session
    for p in APP.glob("**/*.py"):
        if p.name in ok: continue
        for i, l in enumerate(p.read_text().splitlines(), 1):
            assert not re.search(r"\.revoked_at\s*=[^=]|revoked_at['\"]\s*:(?!.*\brevokedAt)|\brevoked_at\s*=[^=]|setattr\([^)]*revoked_at", l) or "revokedAt" in l, f"{p.name}:{i} ends a session without session_end.end()"

def test_every_token_version_bump_drops_push_tokens():
    for f, n in _functions():
        bumps = [x for x in ast.walk(n) if isinstance(x, (ast.Assign, ast.AugAssign)) and any(isinstance(t, ast.Attribute) and t.attr == "token_version" for t in (x.targets if isinstance(x, ast.Assign) else [x.target]))]
        if not bumps or n.name == "purge_user": continue                         # purge deletes every row of push_tokens
        called = {c.func.id for c in ast.walk(n) if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)}
        assert called & {"end", "drop_tokens"}, f"{f}:{n.name} signs everyone out without dropping their push tokens"

def test_purge_still_deletes_push_tokens():
    from app.routes_trust import PURGE_DELETE
    assert ("push_tokens", "user_id") in PURGE_DELETE


@pytest.mark.parametrize("first", ["app.main", "app.push", "app.security_push"])
def test_the_commit_listeners_are_there_from_the_start(first):
    """Registered late, inside a commit or a push worker, they break whichever commit is running: its request answers 500 after it was saved."""
    code = f"import {first}, sys; from sqlalchemy.orm import Session; m = sys.modules.get('app.session_end'); assert m; from sqlalchemy import event; assert event.contains(Session, 'after_commit', m._bye) and event.contains(Session, 'after_transaction_end', m._no_bye)"
    r = subprocess.run([sys.executable, "-c", code], cwd=APP.parent, env=os.environ.copy(), capture_output=True, text=True, timeout=120); assert r.returncode == 0, r.stderr[-800:]

# ---- migration on a filled database ----
def test_migration_up_and_down_with_rows():
    import psycopg
    from sqlalchemy import create_engine
    from sqlalchemy.engine import make_url
    base = make_url(os.environ["DATABASE_URL"]); name = f"{base.database}_psm"; url = base.set(database=name).render_as_string(hide_password=False)
    def al(*a): r = subprocess.run([sys.executable, "-m", "alembic", *a], cwd=APP.parent, env={**os.environ, "DATABASE_URL": url}, capture_output=True, text=True, timeout=600); assert r.returncode == 0, r.stderr[-2000:]
    admin = base.set(drivername="postgresql", database="postgres").render_as_string(hide_password=False)
    with psycopg.connect(admin, autocommit=True) as c: c.execute(f'drop database if exists "{name}" with (force)'); c.execute(f'create database "{name}"')
    eng = create_engine(url)
    try:
        al("upgrade", "c8e0a2b4d6f9")
        with eng.begin() as c:
            c.exec_driver_sql("set session_replication_role = replica")          # the row alone, without a whole person
            c.exec_driver_sql("insert into push_tokens (token, user_id, platform, provider, at) values ('t', 'u', 'ios', 'expo', 1)")
        al("upgrade", "d4f6a8c0e2b5")
        with eng.connect() as c: assert c.exec_driver_sql("select token, session_id from push_tokens").all() == [("t", None)]
        al("downgrade", "c8e0a2b4d6f9")
        with eng.connect() as c: assert c.exec_driver_sql("select * from push_tokens").keys() == c.exec_driver_sql("select token, user_id, platform, provider, at from push_tokens").keys()
        al("upgrade", "d4f6a8c0e2b5")
    finally:
        eng.dispose()
        with psycopg.connect(admin, autocommit=True) as c: c.execute(f'drop database if exists "{name}" with (force)')

# ---- today's app and the server before this one: they run side by side during a deploy, and after a rollback ----
def test_todays_app_works_unchanged(client):
    """Its calls exactly: token, platform and provider at a start; a sign-out that sends nothing."""
    h = login(client, EMAIL); done(client.post("/push/token", headers=h, json={"token": T % "app", "platform": "android", "provider": "expo"}))
    assert tokens() == live() == ["app"]
    done(client.post("/auth/logout", headers=h)); assert tokens() == []

def test_a_row_of_the_server_before_is_sent_to_and_its_statements_still_work(client):
    from sqlalchemy import inspect, text
    col = next(c for c in inspect(engine).get_columns("push_tokens") if c["name"] == "session_id"); assert col["nullable"] and col["default"] is None
    before = [c["name"] for c in inspect(engine).get_columns("push_tokens") if c["name"] != "session_id"]
    old("before")                                                                # what the server before writes: no session
    with engine.begin() as c:
        assert [r._mapping["token"] for r in c.execute(text(f"select {', '.join(before)} from push_tokens where token = :t"), {"t": T % "before"})] == [T % "before"]
        assert c.execute(text("select session_id from push_tokens where token = :t"), {"t": T % "before"}).scalar() is None
    assert live() == ["before"]
    h = login(client, EMAIL); reg(client, h, "before"); assert live() == ["before"]   # the same phone, the new server: now it belongs to a sign-in
    with engine.begin() as c: assert c.execute(text("delete from push_tokens where token = :t and user_id = :u"), {"t": T % "before", "u": UID}).rowcount == 1
