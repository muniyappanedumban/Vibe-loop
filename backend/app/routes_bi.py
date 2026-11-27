"""Business intelligence (Mission Control): one read-only report over a window of days.

  acquisition  — new accounts per day, by country, staff/demo excluded
  engagement   — DAU / WAU / MAU and stickiness (from active_days)
  creators     — creator accounts, active creators (posted in window), posts per day, top creators
  monetisation — paying users, conversion (new → paid), ARPPU, revenue by product (live, non-demo orders)
  funnel       — new accounts → came back another day → posted → paid

Views/watch time live in /admin/signals/summary (Pulse Signals); the BI page shows both. No message content is read. Requires analytics.read."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func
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
    new_users = db.execute(select(M.User.id, M.User.created_at, M.User.profile, M.User.role)
                           .where(M.User.created_at >= start_ms, M.User.role.notin_(STAFF_ROLES))).all()
    new_ids = {u.id for u in new_users}
    per_day = {d: 0 for d in day_keys}
    by_country: dict[str, int] = {}
    for u in new_users:
        d = _day(u.created_at)
        if d in per_day: per_day[d] += 1
        c = ((u.profile or {}).get("country") or "—").upper()[:3]; by_country[c] = by_country.get(c, 0) + 1
    total_users = db.scalar(select(func.count()).select_from(M.User).where(M.User.role.notin_(STAFF_ROLES))) or 0

    # ---- engagement ----
    dau = A.distinct_between(db, t, t); wau = A.distinct_between(db, A.day_add(t, -6), t); mau = A.distinct_between(db, A.day_add(t, -29), t)

    # ---- creators ----
    posts = db.execute(select(M.Post.author_id, M.Post.at).where(M.Post.at >= start_ms, M.Post.hidden.is_(False), M.Post.publish_at.is_(None))).all()
    posts_day = {d: 0 for d in day_keys}; per_author: dict[str, int] = {}
    for p in posts:
        d = _day(p.at)
        if d in posts_day: posts_day[d] += 1
        per_author[p.author_id] = per_author.get(p.author_id, 0) + 1
    creators_total = db.scalar(select(func.count()).select_from(M.User).where(M.User.role == "creator")) or 0
    top_ids = sorted(per_author, key=lambda k: -per_author[k])[:top]
    users = {u.id: u for u in db.scalars(select(M.User).where(M.User.id.in_(top_ids)))} if top_ids else {}
    top_creators = [{"id": i, "handle": users[i].handle, "name": users[i].name, "posts": per_author[i]} for i in top_ids if i in users]

    # ---- monetisation ----
    orders = db.execute(select(M.Order.user_id, M.Order.amount, M.Order.kind, M.Order.paid_at, M.Order.at)
                        .where(M.Order.status.in_(("paid", "refunded")), M.Order.test_mode.is_(False), ~M.Order.note.startswith("demo"),
                               func.coalesce(M.Order.paid_at, M.Order.at) >= start_ms)).all()
    payers = {o.user_id for o in orders}; gross = sum(o.amount for o in orders)
    by_product: dict[str, dict] = {}
    for o in orders:
        x = by_product.setdefault(o.kind, {"orders": 0, "gross": 0, "payers": set()}); x["orders"] += 1; x["gross"] += o.amount; x["payers"].add(o.user_id)
    new_payers = payers & new_ids

    # ---- funnel (new accounts in the window) ----
    returned = set(db.scalars(select(A.ActiveDay.user_id).where(A.ActiveDay.user_id.in_(new_ids)).group_by(A.ActiveDay.user_id).having(func.count() > 1))) if new_ids else set()
    posted = set(db.scalars(select(M.Post.author_id).where(M.Post.author_id.in_(new_ids)).distinct())) if new_ids else set()
    steps = [("new", new_ids), ("returned", returned), ("posted", posted), ("paid", new_payers)]
    n0 = len(new_ids) or 1

    # ---- verified accounts (EM-22-007): email-verified people, verified professionals, verified organisations ----
    kv_count = lambda ns, field, val: sum(1 for r in db.scalars(select(M.KV).where(M.KV.ns == ns)) if (r.value or {}).get(field) == val)
    verified = {"emailVerified": db.scalar(select(func.count()).select_from(M.User).where(M.User.verified == True, M.User.role.notin_(STAFF_ROLES))) or 0,  # noqa: E712
                "professionals": kv_count("pro_verify", "status", "verified"),
                "organisations": sum(1 for r in db.scalars(select(M.KV).where(M.KV.ns == "org")) if ((r.value or {}).get("verification") or {}).get("status") == "verified"),
                "pendingReviews": kv_count("pro_verify", "status", "pending") + sum(1 for r in db.scalars(select(M.KV).where(M.KV.ns == "org")) if ((r.value or {}).get("verification") or {}).get("status") == "pending")}
    return {"days": days, "from": start_day, "to": t, "generatedAt": now, "verified": verified,
            "acquisition": {"newUsers": len(new_ids), "totalUsers": total_users, "perDay": [{"day": d, "users": per_day[d]} for d in day_keys],
                            "byCountry": sorted(({"country": k, "users": v} for k, v in by_country.items()), key=lambda x: -x["users"])},
            "engagement": {"dau": dau, "wau": wau, "mau": mau, "stickiness": round(dau / mau, 3) if mau else 0.0},
            "creators": {"total": creators_total, "active": len(per_author), "posts": len(posts), "postsPerDay": [{"day": d, "posts": posts_day[d]} for d in day_keys], "top": top_creators},
            "monetisation": {"payingUsers": len(payers), "gross": gross, "arppu": round(gross / len(payers)) if payers else 0,
                             "conversion": round(len(new_payers) / len(new_ids), 4) if new_ids else 0.0, "currencyUnit": "paise",
                             "byProduct": {k: {"orders": v["orders"], "gross": v["gross"], "payers": len(v["payers"])} for k, v in by_product.items()}},
            "funnel": [{"step": s, "users": len(x), "pct": round(100 * len(x) / n0, 1)} for s, x in steps],
            "notes": ["Staff accounts are excluded. Money counts live-mode, non-demo orders paid in the window (amounts in paise).",
                      "Views and watch time come from Pulse Signals (/admin/signals/summary)."]}
