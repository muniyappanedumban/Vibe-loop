"""What people say about the driver (driver_stars.py; features.driverStars, OFF): full steps only, no names, no words, only for the driver, gone with the account."""
from sqlalchemy import delete, func, select
from app import driver_stars as DS, lift as F, models as M, models_lift as L
from app.config_resolver import BASE
from app.db import SessionLocal
from app.models_shop_drivers import ShopJob
from tests.test_lift import do, lift, ok, pay, pick, see, want, yes      # noqa: F401
from tests.test_shop_drivers import people      # noqa: F401

def _more(x, n, stars, said=()):      # the lifts of other people, already over
    with SessionLocal() as db:
        o = db.scalar(select(L.LiftOrder).where(L.LiftOrder.driver_id == x.did).limit(1)); cols = [c.name for c in L.LiftOrder.__table__.columns if c.name not in ("id", "number", "key")]
        for _ in range(n):
            k = db.scalar(select(func.count()).select_from(L.LiftOrder)); r = L.LiftOrder(**{c: getattr(o, c) for c in cols}, number=f"T-{k}", key=f"T-{k}"); db.add(r); db.flush()
            s = L.LiftStar(order_id=r.id, by_id=None, about_id=x.did, stars=stars, words="secret words"); db.add(s); db.flush(); DS.keep(db, s.id, list(said))
        db.commit()

def test_the_driver_reads_steps_and_never_one_star(lift, monkeypatch):      # noqa: F811
    x = lift; url = "/me/driver/stars"; assert BASE["features"]["driverStars"] is False; ok(x.c.get(url, headers=x.d), 404)
    o = want(x); mine = f"/lift/orders/{o['id']}/stars"; assert "choices" not in ok(x.c.get(mine, headers=x.u))
    monkeypatch.setitem(BASE["features"], "driverStars", True); assert {c["key"] for c in ok(x.c.get(mine, headers=x.u))["choices"]} == set(DS.SAID)
    yes(x, o); pick(x, o); assert pay(o); code = see(x, o)["code"]; do(x, o, "here"); ok(x.c.post(f"/lift/orders/{o['id']}/step", headers=x.d, json={"to": "riding", "code": code})); do(x, o, "done")
    assert "choices" not in ok(x.c.get(mine, headers=x.d))      # a driver picks no sentences about a person
    ok(x.c.post(mine, headers=x.u, json={"stars": 1, "words": "too fast", "said": ["fast", "nonsense", "fast"]})); ok(x.c.post(mine, headers=x.d, json={"stars": 1, "said": ["rude"]}))
    with SessionLocal() as db: assert [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == DS.NS))] == [{"keys": ["fast"]}]
    a = ok(x.c.get(url, headers=x.d)); assert a["lift"] == {"stars": None, "count": 0, "by": {str(k): 0 for k in range(1, 6)}, "waiting": 1} and a["said"] == []
    _more(x, 4, 5, ["calm"]); b = x.c.get(url, headers=x.d); v = ok(b); assert v["lift"]["stars"] == 4.2 and v["lift"]["count"] == 5 and v["lift"]["waiting"] == 0
    assert [(s["key"], s["n"]) for s in v["said"]] == [("calm", 4), ("fast", 1)] and "secret" not in b.text and "too fast" not in b.text.lower().replace("drove too fast", "") and x.uid not in b.text
    _more(x, 1, 1, ["rude"]); w = ok(x.c.get(url, headers=x.d)); assert w["lift"]["stars"] == 4.2 and w["lift"]["waiting"] == 1 and w["said"] == v["said"]      # one more alone changes nothing
    ok(x.c.get(url, headers=x.u), 404)      # not a driver
    with SessionLocal() as db:
        F.erase(db, x.uid); db.flush(); left = [r.value["keys"] for r in db.scalars(select(M.KV).where(M.KV.ns == DS.NS))]; assert ["fast"] not in left and len(left) == 5
        F.erase(db, x.did); db.flush(); assert not db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == DS.NS)); db.rollback()
        db.execute(delete(M.KV).where(M.KV.ns == DS.NS)); db.commit()

def test_stars_of_deliveries_count_for_who_brought_them(lift, monkeypatch):      # noqa: F811
    x = lift; monkeypatch.setitem(BASE["features"], "driverStars", True)
    with SessionLocal() as db:
        for n in range(5):
            db.add(ShopJob(order_ref=f"part-{n}", work="stores", driver_id=x.did, state="delivered")); db.add(M.Review(type="delivery", author_id=x.uid, target_id=f"part-{n}", rating=4, text="private", status="visible"))
        db.add(M.Review(type="delivery", author_id=x.uid, target_id="part-of-another", rating=1, text="", status="visible")); db.commit()
    try:
        r = x.c.get("/me/driver/stars", headers=x.d); assert ok(r)["delivery"]["stars"] == 4.0 and r.json()["delivery"]["count"] == 5 and "private" not in r.text
    finally:
        with SessionLocal() as db: db.execute(delete(M.Review).where(M.Review.type == "delivery", M.Review.author_id == x.uid)); db.commit()
