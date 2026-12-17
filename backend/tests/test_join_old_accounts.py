"""The joining fee (REST_23 section Z, JOIN_API.md): whoever had an account before the switch went on keeps it open and pays nothing, whatever state the account was in;
turning the switch off again locks nobody out, and nobody who was let in is closed later."""
import secrets
import pytest
from sqlalchemy import event, func, select
from app import models as M
from app.db import SessionLocal, engine
from tests.conftest import login

JF = pytest.importorskip("app.join_fee")
DOORS = ("/feed", "/bootstrap", "/me/trust/docs", "/notifications")      # signed-in pages outside the free list


def put(client, admin, key, on):
    r = client.put(f"/admin/features/center/{key}/switch", headers=admin, json={"on": on, "reason": "old accounts stay open"}); assert r.status_code == 200, r.text; fresh()


@pytest.fixture()
def ready(client, admin, monkeypatch):
    """Payments work, the amounts and words are there, every place counts, so that the fee is really asked: else every test below would pass for the wrong reason (no amount = free)."""
    from app import price_book as PB, sandbox
    F = JF.BASE["features"]
    from tests.test_ledger import money_on
    money_on(client, admin); monkeypatch.setattr(sandbox, "SANDBOX_MONEY", True); monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(F, "payments", True)
    monkeypatch.setattr(JF, "missing", lambda db: []); monkeypatch.setattr("app.legal_versions.published_version", lambda db, s: 1); fresh()
    with SessionLocal() as db:
        PB.ensure(db)
        for code in ("join.joining_fee", "join.another_account"): i = db.get(PB.PriceItem, code); i.price, i.active = 9900, True
        for slug in JF.TEXTS:
            if not db.get(M.Page, slug): db.add(M.Page(slug=slug, title=slug, body="words"))
        db.merge(M.KV(ns="join", key="settings", value={"places": {"all": True}})); db.commit()
    yield
    for k in ("joinFee", "joinSecond"): put(client, admin, k, False)


def fresh(): JF._first.update(at=0.0, ms=None); JF._open.clear()      # what the server remembers for a few seconds


def begin(client, born="1995-04-12"):
    t = secrets.token_hex(5); mail = f"{t}@example.com"; dev = {"X-Device-Id": f"dev-{t}", "X-Forwarded-For": f"10.9.{secrets.randbelow(250)}.{secrets.randbelow(250)}"}
    r = client.post("/auth/register", json={"handle": f"jo{t}", "name": "Jo", "email": mail, "birthDate": born}, headers=dev); assert r.status_code == 200, r.text
    return mail, r.json(), dev

def finish(client, begun):
    mail, r, dev = begun
    d = client.post("/auth/otp/verify", json={"identifier": mail, "code": r["demoCode"], "ticket": r["signupTicket"]}, headers=dev); assert d.status_code == 200 and d.json().get("token"), d.text
    return d.json()["user"]["id"], {"Authorization": f"Bearer {d.json()['token']}"}

def rows():
    with SessionLocal() as db: return db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == "join"))

def orders(uid):
    with SessionLocal() as db: return db.scalar(select(func.count()).select_from(M.Order).where(M.Order.user_id == uid, M.Order.kind.in_(("join_fee", "join_second"))))

def is_open(client, h, uid, why=("old",)):
    d = client.get("/me/join", headers=h).json(); assert d["state"] == "open" and d["why"] in why and not d["fee"] and not d["pay"], d
    for path in DOORS: r = client.get(path, headers=h); assert r.headers.get("X-Error-Code") != "join_fee" and "join_fee" not in r.text[:300], path
    assert client.post("/posts", headers=h, json={"kind": "thought", "text": f"still here {secrets.token_hex(3)}"}).status_code in (200, 201)
    assert client.post("/me/join/pay", headers=h, json={"amount": 9900}).status_code == 409 and orders(uid) == 0      # can't even pay by mistake

def waits(client, h):
    assert client.get("/me/join", headers=h).json()["state"] == "wait"; r = client.get("/feed", headers=h); assert r.status_code == 403 and r.json()["code"] == "join_fee"


def test_a_new_account_would_wait(client, admin, ready):
    """The other tests prove something only if this one holds."""
    put(client, admin, "joinFee", True); uid, h = finish(client, begin(client)); waits(client, h); assert rows() >= 1


