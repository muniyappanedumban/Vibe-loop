"""Stars after a lift (lift_stars.py): only when it is done, one for each side, never changed, never shown who gave them."""
from app import lift as F, models_lift as L
from app.db import SessionLocal
from sqlalchemy import select
from tests.test_lift import do, lift, ok, pay, pick, see, want, yes      # noqa: F401
from tests.test_shop_drivers import people      # noqa: F401

def test_stars(lift):      # noqa: F811
    x = lift; o = want(x); url = f"/lift/orders/{o['id']}/stars"; give = lambda h, n, code=200, words="": ok(x.c.post(url, headers=h, json={"stars": n, "words": words}), code)
    assert ok(x.c.get(url, headers=x.u)) == {"mine": None}; ok(x.c.get(url, headers=x.u2), 404); give(x.u2, 5, 404); give(x.u, 5, 409)
    yes(x, o); pick(x, o); assert pay(o); code = see(x, o)["code"]; do(x, o, "here"); ok(x.c.post(f"/lift/orders/{o['id']}/step", headers=x.d, json={"to": "riding", "code": code})); give(x.u, 5, 409); do(x, o, "done")
    give(x.u, 0, 422); give(x.u, 6, 422); assert give(x.u, 4, words="  calm   driver ") == {"mine": {"stars": 4, "words": "calm driver"}}; assert give(x.u, 1)["mine"]["stars"] == 4      # the first one stays
    assert ok(x.c.get(url, headers=x.d)) == {"mine": None} and give(x.d, 5)["mine"]["stars"] == 5      # the driver sees only their own
    with SessionLocal() as db:
        assert {(s.about_id, s.stars) for s in db.scalars(select(L.LiftStar))} == {(x.did, 4), (x.uid, 5)} and F.stars_of(db, {x.did})[x.did] == {"stars": 4.0, "of": 1}

def test_who_leaves_takes_the_words_and_the_star_stays(lift):      # noqa: F811
    x = lift; o = want(x)
    with SessionLocal() as db:
        db.add(L.LiftStar(order_id=o["id"], by_id=x.uid, about_id=x.did, stars=4, words="calm driver")); db.flush(); F.erase(db, x.uid); db.expire_all()
        r = db.scalar(select(L.LiftStar).where(L.LiftStar.order_id == o["id"])); assert (r.stars, r.words) == (4, ""); db.rollback()
