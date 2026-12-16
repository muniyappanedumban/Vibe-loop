"""Lift with very many people at once: the first rows of a list must not hide the one that matters."""
from sqlalchemy import delete, inspect, select, text
from app import lift as F, lift_chat as X, models as M, models_lift as L
from app.db import SessionLocal
from app.models_shop_drivers import ShopDriver
from tests.test_lift import A, B, k, lift, ok, trip      # noqa: F401
from tests.test_lift_chat import booked, do, shift
from tests.test_shop_drivers import people      # noqa: F401

def copy(row, **new):
    """The same row once more, with another id."""
    skip = {c.key for c in inspect(type(row)).primary_key}
    return type(row)(**{**{c.key: getattr(row, c.key) for c in inspect(type(row)).mapper.column_attrs if c.key not in skip}, **new})

def test_a_ride_that_takes_too_long_is_asked_also_on_a_busy_day(lift):      # noqa: F811
    x = lift; o = booked(x); do(x, o, "here"); do(x, o, "riding", code=o["code"]); now = M.now_ms(); shift(o["id"], state_at=now - 20 * 3_600_000)
    with SessionLocal() as db:
        r = db.get(L.LiftOrder, o["id"]); db.add_all([copy(r, number=f"MANY{i}", key=f"many-{i:06d}", state="booked", later_at=now + 3 * 3_600_000, begin_at=now + 3 * 3_600_000, end_at=now + 4 * 3_600_000) for i in range(201)]); db.commit()
    with SessionLocal() as db: X.alerts(db)
    with SessionLocal() as db: assert any(n.params.get("id") == o["id"] for n in db.scalars(select(M.Notice).where(M.Notice.title == "Is everything all right?", M.Notice.user_id == x.uid)))

def test_a_lift_on_the_way_is_found_behind_many_that_only_come_near(lift):      # noqa: F811
    x = lift; t = trip(x); find = lambda: [p["tripId"] for p in ok(x.c.post("/lift/search", headers=x.u, json={"from": A, "to": B}))["people"]]; assert t["id"] in find()
    with SessionLocal() as db:
        r = db.get(L.LiftTrip, t["id"]); away = [[A["lat"] - .2, A["lng"] + .5], [B["lat"] + .2, B["lng"] + .5]]
        db.add_all([copy(r, key=f"many-{i:06d}", line=away, lng1=A["lng"] + .5, leave_at=r.leave_at - 60_000) for i in range(201)]); db.commit()
    assert t["id"] in find()

def test_the_nearest_driver_is_found_among_very_many(lift):      # noqa: F811
    x = lift; ids = [f"usr_many_{i}" for i in range(501)]
    try:
        with SessionLocal() as db:
            u, d, v = db.get(M.User, x.did), db.get(ShopDriver, x.did), db.get(L.LiftVehicle, x.v["bike"]); uniq = {c.name for c in M.User.__table__.columns if c.unique or any(i.unique and c.name in i.columns for i in M.User.__table__.indexes)}
            db.add_all([copy(u, id=i, **{c: f"{i}@many.test" if c == "email" else i if c == "handle" else None for c in uniq - {"id"}}) for i in ids]); db.flush()
            db.add_all([copy(d, user_id=i, lat=A["lat"] + .05, km=1) for i in ids]); db.add_all([copy(v, user_id=i, plate_hash=i) for i in ids]); db.commit()
            for p in db.scalars(select(ShopDriver).where(ShopDriver.user_id.not_in(ids))): p.version += 1      # the ones nearby are written last
            db.commit()
        b = next(s for s in ok(x.c.post("/lift/search", headers=x.u, json={"from": A, "to": B}))["services"] if s["service"] == "bike"); assert b["freeNow"] == 2
    finally:
        with SessionLocal() as db:
            db.execute(text("SET LOCAL statement_timeout = 0"))
            for t, c in ((L.LiftVehicle, L.LiftVehicle.user_id), (ShopDriver, ShopDriver.user_id), (M.User, M.User.id)): db.execute(delete(t).where(c.in_(ids)))
            db.commit()
