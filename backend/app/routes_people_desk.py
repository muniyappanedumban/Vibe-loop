"""People and money desk (owner 14 Dec): every count about accounts on one admin screen. features.peopleDesk, OFF.
Read-only, numbers only: no names, no content. Counted in the database, never every person in memory. A state with few people is folded (small_groups).
What we do not collect is answered as null with the reason in "notCounted"; nothing is estimated.
  GET /admin/people/overview?first=YYYY-MM-DD&last=YYYY-MM-DD&state=TN
Reuses: activity (active days), routes_account_mode (kv acct_mode), small_groups. Money totals stay in Revenue and GST & invoices."""
import datetime as dt
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session
from . import activity as A, models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .small_groups import FLOOR, folded

router = APIRouter(tags=["people-desk"])
BASE["features"].setdefault("peopleDesk", False); META["peopleDesk"] = ("core", "vibeloop-admin", "low", [])
READ = perm("analytics.read")
MAX_DAYS, NOW_MS, DAY = 366, 5 * 60_000, 86_400_000
NOT_COUNTED = {
    "firstOpens": "The app does not tell the server when it is opened before sign-up. Counted from the next app build.",
    "storeInstalls": "Play Store and App Store totals exist only in the store accounts. They show here once those accounts are connected.",
    "gender": "The app does not ask this. It can be added as an optional profile question.",
    "partsOther": "Travel guide, VibeMap, Worth it and RAJI are not counted per person yet.",
    "subZones": "Areas smaller than a district are not stored on accounts, so they cannot be counted.",
    "erased": "Erased accounts leave no row behind, so they cannot be counted afterwards. Counted from the day the counter is added.",
}


def _day(s: str | None, default: str) -> str:
    if not s: return default
    try: return dt.date.fromisoformat(s).isoformat()
    except ValueError: raise HTTPException(400, "Dates are written as 2026-12-14")


