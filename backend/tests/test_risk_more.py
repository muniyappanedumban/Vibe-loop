"""More fraud warnings (27 Dec, section 50): each check is OFF; ON finds its sign once; nothing is ever held or stopped by one."""
from sqlalchemy import select
from app import models as M, models_shop as S, risk_more as X, routes_risk as R
from app.db import SessionLocal
from app.invite_links import BY
from app.models_shop_drivers import ShopJob
from tests.conftest import login
from tests.test_shop_orders import shop, ok, put, buy, k  # noqa: F401
from tests.test_v6 import u

OFF = {n: False for n in ("bookingCheck", "driverCheck", "inviteCheck", "signupCheck", "staffCheck")}
def on(**k): return {**R.DEFAULTS, **OFF, **k}
def made(rows): return [f for f in rows if f]


def test_all_off_by_default(client):
    with SessionLocal() as db:
        for name in OFF: assert R.settings(db)[name] is False
        for d in (X.d_bookings, X.d_drivers, X.d_invites, X.d_signups, X.d_staff): assert d in R.DETECTORS and d(db, on(), M.now_ms()) == []


def test_bookings(shop):
    x = shop; now = M.now_ms(); who = x.c.get("/me", headers=x.buyer).json()["id"]; other = x.c.get("/me", headers=x.other).json()["id"]
    with SessionLocal() as db:
        for i in range(3): db.add(S.ShopBooking(store_id=x.sid, user_id=who, what="Haircut", from_at=now - (i + 1) * R.DAY, state="missed", key=f"riskm-{i}"))
        db.add(S.ShopBooking(store_id=x.sid, user_id=other, what="Haircut", from_at=now - R.DAY, state="missed", key="riskm-9")); db.flush()
        got = made(X.d_bookings(db, on(bookingCheck=True), now)); assert [(f.subject_id, f.severity, f.evidence) for f in got] == [(who, "medium", {"missed30d": 3})]
        assert not made(X.d_bookings(db, on(bookingCheck=True), now)); assert all(f.action == "" for f in got); db.rollback()      # once; nothing is held


def test_order_called_off_by_the_buyer_only(shop):
    x = shop
    for _ in range(2):
        ok(put(x, x.rice, 1)); o = buy(x); ok(x.c.post(f"/shop/orders/{o['id']}/parts/{o['parts'][0]['id']}/cancel", headers=x.buyer, json={"reason": "changed my mind"}))
    with SessionLocal() as db:
        got = made(X.d_bookings(db, on(bookingCheck=True, bookingOff30d=2), M.now_ms())); assert [(f.severity, f.evidence) for f in got] == [("low", {"calledOff30d": 2})]
        for p in db.scalars(select(S.ShopOrderPart).where(S.ShopOrderPart.state == "cancelled")): p.steps = [*p.steps[:-1], {**p.steps[-1], "who": "S"}]
        db.flush(); [db.delete(f) for f in got]; db.flush(); assert not made(X.d_bookings(db, on(bookingCheck=True, bookingOff30d=2), M.now_ms())); db.rollback()


def test_far_deliveries(client):
    now = M.now_ms()
    with SessionLocal() as db:
        j = ShopJob(order_ref="riskfar", work="stores", to_lat=12.0, to_lng=78.0, live={"lat": 12.02, "lng": 78.0, "at": now})
        assert X.far(db, j, now) is None      # the check is off: nothing is measured
        db.merge(M.KV(ns="risk", key="settings", value={"driverCheck": True})); db.flush(); assert 2100 <= X.far(db, j, now) <= 2300
        assert X.far(db, j, now + 400_000) is None      # the place is old
        for i in range(3): db.add(ShopJob(order_ref=f"riskfar{i}", work="stores", driver_id="u2", state="delivered", over_at=now, steps=[{"to": "delivered", "at": now, "by": "driver", "farM": 2200}]))
        db.add(ShopJob(order_ref="risknear", work="stores", driver_id="u4", state="delivered", over_at=now, steps=[{"to": "delivered", "at": now, "by": "driver", "farM": 100}])); db.flush()
        got = made(X.d_drivers(db, on(driverCheck=True), now)); assert [(f.subject_id, f.evidence) for f in got] == [("u2", {"farDrops30d": 3, "farthestM": 2200})]; db.rollback()


def test_invites_and_new_accounts_on_one_phone(client):
    now = M.now_ms()
    with SessionLocal() as db:
        for i in range(4):
            db.add(M.User(id=f"rk{i}", handle=f"@rk{i}", name="x", email=f"rk{i}@x.in", role="creator", hue=1, password_hash="x", created_at=now)); db.flush()
            db.add(M.AuthSession(user_id=f"rk{i}", device_id="riskphone", created_at=now)); db.add(M.KV(ns=BY, key=f"rk{i}", value={"by": "u2", "at": now}))
        db.flush()
        got = made(X.d_invites(db, on(inviteCheck=True), now)); assert [(f.subject_id, f.evidence["invited"], f.evidence["invitedOnePhone"]) for f in got] == [("u2", 4, 4)]
        got = made(X.d_signups(db, on(signupCheck=True), now)); assert [(f.subject_id, f.evidence) for f in got] == [("rk3", {"madeOnePhone24h": 4})]
        assert not made(X.d_signups(db, on(signupCheck=True, signupOnePhone24h=5), now)); db.rollback()


def test_refused_changes_of_staff(client, admin):
    client.put("/admin/roles", json={"mode": "roles"}, headers=admin)
    with SessionLocal() as db: me = db.get(M.User, "u2"); was = me.role; me.role = "support"; db.commit(); handle = me.handle
    try:
        h = u(client, "u2"); no = lambda: client.put("/admin/risk/settings", headers=h, json={"enabled": False}).status_code
        count = lambda: len(SessionLocal().scalars(select(M.Audit).where(M.Audit.actor == handle, M.Audit.action == X.REFUSED)).all())
        assert no() == 403; assert count() == 0      # OFF: not written
        assert client.put("/admin/risk/settings", headers=admin, json={"staffCheck": True, "staffRefused24h": 2}).status_code == 200
        a = no(), no(); n = count(); client.get("/admin/risk/settings", headers=h); assert a == (403, 403) and count() == n      # a look is not counted
        with SessionLocal() as db:
            got = made(X.d_staff(db, R.settings(db), M.now_ms())); assert (n >= 2) == bool(got) and all(f.subject_id == "u2" and f.action == "" for f in got); db.rollback()
        assert n == 2
    finally:
        with SessionLocal() as db: db.get(M.User, "u2").role = was; db.commit()
