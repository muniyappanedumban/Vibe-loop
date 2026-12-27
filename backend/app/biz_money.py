"""Business money helpers (owner yes 21 Dec, vl4 preview "Business" ideas 1, 4, 5, 11; built by vl5 so vl4 keeps the rest).
Every part is a shop part switch, OFF: admin on/off, per person, per state/district/store (shop_admin.on via shop_base.on).
Read-only over what the store already has (orders, bills, cash lines, the credit book); nothing moves money, nothing is filed.
  bizMorning   GET  /shop/stores/{sid}/morning              today's orders, waiting orders, new leads, open credit, cash yesterday
  bizGstMonth  GET  /shop/stores/{sid}/gst-month?month=     the store's own month: taxable and GST by rate from its bills (csv too), for its accountant
  bizKhataNudge POST /shop/stores/{sid}/khata/{buyer}/remind a polite Hush notice to a buyer with an open credit amount; once in 3 days
  bizClosing   GET  /shop/stores/{sid}/closing?day=         the day's sales by pay way and the cash lines written, with the gap
RAJI 1.0 may read these answers for the store's own staff and suggest; it never sends a reminder by itself."""
import datetime as dt
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .security import audit, current_user

PARTS = ("bizMorning", "bizGstMonth", "bizKhataNudge", "bizClosing")
SAY = {"bizMorning": ("Morning of the store", "Orders that wait, credit that is open and yesterday's cash, in one look for the store's own people.", "Who sells"),
       "bizGstMonth": ("GST of a month", "Taxable amount and GST by rate from delivered orders, as a file for the store's accountant.", "Who sells"),
       "bizKhataNudge": ("Credit reminder", "A polite note to a buyer with an open credit amount, at most once in 3 days.", "Who sells"),
       "bizClosing": ("Closing of the day", "The day's sales by way of paying beside the cash that was written, with the gap.", "Who sells")}
for _k in PARTS: SA.PARTS.setdefault(_k, SAY[_k]); BASE["features"].setdefault(_k, False); META.setdefault(_k, ("shop", "vibeloop5", "normal", ["shop"]))      # in SA.PARTS, or shop_admin.open_at keeps it closed for ever
router = APIRouter(tags=["biz-money"])
IST = ZoneInfo("Asia/Kolkata"); DAY = 86_400_000
DONE = ("delivered", "collected", "done")


def _store(db: Session, u: M.User, sid: str, part: str, role: str = "accounts") -> S.ShopStore:
    s = B.store_of(db, u, sid, role)
    if not B.on(db, u, part, s): raise HTTPException(404, "Not available")
    return s

def _day(d: str | None) -> tuple[int, int, str]:
    x = dt.datetime.strptime(d, "%Y-%m-%d").replace(tzinfo=IST) if d else dt.datetime.now(IST).replace(hour=0, minute=0, second=0, microsecond=0)
    s = int(x.timestamp() * 1000); return s, s + DAY, x.strftime("%Y-%m-%d")

def _parts(db: Session, sid: str, s: int, e: int):
    P = S.ShopOrderPart; O = S.ShopOrder
    return db.execute(select(P, O.pay_way).join(O, O.id == P.order_id).where(P.store_id == sid, P.at >= s, P.at < e)).all()


