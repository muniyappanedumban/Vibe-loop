"""A phone's push token belongs to the sign-in that registered it: when that ends, in any way, the phone gets nothing more of that account."""
import ast, os, pathlib, re, subprocess, sys
import pytest
from sqlalchemy import event, select
from app import models as M, push, session_end
from app.config import ACCESS_TTL_MIN
from app.db import SessionLocal, engine
from tests.conftest import login

APP = pathlib.Path(__file__).resolve().parent.parent / "app"
T = "ExponentPushToken[ses%s]"
EMAIL = "riya@vibeloop.app"
UID = "usr_riya"


def reg(client, h, n): r = client.post("/push/token", headers=h, json={"token": T % n, "platform": "ios"}); assert r.status_code == 200, r.text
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
    r = client.post("/auth/login", json={"email": EMAIL, "password": __import__("app.seed", fromlist=["x"]).DEMO_PASSWORD}).json()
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
    _direct(lambda db, u: (setattr(u, "role", "fan"),))
    src = (APP / "routes_speakup.py").read_text(); i = src.index("u.suspended = True; u.token_version")
    assert "drop_tokens(db, uid)" in src[i:i + 200]

def test_suspended_or_deleted_gets_nothing(client, three):
    _direct(lambda db, u: setattr(u, "suspended", True)); assert live() == []
    _direct(lambda db, u: (setattr(u, "suspended", False), setattr(u, "settings", {"deletedAt": 1}))); assert live() == []


def test_registered_after_its_session_ended_is_not_sent_to(client, three):
    a, b = three; client.post("/auth/logout", headers=a)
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
    assert "old" in tokens(); client.delete(f"/me/sessions/{sid(three[0])}", headers=three[1]); assert "old" not in tokens()


# ---- nobody goes around session_end ----
def _functions():
    for p in sorted(APP.glob("**/*.py")):
        for n in ast.walk(ast.parse(p.read_text())):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)): yield p.name, n

def test_only_session_end_ends_sessions():
    """Everything that looks like setting revoked_at, outside session_end; QR codes have a column of the same name."""
    ok = {"routes_qr.py", "routes_groups.py", "session_end.py", "models.py"}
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