def span(first: str | None, last: str | None, today: str) -> tuple[str, str]:
    """The chosen days, both included. No dates: the last 30 days. Never after today, never more than a year."""
    b = min(_day(last, today), today); a = _day(first, A.day_add(b, -29))
    if a > b: raise HTTPException(400, "The first day is after the last day")
    if (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days >= MAX_DAYS: raise HTTPException(400, "Choose a year or less")
    return a, b


@router.get("/admin/people/overview")
def overview(first: str | None = None, last: str | None = None, state: str | None = Query(None, max_length=10), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, a, "peopleDesk"): raise HTTPException(404, "Not found")
    t = A.today(); d1, d2 = span(first, last, t); now = M.now_ms(); U = M.User
    lo, hi = A.day_start_ms(d1), A.day_start_ms(A.day_add(d2, 1)); t0 = A.day_start_ms(t)
    z = db.info.get("staff_zones")      # staff limited to some states see only those
    if z and state and state not in z: raise HTTPException(403, "This state is outside your zones")
    here = (U.state == state,) if state else (U.state.in_(z),) if z else ()
    n = lambda *w: db.scalar(select(func.count()).select_from(U).where(*here, *w)) or 0      # noqa: E731
    people = lambda col, *w: db.scalar(select(func.count(func.distinct(col))).join(U, U.id == col).where(*here, *w)) or 0      # noqa: E731
    seen = U.last_seen_at
    if here and n() < FLOOR:      # one state (or a staff member's zones) with few people: no numbers at all, as the all-India answer folds it under Other
        return {"first": d1, "last": d2, "state": state or None, "tooSmall": True, "floor": FLOOR}
    accounts = {"all": n(), "newToday": n(U.created_at >= t0), "new7": n(U.created_at >= t0 - 6 * DAY), "new30": n(U.created_at >= t0 - 29 * DAY),
                "newInRange": n(U.created_at >= lo, U.created_at < hi), "suspended": n(U.suspended.is_(True)),
                "phoneChecked": n(U.phone_verified.is_(True)), "emailChecked": n(U.email_verified.is_(True))}
    active = {"now": n(seen >= now - NOW_MS), "today": n(seen >= t0), "last7": n(seen >= t0 - 6 * DAY), "last30": n(seen >= t0 - 29 * DAY),
              "quiet7to30": n(seen < t0 - 6 * DAY, seen >= t0 - 29 * DAY), "quiet30": n(seen < t0 - 29 * DAY), "never": n(seen.is_(None)),
              "inRange": people(A.ActiveDay.user_id, A.ActiveDay.day >= d1, A.ActiveDay.day <= d2)}
    P = M.PushToken
    phones = {k: people(P.user_id, P.platform == k) for k in ("android", "ios")}
    O = M.Order; real = (O.test_mode.is_(False),); inr = (O.at >= lo, O.at < hi)
    S = M.Subscription
    pay = {"paidActive": people(S.user_id, S.status == "active", S.renews_at > now),
           "ending7": people(S.user_id, S.status == "active", S.renews_at > now, S.renews_at <= now + 7 * DAY),
           "paidInRange": people(O.user_id, O.status == "paid", *real, *inr),
           "startedNotFinished": people(O.user_id, O.status == "created", *real, *inr),
           "failed": people(O.user_id, O.status == "failed", *real, *inr)}
    dcol = func.to_char(func.timezone("Asia/Kolkata", func.to_timestamp(U.created_at / 1000.0)), "YYYY-MM-DD")
    days = dict(db.execute(select(dcol, func.count()).where(*here, U.created_at >= lo, U.created_at < hi).group_by(dcol)).all())
    act = dict(db.execute(select(A.ActiveDay.day, func.count(func.distinct(A.ActiveDay.user_id))).join(U, U.id == A.ActiveDay.user_id)
                          .where(*here, A.ActiveDay.day >= d1, A.ActiveDay.day <= d2).group_by(A.ActiveDay.day)).all())
    series, d = [], d1
    while d <= d2: series.append({"day": d, "new": days.get(d, 0), "active": act.get(d, 0)}); d = A.day_add(d, 1)
    out = {"first": d1, "last": d2, "state": state or None, "accounts": accounts, "active": active, "phones": phones, "payments": pay, "series": series,
           "notCounted": NOT_COUNTED,
           "notes": {"active": "Active is the last signed-in request. People who hide their last seen are not counted as active now.",
                     "phones": "Phones are counted from accounts that allowed notifications on that kind of phone, so the real number is higher.",
                     "days": "Days are India days, as in Analytics."}}
    if not here:       # kinds and places are for all of India: the kind of an account is not stored per state
        from .models_ads import Advertiser
        from .enterprise_models import EntCompany
        from .pii import on as _pii_on
        key = U.email_bidx if _pii_on(db) else U.email      # as in /admin/identity: grouped by the blind index once encrypted
        many = select(func.count().label("c")).select_from(U).where(key.is_not(None), key != "").group_by(key).having(func.count() > 1)      # accounts without an email share nothing
        many = many.subquery()
        modes = dict(db.execute(text("SELECT coalesce(value->>'mode', 'general') m, count(*) FROM kv WHERE ns = 'acct_mode' GROUP BY 1")).all())
        pro, org = modes.get("professional", 0), modes.get("organisation", 0)
        out["kinds"] = {"personal": max(accounts["all"] - pro - org, 0), "professional": pro, "organisation": org,
                        "advertisers": db.scalar(select(func.count()).select_from(Advertiser)) or 0,
                        "enterpriseCompanies": db.scalar(select(func.count()).select_from(EntCompany)) or 0,
                        "closing": db.scalar(text("SELECT count(*) FROM users WHERE (settings->>'deleteAt') IS NOT NULL")) or 0,
                        "sharedEmailAccounts": int(db.scalar(select(func.coalesce(func.sum(many.c.c), 0)).select_from(many)) or 0)}
        out["places"] = folded({k or "unknown": c for k, c in db.execute(select(U.state, func.count()).group_by(U.state)).all()})
        out["placeUnknown"] = n((U.state == "") | U.state.is_(None))
        from .config_resolver import zones as _zones      # a zone is a group of states (admin: Zones); summed before folding, so a small state still counts in its zone
        per = {k or "": c for k, c in db.execute(select(U.state, func.count()).group_by(U.state)).all()}
        zs = {zk: (z.get("name") or zk, sum(per.get(st, 0) for st in (z.get("states") or []))) for zk, z in _zones(db).items() if isinstance(z, dict) and z.get("states")}
        shown = folded({zk: c for zk, (_, c) in zs.items()})
        out["zones"] = [{"zone": zk, "name": zs[zk][0], "accounts": c} for zk, c in sorted(shown.items(), key=lambda x: -x[1]) if zk in zs]
    elif state:        # inside one state: its districts, from the district people chose in their profile
        dist = U.profile["district"].as_string()
        out["districts"] = folded({k or "unknown": c for k, c in db.execute(select(dist, func.count()).where(U.state == state).group_by(dist)).all()})
        out["districtUnknown"] = n(dist.is_(None) | (dist == ""))
    return out


PART_DAYS = 31


@router.get("/admin/people/parts")
def parts(first: str | None = None, last: str | None = None, state: str | None = Query(None, max_length=10), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    """People who used each part in the chosen days, and in the same number of days just before. At most 31 days, so the count stays quick on big tables."""
    from .realtime import feature
    from .module_stats import WHAT
    if not feature(db, a, "peopleDesk"): raise HTTPException(404, "Not found")
    U = M.User; d1, d2 = span(first, last, A.today()); days = (dt.date.fromisoformat(d2) - dt.date.fromisoformat(d1)).days + 1
    if days > PART_DAYS: raise HTTPException(400, f"Choose {PART_DAYS} days or fewer for this table")
    z = db.info.get("staff_zones")
    if z and state and state not in z: raise HTTPException(403, "This state is outside your zones")
    here = (U.state == state,) if state else (U.state.in_(z),) if z else ()
    if here and (db.scalar(select(func.count()).select_from(U).where(*here)) or 0) < FLOOR: return {"first": d1, "last": d2, "state": state or None, "tooSmall": True, "floor": FLOOR}
    p1 = A.day_add(d1, -days); lo, hi, plo = A.day_start_ms(d1), A.day_start_ms(A.day_add(d2, 1)), A.day_start_ms(p1)
    def people(who, at, more, a_, b_):
        q = select(func.count(func.distinct(who))).where(at >= a_, at < b_, *more)
        return db.scalar(q.join(U, U.id == who).where(*here) if here else q) or 0
    rows = [{"key": k, "part": part, "what": words, "now": people(who, at, more, lo, hi), "before": people(who, at, more, plo, lo)} for k, (part, words, who, at, more) in WHAT.items()]
    return {"first": d1, "last": d2, "beforeFirst": p1, "beforeLast": A.day_add(d1, -1), "state": state or None, "rows": rows, "notCounted": NOT_COUNTED["partsOther"]}


# ---- Costs for profit: typed in by finance staff, month by month. Income comes from the books (/admin/finance/income); profit is income minus these. ----
COST_KINDS = {"servers": "Servers and hosting", "salaries": "Salaries", "storeFees": "Play Store and App Store fees", "paymentFees": "Payment provider fees",
              "marketing": "Marketing", "office": "Office and tools", "other": "Other"}
COST_MAX = 10 ** 12      # paise: ₹1,000 crore a month for one line is a typing mistake
COSTS_NS, COSTS_KEY = "peopleDesk", "costs"


class CostsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    costs: dict[str, int]; reason: str = Field(min_length=5, max_length=300)


def _costs(db: Session) -> dict:
    r = db.get(M.KV, (COSTS_NS, COSTS_KEY)); v = r.value if r and isinstance(r.value, dict) else {}
    return {m: {k: int(x) for k, x in c.items() if k in COST_KINDS and isinstance(x, int) and not isinstance(x, bool)} for m, c in v.items() if isinstance(c, dict)}


@router.get("/admin/people/costs")
def costs(a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, a, "peopleDesk"): raise HTTPException(404, "Not found")
    return {"kinds": COST_KINDS, "months": _costs(db), "unit": "paise"}


@router.put("/admin/people/costs/{month}")
def put_costs(month: str, b: CostsIn, a: M.User = Depends(perm("finance.write")), db: Session = Depends(get_db)):
    """The whole month at once: a line left out is zero. Kept in the history with who and why."""
    from .realtime import feature
    from .security import audit
    if not feature(db, a, "peopleDesk"): raise HTTPException(404, "Not found")
    try: ok = dt.date.fromisoformat(month + "-01").strftime("%Y-%m") == month
    except ValueError: ok = False
    if not ok or month > A.today()[:7]: raise HTTPException(400, "The month is written as 2026-12 and is not in the future")
    for k, x in b.costs.items():
        if k not in COST_KINDS: raise HTTPException(400, f"Unknown cost line: {k}")
        if isinstance(x, bool) or x < 0 or x > COST_MAX: raise HTTPException(400, f"{COST_KINDS[k]}: an amount from 0 up")
    r = db.get(M.KV, (COSTS_NS, COSTS_KEY), with_for_update=True)
    allm = _costs(db); allm[month] = {k: x for k, x in b.costs.items() if x}
    if r: r.value = allm
    else: db.add(M.KV(ns=COSTS_NS, key=COSTS_KEY, value=allm))
    audit(db, a.handle, "people.costs", f"{month} total={sum(allm[month].values())} why={b.reason[:120]}"); db.commit()
    return {"month": month, "costs": allm[month]}
