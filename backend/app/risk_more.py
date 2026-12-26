"""More fraud warnings (owner's list of 27 Dec, section 50; vibeloop7). They join routes_risk: the same flags, page, right and decisions, and a person decides, always.
Each check is a setting of that page and OFF until it is ticked:

  missed_bookings  (bookingCheck) one customer whose bookings, lifts and orders often end with "didn't come" or are called off, or who holds bookings at several stores for one time
  driver_signs     (driverCheck)  one delivery person: "delivered" far from the address (only when the phone's place was known at that moment), or lifts called off after saying yes
  invite_abuse     (inviteCheck)  one person whose invited accounts sign in on their own phone, or on one phone together
  new_accounts     (signupCheck)  many accounts made on one phone in a day
  staff_refused    (staffCheck)   one staff member whose changes were refused many times in a day, or who made many changes at night (0 to 5 India time)

A sign is not proof: families share phones, a big gate can be far from the door. So every flag here is low or medium and nothing is ever held or stopped by it."""
import datetime as dt
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_lift as L, models_shop as S, routes_risk as R
from .models_shop_drivers import ShopJob

DAY, H = R.DAY, R.H
REFUSED = "staff.refused"


def _last(row, to: str, who: str) -> bool:
    x = (row.steps or [{}])[-1]; return x.get("to") == to and x.get("who") == who


def d_bookings(db: Session, cfg: dict, now: int) -> list:
    if not cfg["bookingCheck"]: return []
    B, P, O, A = S.ShopBooking, S.ShopOrderPart, S.ShopOrder, L.LiftOrder; since = now - 30 * DAY; got: dict[str, dict] = {}
    def add(uid, k, n): got.setdefault(uid, {}); got[uid][k] = got[uid].get(k, 0) + n
    for uid, n in db.execute(select(B.user_id, func.count()).where(B.user_id.is_not(None), B.state == "missed", B.from_at >= since).group_by(B.user_id)): add(uid, "missed30d", n)
    for uid, n in db.execute(select(A.person_id, func.count()).where(A.person_id.is_not(None), A.state == "not_there", A.state_at >= since).group_by(A.person_id)):
        n = sum(_last(o, "not_there", "D") for o in db.scalars(select(A).where(A.person_id == uid, A.state == "not_there", A.state_at >= since).limit(200))); add(uid, "missed30d", n)      # the driver waited; not when it was the driver who didn't come
    many = lambda col, *w: select(col, func.count()).where(col.is_not(None), *w).group_by(col).having(func.count() >= 2)
    for uid, _n in db.execute(many(A.person_id, A.state == "cancelled", A.driver_id.is_not(None), A.state_at >= since)).all():
        add(uid, "calledOff30d", sum(_last(o, "cancelled", "P") for o in db.scalars(select(A).where(A.person_id == uid, A.state == "cancelled", A.driver_id.is_not(None), A.state_at >= since).limit(200))))
    for uid, _n in db.execute(select(O.buyer_id, func.count()).join(P, P.order_id == O.id).where(P.state == "cancelled", P.state_at >= since).group_by(O.buyer_id).having(func.count() >= 2)).all():
        add(uid, "calledOff30d", sum(_last(p, "cancelled", "B") for p in db.scalars(select(P).join(O, O.id == P.order_id).where(O.buyer_id == uid, P.state == "cancelled", P.state_at >= since).limit(200))))
    for uid, at, n in db.execute(select(B.user_id, B.from_at, func.count(func.distinct(B.store_id))).where(B.user_id.is_not(None), B.state.in_(("asked", "yes")), B.from_at > now)
                                 .group_by(B.user_id, B.from_at).having(func.count(func.distinct(B.store_id)) >= cfg["bookingSameTime"])):
        got.setdefault(uid, {}); got[uid]["sameTime"] = max(got[uid].get("sameTime", 0), n)
    return [R.flag(db, "missed_bookings", "medium" if e.get("missed30d", 0) >= cfg["bookingMissed30d"] else "low", "user", uid, {k: v for k, v in e.items() if v}, cfg, key=_month())
            for uid, e in got.items() if e.get("missed30d", 0) >= cfg["bookingMissed30d"] or e.get("calledOff30d", 0) >= cfg["bookingOff30d"] or e.get("sameTime")]


def _month() -> str: return R.today()[:7]      # counted over 30 days: one flag a month for a person, not one a day


def far(db: Session, j: ShopJob, now: int) -> int | None:
    """Metres between the phone and the door when "delivered" was tapped, in whole hundreds. None: the check is off, or the place wasn't known or was older than 3 minutes."""
    from .shop_drivers import metres
    if not j.live or now - int(j.live.get("at") or 0) > 180_000 or not R.settings(db)["driverCheck"]: return None
    m = metres(j.live.get("lat"), j.live.get("lng"), j.to_lat, j.to_lng); return None if m is None else round(m, -2)


