"""What people say about the driver (owner's package of 27 Dec 2026, driver page; features.driverStars, OFF). Only the driver reads it. No name, no lift, no day and no written words: those stay with the staff, as lift_stars promises.
The stars are today's: lift_stars after a lift or a parcel, and the reviews of type delivery (shop_store_reviews). New here is only that who gives stars after a lift can also pick ready sentences.
  GET /me/driver/stars     {step, lift: {stars, count, by, waiting}, delivery: the same, said: [{key, name, good, n}]}
Stars are counted in full steps (driverStarStep, five at first): one new star alone would tell who gave it. Less than a step: only how many are waiting.
KV: lift_said {id of the star} {"keys": [...]}; it goes when either side closes the account (lift.erase)."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session
from . import models as M, models_lift as L, shop_base as B, shop_drivers as D
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .models_shop_drivers import ShopDriver, ShopJob
from .security import current_user

NAME, NS = "driverStars", "lift_said"; BASE["features"].setdefault(NAME, False); META.setdefault(NAME, ("core", "vibeloop3", "normal", []))
B.NUMBERS["driverStarStep"] = (5, 3, 50, "What people say about a driver: the driver sees new stars in steps of so many, so nobody can tell who gave them")
SAID = {"calm": ("Drove calmly", True), "time": ("Came on time", True), "kind": ("Friendly", True), "clean": ("Clean vehicle", True), "way": ("Knew the way", True), "care": ("Careful with my things", True),
        "fast": ("Drove too fast", False), "late": ("Came late", False), "rude": ("Not friendly", False), "dirty": ("Vehicle not clean", False), "longer": ("Took a longer way", False)}
router = APIRouter(tags=["lift"]); S, R = L.LiftStar, M.Review


def on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, "driverStars") is True
def choices() -> list[dict]: return [{"key": k, "name": n, "good": g} for k, (n, g) in SAID.items()]
def keep(db: Session, star: str, keys: list[str]) -> None:
    """The sentences picked with this star. The caller commits."""
    if got := [k for k in SAID if k in keys]: db.add(M.KV(ns=NS, key=star, value={"keys": got}))
def forget(db: Session, uid: str) -> None:
    db.execute(delete(M.KV).where(M.KV.ns == NS, M.KV.key.in_(select(S.id).where(or_(S.by_id == uid, S.about_id == uid)))), execution_options={"synchronize_session": False})


def _sum(rows: list, step: int) -> tuple[dict, list]:
    """rows: (id, stars), the oldest first."""
    full = rows[:len(rows) // step * step]; by = {str(k): sum(n == k for _, n in full) for k in range(1, 6)}
    return {"stars": round(sum(n for _, n in full) / len(full), 1) if full else None, "count": len(full), "by": by, "waiting": len(rows) - len(full)}, [i for i, _ in full]

@router.get("/me/driver/stars")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not on(db, u) or not (D.on(db, u) or D._lifts(db, u)) or not db.get(ShopDriver, u.id): raise HTTPException(404, "Not available")
    step = max(3, B.rule(db, "driverStarStep") or 5)      # never below three, whatever a saved number says
    lift, ids = _sum(db.execute(select(S.id, S.stars).join(L.LiftOrder, L.LiftOrder.id == S.order_id).where(S.about_id == u.id, L.LiftOrder.driver_id == u.id).order_by(S.at, S.id)).all(), step)
    brought, _ = _sum(db.execute(select(R.id, R.rating).join(ShopJob, ShopJob.order_ref == R.target_id).where(R.type == "delivery", R.status == "visible", ShopJob.driver_id == u.id, ShopJob.state == "delivered").order_by(R.at, R.id)).all(), step)
    n: dict[str, int] = {}
    for i in range(0, len(ids), 1000):
        for v in db.scalars(select(M.KV.value).where(M.KV.ns == NS, M.KV.key.in_(ids[i:i + 1000]))):
            for k in v.get("keys") or []: n[k] = n.get(k, 0) + 1
    return {"step": step, "lift": lift, "delivery": brought, "said": sorted(({**c, "n": n[c["key"]]} for c in choices() if n.get(c["key"])), key=lambda x: -x["n"])}
