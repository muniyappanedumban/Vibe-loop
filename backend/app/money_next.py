"""Money next phase (owner yes 21 Dec via vibeloop1: vl5's 44 preview ideas for payments, GST/audit, finance and wallet).
Every new idea is its own switch, OFF; admin on/off, per person and per state come from the Feature Center (realtime.feature).
An idea an existing module already covers gets no new switch: IDEAS names the module it extends (no duplicates).
Free only: nothing here calls a paid service, moves real money or charges anyone. RAJI 1.0 may read the GET answers
(the person's own data only) and suggest; it never switches anything on, never pays, never calls mark_paid.
Prices, limits and rates are admin settings; confirm tax wording with the CA.
(n, key or None, area, extends)"""
import csv, io, re, zipfile
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import String, cast, func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .security import audit, current_user

IDEAS = [
    (1, "payReminder", "payments", ""), (2, "upiAppMemory", "payments", ""), (3, None, "payments", "splitBill / groupBuy (next_phase 28, 32)"),
    (4, "counterQr", "payments", ""), (5, "payDoctor", "payments", ""), (6, "savedPayees", "payments", ""),
    (7, None, "payments", "money_limits quoteMinutes (price held, countdown on the quote)"), (8, "payPauseDays", "payments", ""),
    (9, None, "payments", "money_bills share (bills in Hush)"), (10, None, "payments", "payReminder (an order left for later is in the same list)"),
    (11, "trustBadge", "payments", ""),
    (12, "gstinCheck", "gst", ""), (13, "hsnFinder", "gst", ""), (14, "eInvoicePack", "gst", ""), (15, "gstMismatch", "gst", ""),
    (16, None, "gst", "gst.credit_note + debit_notes.py"), (17, None, "gst", "admin audit log"), (18, "yearPack", "gst", ""),
    (19, "rcmBook", "gst", ""), (20, "supplySplit", "gst", ""), (21, "taxSchedule", "gst", ""), (22, None, "gst", "auditor role (perms)"),
    (23, "cashForecast", "finance", ""), (24, "budgetActual", "finance", ""), (25, "vendorBills", "finance", ""),
    (26, None, "finance", "vendorBills (two-step approval by amount band)"), (27, "settleTracker", "finance", ""), (28, "feeExplorer", "finance", ""),
    (29, "sellerStatement", "finance", ""), (30, "refundCost", "finance", ""), (31, None, "finance", "money_book.py"),
    (32, None, "finance", "brand_books.py"), (33, "financeScore", "finance", ""),
    (34, "walletGoals", "wallet", ""), (35, "familySpends", "wallet", ""), (36, "selfSpendLimit", "wallet", ""), (37, "cashbackList", "wallet", ""),
    (38, None, "wallet", "credits.py grant (staff) - person-to-person gifts wait for the payments yes"), (39, "walletFreeze", "wallet", ""),
    (40, "moneyStatement", "wallet", ""), (41, None, "wallet", "money_limits lowCredits + ad AutoTopup"), (42, "spendCategories", "wallet", ""),
    (43, None, "wallet", "enterprise_budgets.py (members spend under a limit)"), (44, None, "wallet", "pay_direct pay problems"),
]
KEYS = [k for _, k, *_ in IDEAS if k]
STAFF_KEYS = {"payPauseDays", "hsnFinder", "eInvoicePack", "gstMismatch", "yearPack", "rcmBook", "taxSchedule", "cashForecast", "budgetActual",
              "vendorBills", "settleTracker", "feeExplorer", "refundCost", "financeScore"}
for _k in KEYS: BASE["features"].setdefault(_k, False); META.setdefault(_k, ("money", "vibeloop5", "money", []))

router = APIRouter(tags=["money-next"])
READ, FIN = perm("finance"), perm("finance")
DAY = 86_400_000
NS = "moneynext"


def _on(db: Session, u: M.User | None, key: str) -> None:
    from .realtime import feature
    if feature(db, u, key) is not True: raise HTTPException(404, "Not available")

def _kv(db: Session, key: str, default):
    r = db.get(M.KV, (NS, key)); return (r.value if r else None) or default

def _put(db: Session, key: str, v) -> None: db.merge(M.KV(ns=NS, key=key, value=v))

def _reason(b: dict) -> str:
    w = str(b.get("reason") or "").strip()
    if len(w) < 3: raise HTTPException(422, "Give a reason")
    return w[:200]

def _month(m: str) -> tuple[int, int]:
    import datetime as dt
    from zoneinfo import ZoneInfo
    if not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", m or ""): raise HTTPException(422, "month is YYYY-MM")
    y, mo = map(int, m.split("-")); z = ZoneInfo("Asia/Kolkata")
    s = dt.datetime(y, mo, 1, tzinfo=z); e = dt.datetime(y + (mo == 12), mo % 12 + 1, 1, tzinfo=z)
    return int(s.timestamp() * 1000), int(e.timestamp() * 1000)

def _int(v, top: int, what: str) -> int:
    """A whole number from 0 to top, or a plain refusal: never a server error for something typed."""
    if v in (None, ""): return 0
    if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= top: raise HTTPException(422, what)
    return v

def _rs(p) -> str: return f"{int(p or 0) / 100:.2f}"