@router.get("/shop/stores/{sid}/morning")
def morning(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    st = _store(db, u, sid, "bizMorning", ()); s, e, day = _day(None); P = S.ShopOrderPart
    today = db.scalar(select(func.count()).select_from(P).where(P.store_id == sid, P.at >= s)) or 0
    waiting = db.scalar(select(func.count()).select_from(P).where(P.store_id == sid, P.state.in_(("placed", "accepted", "packed")))) or 0
    r = db.get(M.KV, ("shop_khata", sid)); open_ = sum(max(0, sum(x["amount"] for x in rows)) for rows in ((r.value or {}).values() if r else []))
    cash = db.scalar(select(func.coalesce(func.sum(S.ShopCashLine.amount), 0)).where(S.ShopCashLine.store_id == sid, S.ShopCashLine.at >= s - DAY, S.ShopCashLine.at < s)) or 0
    return {"day": day, "store": st.name, "ordersToday": int(today), "waiting": int(waiting), "creditOpen": int(open_), "cashYesterday": int(cash),
            "raji": f"Good morning. {waiting} orders are waiting." if waiting else "Good morning. Nothing is waiting."}


def _month(m: str) -> tuple[int, int]:
    try: y, mo = map(int, m.split("-")); a = dt.datetime(y, mo, 1, tzinfo=IST)
    except Exception: raise HTTPException(422, "month is YYYY-MM")
    b = dt.datetime(y + (mo == 12), mo % 12 + 1, 1, tzinfo=IST); return int(a.timestamp() * 1000), int(b.timestamp() * 1000)

@router.get("/shop/stores/{sid}/gst-month")
def gst_month(sid: str, month: str = Query(pattern=r"^20\d\d-(0[1-9]|1[0-2])$"), fmt: str = Query("json", pattern="^(json|csv|xlsx|pdf)$"),
              u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    st = _store(db, u, sid, "bizGstMonth"); s, e = _month(month); L = S.ShopOrderLine; rates: dict[int, list[int]] = {}
    for p, _w in _parts(db, sid, s, e):
        if p.state not in DONE: continue
        for l in db.scalars(select(L).where(L.part_id == p.id)):
            gross = l.price * l.qty; bps = l.gst_bps or 0; tax = gross - gross * 10_000 // (10_000 + bps) if bps else 0
            v = rates.setdefault(bps, [0, 0, 0]); v[0] += gross - tax; v[1] += tax; v[2] += 1
    rows = [{"ratePct": k / 100, "taxable": v[0], "gst": v[1], "lines": v[2]} for k, v in sorted(rates.items())]
    tot = {"taxable": sum(x["taxable"] for x in rows), "gst": sum(x["gst"] for x in rows)}
    audit(db, u.handle, "shop.gst_month", f"{sid} {month} {fmt}"); db.commit()
    if fmt != "json":
        from .money_book import as_file
        return as_file({"title": f"GST of {st.name}, {month}", "header": ["GST rate %", "Taxable (₹)", "GST (₹)", "Lines"], "rows": [[x["ratePct"], f"{x['taxable'] / 100:.2f}", f"{x['gst'] / 100:.2f}", x["lines"]] for x in rows],
                        "total": ["Total", f"{tot['taxable'] / 100:.2f}", f"{tot['gst'] / 100:.2f}", ""], "below": ["From delivered orders' prices as sold (GST included). For your accountant; LoopVib files nothing."]}, f"loopvib-gst-{month}", fmt)
    return {"month": month, "store": st.name, "gstin": (st.settings or {}).get("gstin"), "rates": rows, "total": tot,
            "note": "From delivered orders' prices as sold (GST included). Give this to your accountant; LoopVib files nothing."}


@router.post("/shop/stores/{sid}/khata/{buyer}/remind")
def khata_remind(sid: str, buyer: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    st = _store(db, u, sid, "bizKhataNudge", "orders")
    if not B.on(db, u, "shopKhata", st): raise HTTPException(404, "Not available")
    r = db.get(M.KV, ("shop_khata", sid)); rows = ((r.value or {}) if r else {}).get(buyer) or []; open_ = sum(x["amount"] for x in rows)
    if open_ <= 0: raise HTTPException(409, "Nothing is open for this buyer")
    k = kv_lock(db, "biz_remind", f"{sid}:{buyer}", {}); last = (k.value or {}).get("at", 0)
    if last > M.now_ms() - 3 * DAY: raise HTTPException(429, "A reminder went in the last 3 days")
    db.add(M.Notice(user_id=buyer, module="chat", kind="business", title=st.name[:60], body=f"A gentle note: ₹{open_ / 100:,.2f} is open in our credit book. Thank you!",
                    route="ShopStorePage", params={"id": sid}))
    k.value = {"at": M.now_ms()}; audit(db, u.handle, "shop.khata_remind", f"{sid} {buyer}"); db.commit(); return {"sent": True, "open": open_}


@router.get("/shop/stores/{sid}/closing")
def closing(sid: str, day: str | None = Query(None, pattern=r"^20\d\d-\d\d-\d\d$"), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _store(db, u, sid, "bizClosing"); s, e, d = _day(day); by: dict[str, int] = {}; n = 0
    for p, way in _parts(db, sid, s, e):
        if p.state in ("cancelled", "refused"): continue
        by[way or "other"] = by.get(way or "other", 0) + p.total; n += 1
    cash_lines = int(db.scalar(select(func.coalesce(func.sum(S.ShopCashLine.amount), 0)).where(S.ShopCashLine.store_id == sid, S.ShopCashLine.at >= s, S.ShopCashLine.at < e)) or 0)
    cash_sales = sum(v for k, v in by.items() if "cash" in k)
    return {"day": d, "orders": n, "byWay": by, "total": sum(by.values()), "cashSales": cash_sales, "cashWritten": cash_lines, "gap": cash_sales - cash_lines,
            "raji": "Cash matches." if cash_sales == cash_lines else f"Cash differs by ₹{abs(cash_sales - cash_lines) / 100:,.2f}. Count again or write the missing line."}
