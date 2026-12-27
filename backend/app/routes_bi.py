"""Business intelligence (Mission Control): one read-only report over a window of days.

  acquisition  — new accounts per day, by country, staff/demo excluded
  engagement   — DAU / WAU / MAU and stickiness (from active_days)
  creators     — creator accounts, active creators (posted in window), posts per day, top creators
  monetisation — paying users, conversion (new → paid), ARPPU, revenue by product (live, non-demo orders)
  funnel       — new accounts → came back another day → posted → paid

Views/watch time live in /admin/signals/summary (Pulse Signals); the BI page shows both. No message content is read. Requires analytics.read."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func, literal_column
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from . import activity as A
from .perms import perm, STAFF_ROLES

router = APIRouter()
READ = perm("analytics.read")
DAY = 86_400_000

def _day(ms: int) -> str: return A.today(ms)  # IST calendar day, same as active_days

@router.get("/admin/bi/overview")
def overview(days: int = Query(30, ge=7, le=180), top: int = Query(8, ge=1, le=25), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    now = M.now_ms(); t = A.today(); start_day = A.day_add(t, -(days - 1))
    start_ms = A.day_start_ms(start_day)
    day_keys = [A.day_add(start_day, i) for i in range(days)]

    # ---- acquisition ----
    fresh = (M.User.created_at >= start_ms, M.User.role.notin_(STAFF_ROLES)); new = select(M.User.id).where(*fresh)      # stays in the database: Postgres takes at most 65,535 ids in a list
    per_day = {d: 0 for d in day_keys}; new_n = 0
    by_country: dict[str, int] = {}
    for at, profile in db.execute(select(M.User.created_at, M.User.profile).where(*fresh).execution_options(yield_per=5000)):
        d = _day(at); new_n += 1
        if d in per_day: per_day[d] += 1
        c = ((profile or {}).get("country") or "—").upper()[:3]; by_country[c] = by_country.get(c, 0) + 1
    total_users = db.scalar(select(func.count()).select_from(M.User).where(M.User.role.notin_(STAFF_ROLES))) or 0

    # ---- engagement ----
    dau = A.distinct_between(db, t, t); wau = A.distinct_between(db, A.day_add(t, -6), t); mau = A.distinct_between(db, A.day_add(t, -29), t)

    # ---- creators ----
    shown = (M.Post.at >= start_ms, M.Post.hidden.is_(False), M.Post.publish_at.is_(None))
    per_author: dict[str, int] = dict(db.execute(select(M.Post.author_id, func.count()).where(*shown).group_by(M.Post.author_id)).all())
    i_day = literal_column(f"(posts.at - {int(start_ms)}) / {DAY}")      # whole days since the first one (IST has no summer time)
    posts_day = {d: 0 for d in day_keys}
    for i, n in db.execute(select(i_day, func.count()).select_from(M.Post).where(*shown).group_by(i_day)):
        if i < days: posts_day[day_keys[i]] = n
    creators_total = db.scalar(select(func.count()).select_from(M.User).where(M.User.role == "creator")) or 0
    top_ids = sorted(per_author, key=lambda k: -per_author[k])[:top]
    users = {u.id: u for u in db.scalars(select(M.User).where(M.User.id.in_(top_ids)))} if top_ids else {}
    top_creators = [{"id": i, "handle": users[i].handle, "name": users[i].name, "posts": per_author[i]} for i in top_ids if i in users]

    # ---- monetisation ----
    live = (M.Order.status.in_(("paid", "refunded")), M.Order.test_mode.is_(False), M.Order.provider != "credits", M.Order.kind != "part", ~M.Order.note.startswith("demo"), func.coalesce(M.Order.paid_at, M.Order.at) >= start_ms)
    orders = db.execute(select(M.Order.user_id, M.Order.amount, M.Order.kind, M.Order.paid_at, M.Order.at)
                        .where(*live)).all()
    payers = {o.user_id for o in orders}; gross = sum(o.amount for o in orders)
    by_product: dict[str, dict] = {}
    for o in orders:
        x = by_product.setdefault(o.kind, {"orders": 0, "gross": 0, "payers": set()}); x["orders"] += 1; x["gross"] += o.amount; x["payers"].add(o.user_id)
    new_payers = db.scalar(select(func.count(func.distinct(M.Order.user_id))).where(*live, M.Order.user_id.in_(new))) or 0

    # ---- funnel (new accounts in the window) ----
    back = select(A.ActiveDay.user_id).where(A.ActiveDay.user_id.in_(new)).group_by(A.ActiveDay.user_id).having(func.count() > 1).subquery()
    returned = db.scalar(select(func.count()).select_from(back)) or 0
    posted = db.scalar(select(func.count(func.distinct(M.Post.author_id))).where(M.Post.author_id.in_(new))) or 0
    steps = [("new", new_n), ("returned", returned), ("posted", posted), ("paid", new_payers)]
    n0 = new_n or 1

    return {"days": days, "from": start_day, "to": t, "generatedAt": now, "shop": _shop(db, start_ms),
            "acquisition": {"newUsers": new_n, "totalUsers": total_users, "perDay": [{"day": d, "users": per_day[d]} for d in day_keys],
                            "byCountry": sorted(({"country": k, "users": v} for k, v in by_country.items()), key=lambda x: -x["users"])},
            "engagement": {"dau": dau, "wau": wau, "mau": mau, "stickiness": round(dau / mau, 3) if mau else 0.0},
            "creators": {"total": creators_total, "active": len(per_author), "posts": sum(per_author.values()), "postsPerDay": [{"day": d, "posts": posts_day[d]} for d in day_keys], "top": top_creators},
            "monetisation": {"payingUsers": len(payers), "gross": gross, "arppu": round(gross / len(payers)) if payers else 0,
                             "conversion": round(new_payers / new_n, 4) if new_n else 0.0, "currencyUnit": "paise",
                             "byProduct": {k: {"orders": v["orders"], "gross": v["gross"], "payers": len(v["payers"])} for k, v in by_product.items()}},
            "funnel": [{"step": s, "users": x, "pct": round(100 * x / n0, 1)} for s, x in steps],
            "notes": ["Staff accounts are excluded. Money counts live-mode, non-demo orders paid in these days.",
                      "Views and watch time come from Pulse Signals (/admin/signals/summary)."]}


def _shop(db: Session, start_ms: int) -> dict:
    """Shop orders in the window (owner audit 20 Dec: one board). Counts real rows only; staff accounts excluded like the rest of this board."""
    from . import models_shop as S
    w = (S.ShopOrder.at >= start_ms, S.ShopOrder.buyer_id.notin_(select(M.User.id).where(M.User.role.in_(STAFF_ROLES))))
    n, buyers = db.execute(select(func.count(), func.count(func.distinct(S.ShopOrder.buyer_id))).where(*w)).one()
    paid, gross = db.execute(select(func.count(), func.coalesce(func.sum(S.ShopOrder.total), 0)).where(*w, S.ShopOrder.pay_state == "paid")).one()
    return {"orders": n, "buyers": buyers, "paidOrders": paid, "paidTotalPaise": int(gross)}