def test_every_kind_of_old_account_stays_open(client, admin, riya, ready):
    plain, h1 = finish(client, begin(client)); half = begin(client); kept = finish(client, begin(client)); gone = finish(client, begin(client)); away = finish(client, begin(client)); before = rows()
    with SessionLocal() as db: db.get(M.User, kept[0]).suspended = True; db.commit()
    assert client.post("/me/delete", headers=gone[1], json={"confirm": True}).status_code in (200, 202, 400, 401, 422)      # its own door; what counts is that the account is still there
    for k in ("joinFee", "joinSecond"): put(client, admin, k, True)
    assert rows() == before      # turning it on writes nothing for anybody
    is_open(client, h1, plain); is_open(client, away[1], away[0])
    me = client.get("/me", headers=riya).json()["id"]; assert client.get("/me/join", headers=riya).json()["why"] == "old"; assert client.get("/feed", headers=riya).status_code == 200 and orders(me) == 0
    assert client.get("/admin/features/center", headers=admin).status_code == 200      # staff
    uid, h = finish(client, half); is_open(client, h, uid)      # begun before, finished after
    with SessionLocal() as db: assert not db.get(M.KV, ("join", kept[0])); db.get(M.User, kept[0]).suspended = False; db.commit()
    client.cookies.clear(); is_open(client, kept[1], kept[0])
    assert rows() == before


def test_old_accounts_in_a_large_number(client, admin, ready):
    """2,000 accounts of every age: turning on writes nothing, and the question asked at every request (closed) costs an old account no read at all once the time is known."""
    with SessionLocal() as db:
        n0 = db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == "join")); t = secrets.token_hex(3)
        db.add_all([M.User(id=f"old{t}{i}", email=f"old{t}{i}@example.com", handle=f"@old{t}{i}", name="Old", password_hash="!otp-only", role="creator", hue=1, created_at=1_600_000_000_000 + i, profile={}, settings={}) for i in range(2000)]); db.commit()
    put(client, admin, "joinFee", True); assert rows() == n0
    _, h = finish(client, begin(client)); waits(client, h); fresh()      # from here on the server really asks
    with SessionLocal() as db:
        us = list(db.scalars(select(M.User).where(M.User.id.startswith(f"old{t}")))); assert len(us) == 2000; assert {JF.view(db, u)["state"] for u in us[:200]} == {"open"}
        JF.closed(db, us[0], "/feed")      # reads once when the switch went on; kept for 5 seconds
        seen = []; spy = lambda *a: seen.append(a[2]); event.listen(engine, "before_cursor_execute", spy)      # noqa: E731
        try: assert not any(JF.closed(db, u, "/feed") for u in us)
        finally: event.remove(engine, "before_cursor_execute", spy)
        assert len(seen) <= 2, f"{len(seen)} reads for 2,000 old accounts"
        db.expunge_all()
        for i in range(0, 2000, 100):      # in parts: every table that names a person is looked at for each row, and one statement may take 15 seconds
            db.query(M.User).filter(M.User.id.in_([f"old{t}{j}" for j in range(i, i + 100)])).delete(synchronize_session=False); db.commit()
        assert not db.scalar(select(func.count()).select_from(M.User).where(M.User.id.startswith(f"old{t}")))


def test_off_again_locks_nobody_out_and_on_again_closes_nobody(client, admin, ready):
    put(client, admin, "joinFee", True); looked, h1 = finish(client, begin(client)); quiet, h2 = finish(client, begin(client)); waits(client, h1); waits(client, h2)
    put(client, admin, "joinFee", False); is_open(client, h1, looked, ("off",))      # this one looks in while it is off, the other doesn't
    during, h3 = finish(client, begin(client)); is_open(client, h3, during, ("old", "off"))
    put(client, admin, "joinFee", True)
    for uid, h in ((looked, h1), (quiet, h2), (during, h3)): is_open(client, h, uid, ("old", "off"))
    new, h4 = finish(client, begin(client)); waits(client, h4)


def test_a_row_that_cant_be_read_closes_nobody_old(client, admin, riya, ready, monkeypatch):
    put(client, admin, "joinFee", True); uid = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db:
        db.merge(M.KV(ns="appcfg", key="join", value="not a settings box")); db.commit()
    try: assert client.get("/me/join", headers=riya).json()["state"] == "open" and client.get("/feed", headers=riya).status_code == 200 and orders(uid) == 0
    finally:
        with SessionLocal() as db: db.query(M.KV).filter_by(ns="appcfg", key="join").delete(); db.commit()


def test_the_row_goes_with_the_account(client, admin, ready):
    from app.routes_trust import purge_user
    put(client, admin, "joinFee", True); uid, h = finish(client, begin(client)); waits(client, h)
    with SessionLocal() as db: assert db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == "join", M.KV.key.contains(uid, autoescape=True))) == 1
    assert "join" in client.get("/me/export", headers=h).text
    with SessionLocal() as db: purge_user(db, db.get(M.User, uid), "test"); db.commit()
    with SessionLocal() as db: assert not db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == "join", M.KV.key.contains(uid, autoescape=True)))