def _spent(db: Session, uid: str, s: int, e: int | None = None, test: bool = False) -> dict[str, int]:
    """What this person paid in a time, for each kind, less what came back (a part refund too). What was paid with service credits was paid with their pack and isn't counted again. test: a test payment counts as well (a limit must be possible to try out)."""
    from .models_recon import Refund as RF
    O = M.Order; back = select(func.coalesce(func.sum(RF.amount), 0)).where(RF.order_id == O.id, RF.status == "processed").correlate(O).scalar_subquery()
    q = select(O.kind, func.sum(O.amount - back)).where(O.user_id == uid, O.status == "paid", O.provider.not_in(("credits", "parts")), O.at >= s, *(() if e is None else (O.at < e,)), *(() if test else (O.test_mode.is_(False),))).group_by(O.kind)
    return {k: int(n) for k, n in db.execute(q)}


# ================================================================ PAYMENTS
# 1 + 10: unpaid orders, with a "not now" that hides one for a day
@router.get("/me/wallet/unpaid")
def unpaid(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "payReminder")
    from . import money_limits
    since = M.now_ms() - money_limits.pending_ttl_ms(db); snooze = _kv(db, f"snooze:{u.id}", {})
    os = db.scalars(select(M.Order).where(M.Order.user_id == u.id, M.Order.status == "created", M.Order.at >= since).order_by(M.Order.at.desc()).limit(20))
    return {"items": [{"id": o.id, "kind": o.kind, "amount": o.amount, "at": o.at} for o in os if snooze.get(o.id, 0) < M.now_ms()]}

@router.post("/me/wallet/unpaid/{oid}/later")
def later(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "payReminder")
    o = db.get(M.Order, oid)
    if not o or o.user_id != u.id: raise HTTPException(404, "No such order")
    r = kv_lock(db, NS, f"snooze:{u.id}", {}); v = {k: t for k, t in (r.value or {}).items() if t > M.now_ms()}
    v[oid] = M.now_ms() + DAY; r.value = dict(list(v.items())[-50:]); db.commit(); return {"until": v[oid]}

# 2: the UPI app this person last chose (a name only; the phone opens it)
UPI_APPS = ("gpay", "phonepe", "paytm", "bhim", "amazonpay", "cred", "other")
@router.get("/me/wallet/upi-app")
def get_upi_app(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "upiAppMemory"); return {"app": _kv(db, f"upiapp:{u.id}", {}).get("app")}

@router.put("/me/wallet/upi-app")
def put_upi_app(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "upiAppMemory")
    if b.get("app") not in UPI_APPS: raise HTTPException(422, "app is one of " + ", ".join(UPI_APPS))
    _put(db, f"upiapp:{u.id}", {"app": b["app"]}); db.commit(); return {"app": b["app"]}

# 4: a store's counter QR: the store's own UPI ID with the amount; the buyer's UPI app pays the store directly
@router.get("/shop/stores/{sid}/counter-qr")
def counter_qr(sid: str, amount: int = Query(ge=100, le=10_000_000), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "counterQr")
    from urllib.parse import quote
    from . import pay_direct, models_shop as S
    s = db.scalar(select(S.ShopStore).where(S.ShopStore.owner_id == u.id).order_by(S.ShopStore.id).limit(1)) if sid == "mine" else db.get(S.ShopStore, sid)
    if not s or s.owner_id != u.id: raise HTTPException(404, "No such store")
    vpa = pay_direct.seller_vpa(db, s)
    if not vpa: raise HTTPException(409, "Add the store's UPI ID first")
    return {"upi": f"upi://pay?pa={quote(vpa)}&pn={quote(s.name[:40])}&am={amount / 100:.2f}&cu=INR&tn={quote('LoopVib counter')}", "amount": amount, "payee": s.name}

# 5: why a payment did not go through, in plain words, with the next steps
@router.get("/me/orders/{oid}/why")
def why(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "payDoctor")
    o = db.get(M.Order, oid)
    if not o or o.user_id != u.id: raise HTTPException(404, "No such order")
    from .pay_words import of
    w = of(db, o); return {"status": o.status, "phase": w["phase"], "reason": w["say"], "steps": w["steps"]}

# 6: people and stores this person paid before (from their own paid orders)
@router.get("/me/wallet/payees")
def payees(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "savedPayees")
    rows = db.execute(select(M.Order.kind, M.Order.ref_id, func.max(M.Order.at), func.count()).where(M.Order.user_id == u.id, M.Order.status == "paid")
                      .group_by(M.Order.kind, M.Order.ref_id).order_by(func.max(M.Order.at).desc()).limit(30)).all()
    last = {(o.kind, o.ref_id): o.amount for o in db.scalars(select(M.Order).where(M.Order.user_id == u.id, M.Order.status == "paid").order_by(M.Order.at.desc()).limit(200))}
    return {"items": [{"kind": k, "ref": r, "lastAt": t, "times": n, "lastAmount": last.get((k, r))} for k, r, t, n in rows]}