def d_drivers(db: Session, cfg: dict, now: int) -> list:
    if not cfg["driverCheck"]: return []
    A = L.LiftOrder; since = now - 30 * DAY; got: dict[str, dict] = {}
    for uid, steps in db.execute(select(ShopJob.driver_id, ShopJob.steps).where(ShopJob.driver_id.is_not(None), ShopJob.state == "delivered", ShopJob.over_at >= since)):
        m = next((x.get("farM") for x in reversed(steps or []) if x.get("to") == "delivered"), None)
        if m is not None and m >= cfg["driverFarM"]: e = got.setdefault(uid, {}); e["farDrops30d"] = e.get("farDrops30d", 0) + 1; e["farthestM"] = max(e.get("farthestM", 0), m)
    for uid, _n in db.execute(select(A.driver_id, func.count()).where(A.driver_id.is_not(None), A.state == "cancelled", A.state_at >= since).group_by(A.driver_id).having(func.count() >= cfg["driverOff30d"])).all():
        got.setdefault(uid, {})["driverOff30d"] = sum(_last(o, "cancelled", "D") for o in db.scalars(select(A).where(A.driver_id == uid, A.state == "cancelled", A.state_at >= since).limit(500)))
    return [R.flag(db, "driver_signs", "medium", "user", uid, {k: v for k, v in e.items() if v}, cfg, key=_month())
            for uid, e in got.items() if e.get("farDrops30d", 0) >= cfg["driverFar30d"] or e.get("driverOff30d", 0) >= cfg["driverOff30d"]]


def d_invites(db: Session, cfg: dict, now: int) -> list:
    if not cfg["inviteCheck"]: return []
    from .invite_links import BY
    V = M.AuthSession; K = M.KV; by = K.value["by"].as_string(); out = []
    for who, _n in db.execute(select(by, func.count()).where(K.ns == BY, K.value["at"].as_float() >= now - 30 * DAY).group_by(by).having(func.count() >= cfg["inviteOnePhone"])).all():
        ids = [x for x in db.scalars(select(K.key).where(K.ns == BY, by == who).limit(2000))]; phones: dict[str, set] = {}
        for uid, d in db.execute(select(V.user_id, V.device_id).where(V.user_id.in_([who, *ids]), V.device_id != "").distinct()): phones.setdefault(d, set()).add(uid)
        n = max((len(p - {who}) for p in phones.values()), default=0)
        if n >= cfg["inviteOnePhone"] and db.get(M.User, who): out.append(R.flag(db, "invite_abuse", "medium", "user", who, {"invited": len(ids), "invitedOnePhone": n, "ownPhone": any(who in p and len(p) > cfg["inviteOnePhone"] for p in phones.values()) or None}, cfg, key=_month()))
    return out


def d_signups(db: Session, cfg: dict, now: int) -> list:
    if not cfg["signupCheck"]: return []
    V, U = M.AuthSession, M.User
    rows = db.execute(select(V.device_id, func.count(func.distinct(U.id)), func.max(U.id)).join(U, U.id == V.user_id).where(V.device_id != "", U.created_at >= now - DAY, V.created_at >= now - DAY)
                      .group_by(V.device_id).having(func.count(func.distinct(U.id)) >= cfg["signupOnePhone24h"])).all()
    return [R.flag(db, "new_accounts", "medium", "user", uid, {"madeOnePhone24h": n}, cfg) for _d, n, uid in rows]


def d_staff(db: Session, cfg: dict, now: int) -> list:
    """Counted from the audit log. The owner is left out; staff are told nothing, the flag is for whoever may read this page."""
    if not cfg["staffCheck"]: return []
    from .perms import STAFF_ROLES
    A = M.Audit; people = {u.handle: u.id for u in db.scalars(select(M.User).where(M.User.role.in_([r for r in STAFF_ROLES if r != "owner"])))}
    if not people: return []
    got: dict[str, dict] = {}
    for h, n in db.execute(select(A.actor, func.count()).where(A.at >= now - DAY, A.action == REFUSED, A.actor.in_(people)).group_by(A.actor)):
        if n >= cfg["staffRefused24h"]: got.setdefault(h, {})["refused24h"] = n
    day = dt.datetime.fromtimestamp(now / 1000, dt.timezone(dt.timedelta(hours=5, minutes=30))).replace(hour=0, minute=0, second=0, microsecond=0); a = int(day.timestamp() * 1000)
    for h, n in db.execute(select(A.actor, func.count()).where(A.at >= a, A.at < a + 5 * H, A.action != REFUSED, A.actor.in_(people)).group_by(A.actor)):
        if n >= cfg["staffNightChanges"]: got.setdefault(h, {})["nightChanges"] = n
    return [R.flag(db, "staff_refused", "medium", "user", people[h], e, cfg) for h, e in got.items()]


def refused(uid: str, need: str, method: str) -> None:
    """perms.perm said no to a change (reads are not counted: a page asks for many things by itself). A line of its own, so it stays although the request ends in an error."""
    if method in ("GET", "HEAD"): return
    from .db import SessionLocal
    from .security import audit
    with SessionLocal() as db:
        if not R.settings(db)["staffCheck"]: return
        u = db.get(M.User, uid)
        if u: audit(db, u.handle, REFUSED, f"{method} {need}"); db.commit()


R.DETECTORS += [d_bookings, d_drivers, d_invites, d_signups, d_staff]