# 8: dated pay pauses (bank holidays): the admin picks days and kinds; create_order refuses those kinds on that day
@router.get("/admin/money/pause-days")
def get_pause_days(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    _on(db, a, "payPauseDays"); return {"days": _kv(db, "pausedays", [])}

@router.put("/admin/money/pause-days")
def put_pause_days(b: dict = Body(...), a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    _on(db, a, "payPauseDays"); why_ = _reason(b); days = b.get("days")
    if not isinstance(days, list) or len(days) > 100: raise HTTPException(422, "days is a list (at most 100)")
    out = []
    for d in days:
        if not isinstance(d, dict) or not re.fullmatch(r"20\d\d-\d\d-\d\d", str(d.get("day"))) or not isinstance(d.get("kinds", []), list):
            raise HTTPException(422, "each day is {day: YYYY-MM-DD, kinds: [...], note}")
        out.append({"day": d["day"], "kinds": [str(k)[:30] for k in d.get("kinds", [])][:30], "note": str(d.get("note") or "")[:120]})
    _put(db, "pausedays", out); audit(db, a.handle, "money.pause_days", f"{len(out)} days ({why_})"); db.commit(); return {"days": out}

def check_pause_day(db: Session, u: M.User | None, kind: str) -> None:
    """Called by routes_money.create_order. An empty kinds list pauses every kind that day."""
    from .realtime import feature
    if feature(db, u, "payPauseDays") is not True: return
    import datetime as dt
    from zoneinfo import ZoneInfo
    today = dt.datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%Y-%m-%d")
    for d in _kv(db, "pausedays", []):
        if d["day"] == today and (not d["kinds"] or kind in d["kinds"]): raise HTTPException(409, d["note"] or "Payments for this are paused today. Please try tomorrow.")

# 11: how a paid order was checked
@router.get("/me/orders/{oid}/badge")
def badge(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "trustBadge")
    o = db.get(M.Order, oid)
    if not o or o.user_id != u.id: raise HTTPException(404, "No such order")
    if o.status != "paid": return {"badge": None}
    return {"badge": "finance" if o.provider == "upi_direct" else "credits" if o.provider == "credits" else "gateway",
            "text": "UPI payment checked by LoopVib finance" if o.provider == "upi_direct" else "Paid with your service credits" if o.provider == "credits" else f"Paid through {o.provider.title()}, confirmed to our server"}


# ================================================================ GST / AUDIT
# 12: GSTIN shape, state code and check digit (the public GSTN rule; no paid lookup)
_CH = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
def gstin_ok(g: str) -> tuple[bool, str]:
    g = (g or "").strip().upper()
    if not re.fullmatch(r"\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]", g): return False, "A GSTIN is 15 letters and numbers: 2-digit state, PAN, entity number, Z, check digit"
    from .gst import STATE_BY_NAME
    if g[:2] not in set(STATE_BY_NAME.values()): return False, "The first two digits are not an Indian state code"
    s = 0
    for i, c in enumerate(g[:14]):
        p = _CH.index(c) * (2 if i % 2 else 1); s += p // 36 + p % 36
    if _CH[(36 - s % 36) % 36] != g[14]: return False, "The last character does not match (a typing mistake?)"
    return True, "Looks right. LoopVib checks the shape only, not the GST portal."

@router.get("/gst/check-gstin")
def check_gstin(g: str = Query(max_length=20), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "gstinCheck"); ok, why_ = gstin_ok(g); return {"ok": ok, "why": why_, "state": g[:2] if ok else None}

# 13: HSN/SAC codes finance keeps, searchable by word
@router.get("/gst/codes")
def codes(q: str = Query("", max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "hsnFinder"); w = q.lower().strip(); xs = _kv(db, "hsn", [])
    return {"items": [x for x in xs if not w or w in x["words"].lower() or x["code"].startswith(w)][:30]}

@router.put("/admin/gst/codes")
def put_codes(b: dict = Body(...), a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    _on(db, a, "hsnFinder"); why_ = _reason(b); xs = b.get("codes")
    if not isinstance(xs, list) or len(xs) > 2000: raise HTTPException(422, "codes is a list (at most 2000)")
    out = []
    for x in xs:
        if not isinstance(x, dict) or not re.fullmatch(r"\d{4,8}", str(x.get("code"))): raise HTTPException(422, "each code is {code: 4-8 digits, words, rateBps}")
        out.append({"code": x["code"], "words": str(x.get("words") or "")[:200], "rateBps": _int(x.get("rateBps"), 4000, "Type a GST rate from 0 to 40 per cent")})
    _put(db, "hsn", out); audit(db, a.handle, "gst.codes", f"{len(out)} codes ({why_})"); db.commit(); return {"count": len(out)}

# 14: e-invoice ready pack: B2B lines (buyer has a GSTIN) shaped for the IRP upload; LoopVib never calls the IRP
@router.get("/admin/gst/einvoice-pack")
def einvoice_pack(month: str, a: M.User = Depends(READ), db: Session = Depends(get_db)):
    _on(db, a, "eInvoicePack"); s, e = _month(month)
    from .gst import TaxSnapshot as T, settings as G
    seller = G(db); out = []
    for x in db.scalars(select(T).where(T.at >= s, T.at < e, T.test_mode.is_(False), T.buyer_gstin.is_not(None)).order_by(T.at)):
        out.append({"DocDtls": {"Typ": "CRN" if x.gross < 0 else "INV", "No": x.ref[:16]}, "BuyerDtls": {"Gstin": x.buyer_gstin, "Pos": x.place_of_supply},
                    "ValDtls": {"AssVal": x.taxable / 100, "CgstVal": x.cgst / 100, "SgstVal": x.sgst / 100, "IgstVal": x.igst / 100, "TotInvVal": x.gross / 100},
                    "GstRt": x.rate_bps / 100})
    audit(db, a.handle, "gst.einvoice_pack", f"{month}: {len(out)}"); db.commit()
    return {"month": month, "sellerState": seller.get("stateCode"), "count": len(out), "items": out, "note": "Upload through the IRP yourself; check with the CA."}

# 15: GST kept at each sale vs the GST in the books, by month
@router.get("/admin/gst/mismatch")
def mismatch(months: int = Query(6, ge=1, le=24), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    _on(db, a, "gstMismatch")
    import datetime as dt
    from zoneinfo import ZoneInfo
    from .gst import TaxSnapshot as T
    from .journal import JournalEntry as JE, JournalLine as JL, not_handed_over
    now = dt.datetime.now(ZoneInfo("Asia/Kolkata")); out = []
    for i in range(months):
        y, m = now.year, now.month - i
        while m <= 0: m += 12; y -= 1
        k = f"{y}-{m:02d}"; s, e = _month(k)
        sales = db.scalar(select(func.coalesce(func.sum(T.cgst + T.sgst + T.igst), 0)).where(T.at >= s, T.at < e, T.test_mode.is_(False))) or 0
        books = -(db.scalar(select(func.coalesce(func.sum(JL.amount), 0)).join(JE, JE.id == JL.entry_id).where(JL.account == "tax_payable", JE.at >= s, JE.at < e, JE.test_mode.is_(False), not_handed_over())) or 0)
        out.append({"month": k, "sales": int(sales), "books": int(books), "gap": int(sales) - int(books)})
    return {"items": out, "note": "A gap is something to look at with the CA, not an error by itself (ad GST moves at the monthly invoice)."}

# 18: year-end pack: every finance file for one financial year, in one zip
@router.get("/admin/money/year-pack")
def year_pack(fy: int = Query(ge=2024, le=2100), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    _on(db, a, "yearPack")
    from . import pay_more
    s, _ = _month(f"{fy}-04"); _, e = _month(f"{fy + 1}-03"); buf = io.BytesIO(); missing = []
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, fn in pay_more.FILES.items():
            try:
                rows = list(fn(db, s, e)); sb = io.StringIO(); w = csv.writer(sb); [w.writerow(r) for r in rows]; z.writestr(f"{name}.csv", sb.getvalue())
            except Exception as x: missing.append(f"{name}: {type(x).__name__}")
        z.writestr("README.txt", f"LoopVib finance files, FY {fy}-{(fy + 1) % 100:02d}. Check every figure with the CA.\n" + ("Not made: " + "; ".join(missing) if missing else ""))
    audit(db, a.handle, "money.year_pack", f"FY{fy}"); db.commit()
    return Response(buf.getvalue(), media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="loopvib-fy{fy}.zip"', "Cache-Control": "no-store"})

# 19: reverse-charge book: purchases where LoopVib pays the GST itself
@router.get("/admin/gst/rcm")
def get_rcm(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    _on(db, a, "rcmBook"); xs = _kv(db, "rcm", []); return {"items": xs, "gstDue": sum(x["gst"] for x in xs)}

@router.post("/admin/gst/rcm")
def add_rcm(b: dict = Body(...), a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    _on(db, a, "rcmBook"); why_ = _reason(b); amt, rate = b.get("amount"), b.get("rateBps")
    if not isinstance(amt, int) or isinstance(amt, bool) or not 0 < amt <= 10**10 or not isinstance(rate, int) or not 0 <= rate <= 4000: raise HTTPException(422, "Type an amount, and a GST rate from 0 to 40 per cent")
    r = kv_lock(db, NS, "rcm", []); xs = list(r.value or [])
    x = {"id": M.nid("rcm"), "supplier": str(b.get("supplier") or "")[:80], "amount": amt, "rateBps": rate, "gst": amt * rate // 10_000, "at": M.now_ms(), "by": a.handle, "why": why_}
    r.value = [x, *xs][:2000]; audit(db, a.handle, "gst.rcm", f"{x['id']} {amt}"); db.commit(); return x

# 20: CGST+SGST or IGST, and why
@router.get("/gst/split")
def supply_split(buyerState: str = Query(max_length=30), amount: int = Query(ge=1, le=10**10), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "supplySplit")
    from .gst import STATE_BY_NAME, settings as G, split_inclusive
    from .tax_rules import rate_for
    g = G(db); home = g.get("stateCode"); pos = STATE_BY_NAME.get(buyerState.upper(), buyerState if buyerState in STATE_BY_NAME.values() else None)
    if not pos: raise HTTPException(422, "Unknown state")
    rate = rate_for(db, "service")
    if rate is None: raise HTTPException(409, "No GST rate is set yet")
    taxable, tax = split_inclusive(amount, rate)
    same = pos == home
    return {"placeOfSupply": pos, "taxable": taxable, **({"cgst": tax // 2, "sgst": tax - tax // 2} if same else {"igst": tax}),
            "why": "Buyer is in the same state as LoopVib: CGST + SGST" if same else "Buyer is in another state: IGST"}

# 21: dated rate changes, set ahead; tax_rules.rate_for reads the one in force
@router.get("/admin/gst/schedule")
def get_schedule(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    _on(db, a, "taxSchedule"); return {"items": _kv(db, "taxsched", [])}

@router.put("/admin/gst/schedule")
def put_schedule(b: dict = Body(...), a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    _on(db, a, "taxSchedule"); why_ = _reason(b); xs = b.get("items")
    if not isinstance(xs, list) or len(xs) > 200: raise HTTPException(422, "items is a list")
    out = []
    for x in xs:
        if not isinstance(x, dict) or not isinstance(x.get("from"), int) or not isinstance(x.get("rateBps"), int) or not 0 <= x["rateBps"] <= 4000 or not str(x.get("category") or ""):
            raise HTTPException(422, "Each line needs a kind of payment, a GST rate from 0 to 40 per cent and a date")
        out.append({"category": str(x["category"])[:30], "rateBps": x["rateBps"], "from": x["from"]})
    _put(db, "taxsched", sorted(out, key=lambda x: x["from"])); audit(db, a.handle, "gst.schedule", f"{len(out)} ({why_})"); db.commit(); return {"items": out}

def scheduled_rate(db: Session, category: str | None) -> int | None:
    """The newest scheduled rate already in force for this category, else None. Asked by tax_rules.rate_for."""
    if not category: return None
    from .realtime import feature
    if feature(db, None, "taxSchedule") is not True: return None
    now = M.now_ms(); xs = [x for x in _kv(db, "taxsched", []) if x["category"] == category and x["from"] <= now]
    return xs[-1]["rateBps"] if xs else None


# ================================================================ FINANCE
def _sum_lines(db: Session, account: str, s: int, e: int) -> int:
    from .journal import JournalEntry as JE, JournalLine as JL
    return int(db.scalar(select(func.coalesce(func.sum(JL.amount), 0)).join(JE, JE.id == JL.entry_id).where(JL.account == account, JE.at >= s, JE.at < e, JE.test_mode.is_(False))) or 0)

# 23: the next 30 days: what is owed out (payouts asked for) and what the gateways still hold
@router.get("/admin/finance/forecast")
def forecast(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    _on(db, a, "cashForecast")
    from .journal import balances
    b = balances(db); out_ = int(db.scalar(select(func.coalesce(func.sum(M.Payout.amount_paise), 0)).where(M.Payout.status.in_(("pending_review", "approved", "processing")))) or 0)
    bank, held = int(b.get("bank", 0)), int(b.get("gateway_clearing", 0))
    return {"bank": bank, "comingIn": held, "goingOut": out_, "after": bank + held - out_, "low": bank + held - out_ < 0,
            "note": "From the books and open payouts; the days until a payment company pays out are set by the admin."}

# 24: budget vs actual per expense head
@router.get("/admin/finance/budgets")
def budgets(month: str, a: M.User = Depends(READ), db: Session = Depends(get_db)):
    _on(db, a, "budgetActual"); s, e = _month(month); bs = _kv(db, "budgets", {})
    return {"month": month, "items": [{"account": k, "budget": v, "actual": _sum_lines(db, k, s, e), "over90": _sum_lines(db, k, s, e) >= v * 0.9} for k, v in bs.items()]}

@router.put("/admin/finance/budgets")
def put_budgets(b: dict = Body(...), a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    _on(db, a, "budgetActual"); why_ = _reason(b); bs = b.get("budgets")
    if not isinstance(bs, dict) or any(not isinstance(v, int) or isinstance(v, bool) or v < 0 for v in bs.values()): raise HTTPException(422, "budgets is {account: paise}")
    _put(db, "budgets", {str(k)[:40]: v for k, v in list(bs.items())[:50]}); audit(db, a.handle, "finance.budgets", f"{len(bs)} ({why_})"); db.commit(); return {"budgets": bs}

# 25 + 26: supplier bills; above the admin band a second person approves
@router.get("/admin/finance/vendor-bills")
def vendor_bills(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    _on(db, a, "vendorBills"); return {"items": _kv(db, "vbills", []), "band": _kv(db, "vband", {"secondAbove": 1_000_000})}

@router.post("/admin/finance/vendor-bills")
def add_vendor_bill(b: dict = Body(...), a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    _on(db, a, "vendorBills"); amt = b.get("amount")
    if not isinstance(amt, int) or isinstance(amt, bool) or not 0 < amt <= 10**10: raise HTTPException(422, "amount in paise")
    r = kv_lock(db, NS, "vbills", []); x = {"id": M.nid("vb"), "supplier": str(b.get("supplier") or "")[:80], "amount": amt, "billNo": str(b.get("billNo") or "")[:40],
         "photo": str(b.get("photo") or "")[:300], "status": "waiting", "by": a.id, "at": M.now_ms(), "payRef": None}
    r.value = [x, *(r.value or [])][:5000]; audit(db, a.handle, "finance.vendor_bill", f"{x['id']} {amt}"); db.commit(); return x

@router.post("/admin/finance/vendor-bills/{bid}/approve")
def approve_vendor_bill(bid: str, b: dict = Body(default={}), a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    _on(db, a, "vendorBills"); band = _kv(db, "vband", {"secondAbove": 1_000_000})["secondAbove"]
    import copy; r = kv_lock(db, NS, "vbills", []); xs = copy.deepcopy(r.value or []); x = next((y for y in xs if y["id"] == bid), None)
    if not x or x["status"] not in ("waiting", "first_ok"): raise HTTPException(404, "No bill waiting")
    if x["by"] == a.id: raise HTTPException(403, "Someone else approves a bill you added")
    if x["amount"] > band and x["status"] == "waiting": x["status"] = "first_ok"; x["firstBy"] = a.id
    elif x.get("firstBy") == a.id: raise HTTPException(403, "A second person approves this one")
    else: x["status"] = "approved"
    x["payRef"] = str(b.get("payRef") or x.get("payRef") or "")[:60] or None
    r.value = xs; audit(db, a.handle, "finance.vendor_bill_ok", f"{bid} {x['status']}"); db.commit(); return x

# 27 + 28: per gateway: what it took, what it has paid to the bank, its fees by month
def _by_gateway(db: Session, s: int, e: int) -> dict:
    from .journal import JournalEntry as JE, JournalLine as JL
    out: dict[str, dict] = {}
    for p, n in db.execute(select(M.Order.provider, func.coalesce(func.sum(M.Order.amount), 0)).where(M.Order.status == "paid", M.Order.test_mode.is_(False), M.Order.provider.not_in(("credits", "parts")), M.Order.paid_at >= s, M.Order.paid_at < e).group_by(M.Order.provider)):      # live money only, as the payouts it is held against
        out.setdefault(p, {"taken": 0, "settled": 0, "fees": 0})["taken"] = int(n)
    for je in db.scalars(select(JE).where(JE.kind == "settlement", JE.at >= s, JE.at < e, JE.test_mode.is_(False))):
        p = (je.memo or "").split(" ")[0]; x = out.setdefault(p, {"taken": 0, "settled": 0, "fees": 0})
        for l in db.scalars(select(JL).where(JL.entry_id == je.id)):
            if l.account == "gateway_clearing": x["settled"] += -l.amount
            elif l.account == "gateway_fees": x["fees"] += l.amount
    if (own := out.get("upi_direct")): own["settled"] = own["taken"]      # our own UPI ID: the money was in our bank at once (journal.till), nothing waits
    return out

@router.get("/admin/finance/settlements")
def settle_tracker(days: int = Query(30, ge=1, le=366), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    _on(db, a, "settleTracker"); now = M.now_ms(); g = _by_gateway(db, now - days * DAY, now)
    from . import money_limits
    return {"items": [{"gateway": k, **v, "waiting": v["taken"] - v["settled"], "settleDays": money_limits.get(db, f"settleDays_{k}") if f"settleDays_{k}" in money_limits.DEFAULTS else 0} for k, v in g.items()]}

@router.get("/admin/finance/fees")
def fee_explorer(month: str, a: M.User = Depends(READ), db: Session = Depends(get_db)):
    _on(db, a, "feeExplorer"); s, e = _month(month); g = _by_gateway(db, s, e)
    return {"month": month, "items": [{"gateway": k, "fees": v["fees"], "settled": v["settled"], "pct": round(v["fees"] * 100 / v["settled"], 2) if v["settled"] else None} for k, v in g.items()]}

# 29: a seller's own month: sales, refunds, payouts (reads what exists; nothing new is stored)
@router.get("/me/wallet/statement/seller")
def seller_statement(month: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "sellerStatement"); s, e = _month(month)
    from .gst import TaxSnapshot as T
    sales = int(db.scalar(select(func.coalesce(func.sum(T.gross), 0)).where(T.party_id == u.id, T.test_mode.is_(False), T.at >= s, T.at < e, T.gross > 0)) or 0)
    back = -int(db.scalar(select(func.coalesce(func.sum(T.gross), 0)).where(T.party_id == u.id, T.test_mode.is_(False), T.at >= s, T.at < e, T.gross < 0)) or 0)
    paid = int(db.scalar(select(func.coalesce(func.sum(M.Payout.amount_paise), 0)).where(M.Payout.creator_id == u.id, M.Payout.at >= s, M.Payout.at < e, M.Payout.status == "paid")) or 0)
    return {"month": month, "sales": sales, "refunds": back, "paidOut": paid}

# 30: what refunds cost, by reason
@router.get("/admin/finance/refund-cost")
def refund_cost(days: int = Query(90, ge=1, le=366), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    _on(db, a, "refundCost")
    from .models_recon import Refund as R
    rows = db.execute(select(R.reason, M.Order.kind, func.count(), func.coalesce(func.sum(R.amount), 0)).join(M.Order, M.Order.id == R.order_id)
                      .where(R.at >= M.now_ms() - days * DAY, R.status.in_(("processed", "done", "refunded")), M.Order.status != "voided").group_by(R.reason, M.Order.kind)).all()
    return {"items": sorted(({"reason": r or "", "kind": k, "count": n, "amount": int(s)} for r, k, n, s in rows), key=lambda x: -x["amount"])}

# 33: one finance health number from open work
@router.get("/admin/finance/health")
def finance_health(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    _on(db, a, "financeScore")
    still = lambda ns, st: db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == ns, M.KV.value["state"].as_string() == st)) or 0      # noqa: E731  only what waits for an answer: a finished one is no open work
    utr, probs = still("utr_check", "waiting"), still("pay_problem", "open")
    stuck = db.scalar(select(func.count()).select_from(M.Payout).where(M.Payout.status.in_(("pending_review", "approved", "processing")), M.Payout.at < M.now_ms() - 7 * DAY)) or 0
    fixes = [x for x in (("UPI payments to check", utr), ("Payment problems open", probs), ("Payouts waiting over 7 days", stuck)) if x[1]]
    return {"score": max(0, 100 - 2 * utr - 3 * probs - 5 * stuck), "fixes": [{"what": w, "count": n} for w, n in fixes]}


# ================================================================ WALLET (the person's own money view; nothing is held or moved)
# 34: goals: a label and a target; the person marks what they put aside (no money moves)
@router.get("/me/wallet/goals")
def goals(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "walletGoals"); v = _kv(db, f"goals:{u.id}", []); return {"items": v.get("items", []) if isinstance(v, dict) else v}

@router.put("/me/wallet/goals")
def put_goals(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "walletGoals"); xs = b.get("items")
    if not isinstance(xs, list) or len(xs) > 20: raise HTTPException(422, "items is a list (at most 20)")
    out = [{"name": str(x.get("name") or "")[:40], "target": _int(x.get("target"), 10**12, "Type the amount in numbers"), "saved": _int(x.get("saved"), 10**12, "Type the amount in numbers")} for x in xs if isinstance(x, dict)]
    _put(db, f"goals:{u.id}", {"items": out}); db.commit(); return {"items": out}

FAMILY_MOST = 20
# 35: a parent sees a teen's spends only after the teen says yes (and can take it back)
@router.post("/me/wallet/family/share")
def family_share(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "familySpends"); to = db.scalar(select(M.User).where(M.User.handle == "@" + str(b.get("handle") or "").strip().lstrip("@").lower()))
    from .leaving import blocked_between
    on = b.get("on", True) is True      # anything else stops it: stopping always works, also with somebody blocked or gone
    if not to or to.id == u.id or (on and blocked_between(db, u.id, to.id)): raise HTTPException(404, "No such person")
    r = kv_lock(db, NS, f"famshare:{to.id}", []); v = [x for x in (r.value or []) if x != u.id]
    if on:
        if len(v) >= FAMILY_MOST: raise HTTPException(409, "This person already sees the spending of the most people we allow")      # said, not dropped silently
        v.append(u.id)
    r.value = v; audit(db, u.handle, "money.family_share", f"{to.handle} {on}"); db.commit(); return {"shared": on}

def _shares(db: Session, uid: str):
    """The lists of others that this person is on."""
    return [r for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith("famshare:", autoescape=True), cast(M.KV.value, String).contains(f'"{uid}"', autoescape=True)).order_by(M.KV.key))]

def erase(db: Session, uid: str) -> None:
    """The account goes: off every list of others (the person's own rows go with erase_extra.BY_PERSON)."""
    for x in _shares(db, uid): r = kv_lock(db, NS, x.key, []); r.value = [i for i in (r.value or []) if i != uid]

@router.get("/me/wallet/family")
def family(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "familySpends"); since = M.now_ms() - 30 * DAY; out = []
    from .leaving import blocked_between
    for uid in _kv(db, f"famshare:{u.id}", []):
        p = db.get(M.User, uid)
        if not p or blocked_between(db, u.id, uid): continue
        out.append({"handle": p.handle, "spent30d": sum(_spent(db, uid, since).values())})
    mine = [db.get(M.User, x.key.split(":", 1)[1]) for x in _shares(db, u.id)]
    return {"items": out, "sharedWith": [p.handle for p in mine if p]}      # whom this person shows their own total, to stop it

# 36: the person's own daily / weekly limit; create_order refuses above it
@router.get("/me/wallet/limit")
def get_limit(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "selfSpendLimit"); v = _kv(db, f"limit:{u.id}", {}); return {**v, **_used(db, u.id)}

@router.put("/me/wallet/limit")
def put_limit(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "selfSpendLimit"); v = {}
    for k in ("day", "week"):
        x = b.get(k)
        if x is not None and (not isinstance(x, int) or isinstance(x, bool) or not 0 < x <= 10**10): raise HTTPException(422, f"{k} in paise or null")
        if x: v[k] = x
    old = _kv(db, f"limit:{u.id}", {})
    if any(v.get(k, 10**12) > old.get(k, 10**12) for k in ("day", "week")) and old.get("at", 0) > M.now_ms() - DAY:
        raise HTTPException(409, "A higher limit can be set 24 hours after the last change")     # a cooling-off when raising it
    _put(db, f"limit:{u.id}", {**v, "at": M.now_ms()}); db.commit(); return v

def _used(db: Session, uid: str) -> dict:
    now = M.now_ms(); return {k: sum(_spent(db, uid, now - n * DAY, test=True).values()) for k, n in (("usedDay", 1), ("usedWeek", 7))}

def check_self(db: Session, u: M.User | None, amount: int) -> None:
    """Called by routes_money.create_order: the person's own freeze (39) and limit (36)."""
    if u is None: return
    from .realtime import feature
    if feature(db, u, "walletFreeze") is True and _kv(db, f"freeze:{u.id}", {}).get("on"): raise HTTPException(423, "You froze payments on this account. Unfreeze them in Money settings.")
    if feature(db, u, "selfSpendLimit") is not True: return
    v = _kv(db, f"limit:{u.id}", {})
    if not v: return
    used = _used(db, u.id)
    if v.get("day") and used["usedDay"] + amount > v["day"]: raise HTTPException(409, "This goes over the daily limit you set")
    if v.get("week") and used["usedWeek"] + amount > v["week"]: raise HTTPException(409, "This goes over the weekly limit you set")

# 37: cashback the person got, read from paid-back shop money and staff credit grants
@router.get("/me/wallet/cashback")
def cashback(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "cashbackList")
    from .models_recon import Refund as R
    rows = db.execute(select(R.amount, R.reason, R.at, M.Order.kind).join(M.Order, M.Order.id == R.order_id).where(M.Order.user_id == u.id, R.status == "processed").order_by(R.at.desc()).limit(50)).all()      # money that came back, not money that was asked for
    return {"items": [{"amount": a_, "why": r or "", "at": t, "kind": k} for a_, r, t, k in rows]}

# 39: freeze my own payments (lost phone); unfreezing is audited
@router.put("/me/wallet/freeze")
def freeze(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "walletFreeze"); on_ = b.get("on") is True
    _put(db, f"freeze:{u.id}", {"on": on_, "at": M.now_ms()}); audit(db, u.handle, "money.freeze", str(on_)); db.commit(); return {"on": on_}

@router.get("/me/wallet/freeze")
def get_freeze(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "walletFreeze"); return {"on": bool(_kv(db, f"freeze:{u.id}", {}).get("on"))}

# 40 + 42: my month: every paid order, by category, as JSON or CSV
GROUPS = {"shop": "Shop", "lift": "Lift", "ad": "Ads", "plan": "Plans", "sub": "Plans", "credit": "Credits", "tip": "Tips", "gift": "Gifts"}
def _group(kind: str) -> str: return next((v for k, v in GROUPS.items() if kind.startswith(k)), "Other")

@router.get("/me/wallet/statement")
def statement(month: str, fmt: str = Query("json", pattern="^(json|csv|xlsx|pdf)$"), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What this person paid in a month and what of it came back, a part refund too. A test payment and one paid with service credits are shown and not counted. The day is the day it was paid, as on Transactions."""
    from .models_recon import Refund as RF
    _on(db, u, "moneyStatement"); s, e = _month(month)
    day = func.coalesce(M.Order.paid_at, M.Order.at); os = list(db.scalars(select(M.Order).where(M.Order.user_id == u.id, M.Order.status.in_(("paid", "refunded")), M.Order.provider != "parts", day >= s, day < e).order_by(day, M.Order.id)))
    done = {i: int(n) for i, n in db.execute(select(RF.order_id, func.sum(RF.amount)).where(RF.order_id.in_([o.id for o in os] or [""]), RF.status == "processed").group_by(RF.order_id))}
    back = {o.id: o.amount if o.status == "refunded" else min(o.amount, done.get(o.id, 0)) for o in os}
    paid, gone = (sum(f(o) for o in os if not o.test_mode and o.provider != "credits") for f in (lambda o: o.amount, lambda o: back[o.id]))
    if fmt != "json":
        from .money_book import as_file
        from .pay_more import _when
        said = lambda o: "Given back" if back[o.id] >= o.amount else "Part given back" if back[o.id] else "Paid"      # noqa: E731
        return as_file({"title": f"Payments of {u.name or u.handle}, {month}", "header": ["When (IST)", "What", "State", "Paid (₹)", "Given back (₹)", "Payment"],
                        "rows": [[_when(o.paid_at or o.at), _group(o.kind) + (" (with service credits, not counted)" if o.provider == "credits" else " (test, not counted)" if o.test_mode else ""), said(o), _rs(o.amount), _rs(back[o.id]), o.id] for o in os],
                        "total": ["Total", "", "", _rs(paid), _rs(gone), ""], "below": [f"Paid and kept: ₹{_rs(paid - gone)}", "This is a list of your payments, not a tax invoice. Each payment has its own receipt."]}, f"loopvib-{month}", fmt)
    return {"month": month, "items": [{"id": o.id, "at": o.paid_at or o.at, "credits": o.provider == "credits", "group": _group(o.kind), "status": o.status, "amount": o.amount, "back": back[o.id], "test": bool(o.test_mode)} for o in os], "paid": paid, "back": gone, "total": paid - gone}

@router.get("/me/wallet/categories")
def categories(month: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "spendCategories"); s, e = _month(month); out: dict[str, int] = {}
    for k, n in _spent(db, u.id, s, e).items():
        if n: out[_group(k)] = out.get(_group(k), 0) + n
    return {"month": month, "items": [{"group": g, "amount": n} for g, n in sorted(out.items(), key=lambda x: -x[1])]}


def raji_money(db: Session, u: M.User) -> dict:
    """Read-only, for RAJI 1.0 (vl10): what is on for this person and their own numbers. Never pays, never switches anything on."""
    from .realtime import feature
    out = {}
    if feature(db, u, "payReminder") is True: out["unpaid"] = len(unpaid(u, db)["items"])
    if feature(db, u, "selfSpendLimit") is True: out["limit"] = get_limit(u, db)
    if feature(db, u, "walletFreeze") is True: out["frozen"] = bool(_kv(db, f"freeze:{u.id}", {}).get("on"))
    return out
