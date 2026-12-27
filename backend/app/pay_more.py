"""The rest of the owner's payment plan (PAYMENTS_GAPS_16DEC.md, "Build next"): staff pages only, nothing here moves money.
  GET  /admin/money/events?gateway=&result=    the last signed and refused messages of each payment gateway: never their contents
  GET  /admin/money/files/{what}?format=      refunds, disputes, journal, trial-balance, credits, service-credits, ad-wallet for a time
  GET  /admin/money/close-month/{YYYY-MM}      the month's figures, its open days, and what changed since it was closed
  POST /admin/money/close-month/{YYYY-MM}      closes it (features.financeClose): every day first, or a written note; POST …/reopen {reason}
  POST /admin/money/bank-check {rows}          the bank's statement against the settlements in the books; nothing is kept but the count in the action log (payMatch: also what nobody can explain)
  GET  /admin/money/expected                   money paid by people and not due from each gateway yet, by the bank day it should come (days set by the admin)
The books never take an entry with an old date (journal.post stamps now), so a closed month's entries can't change; a correction is a new entry today."""
import csv, datetime as dt, io, logging, threading, time
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased
from . import models as M
from .db import get_db
from .finance_close import CloseIn, NS as DAYS, ReopenIn, _on, _today, figures
from .perms import perm
from .security import audit

FIN = perm("finance"); READ = perm("finance.read")
router = APIRouter(tags=["finance"]); log = logging.getLogger("vibeloop.payevents")
GATEWAYS = ("razorpay", "cashfree", "phonepe", "paytm", "payu"); EVENTS = "payevents"; KEEP = 150; ROWS = 50_000
FN = {"_wh_razorpay": "razorpay", "_wh_cashfree": "cashfree", "_phonepe": "phonepe"}
_last: dict[str, float] = {}; _missed: dict[str, int] = {}; _lock = threading.Lock()


# ---------- what each gateway sent ----------
def gateway_of(fn: str, args: tuple) -> str | None: return FN.get(fn) or (args[0] if fn == "_form" and args and args[0] in ("paytm", "payu") else None)

def keep(gw: str, result: str, why: str = "", order: str | None = None) -> None:
    """One line about a message: when, what became of it, its order. In its own session and never in the way of the payment. Refused ones can be sent
    by anybody, so at most one line in ten seconds is written for them; the rest are only counted."""
    from .db import SessionLocal
    from .kvutil import kv_lock
    n = 1
    if result == "refused":
        with _lock:
            if time.monotonic() - _last.get(gw, -99) < 10: _missed[gw] = _missed.get(gw, 0) + 1; return
            _last[gw] = time.monotonic(); n += _missed.pop(gw, 0)
    try:
        with SessionLocal() as db:
            r = kv_lock(db, EVENTS, gw); v = dict(r.value or {}); now = M.now_ms()
            v["rows"] = [{"at": now, "result": result, "why": why[:160], "order": order, "n": n}, *v.get("rows", [])][:KEEP]
            v["count"] = {**v.get("count", {}), result: v.get("count", {}).get(result, 0) + n}; v[f"{result}At"] = now
            r.value = v; db.commit()
    except Exception: log.exception("a payment message of %s wasn't listed", gw)

def how(gw: str, raw) -> dict:
    """From a message whose signature was right: the way that was used and, when it failed, the gateway's own reason. Only these two; nothing about the card or the person."""
    import json
    from urllib.parse import parse_qsl
    try: ev = dict(parse_qsl(raw.decode())) if gw in ("paytm", "payu") else json.loads(raw)
    except (ValueError, AttributeError): return {}
    g = lambda *ks: next((str(x)[:120] for x in ks if x), "")  # noqa: E731
    dig = lambda d, *ks: dig(d.get(ks[0]), *ks[1:]) if ks and isinstance(d, dict) else (d if not ks else None)  # noqa: E731
    if gw == "razorpay": p = dig(ev, "payload", "payment", "entity") or {}; way, why = g(p.get("method")), g(p.get("error_description")); oid = dig(p, "notes", "orderId")
    elif gw == "cashfree": p = dig(ev, "data", "payment") or {}; way, why = g(p.get("payment_group")), g(dig(ev, "data", "error_details", "error_description")); oid = dig(ev, "data", "order", "order_tags", "link_id")
    elif gw == "phonepe": p = dig(ev, "payload") or {}; d = (p.get("paymentDetails") or [{}])[0]; way, why = g(dig(d, "paymentMode")), g(p.get("errorCode"), dig(d, "errorCode")); oid = p.get("merchantOrderId")
    elif gw == "paytm": way, why = g(ev.get("PAYMENTMODE")), g(ev.get("RESPMSG")) if ev.get("STATUS") == "TXN_FAILURE" else ""; oid = ev.get("ORDERID")
    else: way, why = g(ev.get("mode")), g(ev.get("error_Message"), ev.get("field9")) if str(ev.get("status")).lower() == "failure" else ""; oid = ev.get("txnid")
    return {k: v for k, v in (("way", way.lower().replace("_", " ")), ("why", why)) if v} | ({"order": oid} if isinstance(oid, str) else {})

def note_how(gw: str, args: tuple, out: dict) -> None:
    raw = args[1] if args and args[0] in ("paytm", "payu") else args[0] if args else None
    try: h = how(gw, raw) if isinstance(raw, bytes) else {}
    except Exception: log.exception("a message of %s has another shape", gw); return      # never in the way of the payment
    oid = out.get("order") or h.pop("order", None); h.pop("order", None)
    if not oid or not h: return
    from .db import SessionLocal
    try:
        with SessionLocal() as db:
            if (o := db.get(M.Order, oid[:40])) and o.provider == gw: db.merge(M.KV(ns="payhow", key=o.id, value=h)); db.commit()
    except Exception: log.exception("how %s was paid wasn't kept", oid)

def told(fn: str, args: tuple, out=None, err: Exception | None = None) -> None:
    """After a webhook was handled (routes_money._in_thread)."""
    if not (gw := gateway_of(fn, args)): return
    if err is None:
        o = out or {}; note_how(gw, args, o); keep(gw, "repeat" if o.get("duplicate") else "received", f"ignored: {o['ignored']}" if o.get("ignored") else "refund" if "refund" in o else "dispute" if "dispute" in o else str(o.get("status") or "no order of ours"), o.get("order"))
    elif isinstance(err, HTTPException): keep(gw, "later" if err.status_code == 503 else "refused", str(err.detail))
    else: keep(gw, "failed", type(err).__name__)

@router.get("/admin/money/events")
def events(gateway: str | None = Query(default=None, max_length=12), result: str | None = Query(default=None, max_length=10), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    last = dict(db.execute(select(M.Order.provider, func.max(M.Order.paid_at)).where(M.Order.provider.in_(GATEWAYS), M.Order.paid_at.is_not(None), ~func.coalesce(M.Order.note, "").startswith("demo")).group_by(M.Order.provider)).all())
    kept = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == EVENTS))}
    rows = [{"gateway": g, **x} for g, v in kept.items() for x in v.get("rows", []) if (not gateway or g == gateway) and (not result or x["result"] == result)]
    return {"gateways": [{"name": g, "lastPaid": last.get(g), "lastMessage": kept.get(g, {}).get("receivedAt"), "lastRefused": kept.get(g, {}).get("refusedAt"), "count": kept.get(g, {}).get("count", {})} for g in GATEWAYS],
            "rows": sorted(rows, key=lambda x: -x["at"])[:300]}


# ---------- files ----------
def _when(ms) -> str: return dt.datetime.fromtimestamp(ms / 1000, ZoneInfo("Asia/Kolkata")).strftime("%Y-%m-%d %H:%M") if ms else ""
def _rs(n) -> str: return f"{int(n or 0) / 100:.2f}"

def _refunds(db, s, e):
    from .models_recon import Refund as R
    yield ["time", "refund", "order", "gateway", "amount", "status", "reason", "asked by", "done by", "done"]
    for r, p in db.execute(select(R, M.Order.provider).outerjoin(M.Order, M.Order.id == R.order_id).where(R.at >= s, R.at < e).order_by(R.at, R.id).limit(ROWS + 1)): yield [_when(r.at), r.id, r.order_id, p, _rs(r.amount), r.status, r.reason, r.requested_by, r.processed_by or "", _when(r.processed_at)]

def _disputes(db, s, e):
    yield ["time", "dispute", "order", "amount", "status", "taken back", "answer by", "reason"]
    for d in sorted((r.value for r in db.scalars(select(M.KV).where(M.KV.ns == "disputes"))), key=lambda d: d["at"]):
        if s <= d["at"] < e: yield [_when(d["at"]), d["id"], d.get("orderId") or "", _rs(d["amount"]), d["status"], _rs(d.get("takenBack")), _when(d.get("dueAt")), d["reason"]]

def _journal(db, s, e):
    from .journal import JournalEntry as E, JournalLine as L
    yield ["time", "entry", "kind", "about", "account", "party", "debit", "credit", "currency", "test", "by", "memo"]
    for x, l in db.execute(select(E, L).join(L, L.entry_id == E.id).where(E.at >= s, E.at < e).order_by(E.at, E.id, L.id).limit(ROWS + 1)): yield [_when(x.at), x.id, x.kind, x.ref, l.account, l.party_id or "", _rs(max(l.amount, 0)), _rs(max(-l.amount, 0)), x.currency, "yes" if x.test_mode else "", x.by, x.memo]

def _trial(db, s, e):
    """Every account at the end of the time asked for, real money only."""
    from .journal import ACCOUNTS, JournalEntry as E, JournalLine as L
    yield ["account", "type", "debit", "credit"]; d = c = 0
    for acc, n in db.execute(select(L.account, func.sum(L.amount)).join(E, E.id == L.entry_id).where(E.at < e, E.test_mode.is_(False)).group_by(L.account).order_by(L.account)):
        n = int(n or 0); d += max(n, 0); c += max(-n, 0); yield [acc, ACCOUNTS.get(acc, ""), _rs(max(n, 0)), _rs(max(-n, 0))]
    yield ["total", "", _rs(d), _rs(c)]

def _credits(db, s, e):
    from .credits import entries
    yield ["time", "person", "points", "reason", "about", "by"]
    for r in entries(db, s, e, ROWS + 1): yield [_when(r.at), r.user_id, r.delta, r.reason, r.ref or "", r.by]

def _service(db, s, e):
    from .service_credits import entries
    yield ["time", "person", "kind", "credits", "reserved", "about", "note", "by"]
    for r in entries(db, s, e, ROWS + 1): yield [_when(r.at), r.user_id, r.kind, r.available, r.reserved, r.ref, r.note, r.by]

def _ads(db, s, e):
    from .models_ads import AdWalletEntry as W
    yield ["time", "advertiser", "kind", "amount", "campaign", "order", "note"]
    for r in db.scalars(select(W).where(W.at >= s, W.at < e).order_by(W.at, W.id).limit(ROWS + 1)): yield [_when(r.at), r.advertiser_id, r.kind, _rs(r.amount), r.campaign_id or "", r.order_id or "", r.note]

def _gstr3b(db, s, e):
    """GSTR-3B 3.1(a) and 3.2 in one file, from the tax kept at each sale (gst.py, never worked out again); credit notes are taken off. Check with the CA before filing."""
    from .gst import TaxSnapshot as T, settings as G
    home = G(db)["stateCode"]; t = {}
    for x in db.scalars(select(T).where(T.at >= s, T.at < e, T.test_mode.is_(False))):
        k = ("3.1(a) outward taxable", x.rate_bps, "", ""); v = t.setdefault(k, [0, 0, 0, 0]); v[0] += x.taxable; v[1] += x.igst; v[2] += x.cgst; v[3] += x.sgst
        if x.place_of_supply != home and not x.buyer_gstin:
            k = ("3.2 to unregistered, other state", x.rate_bps, x.place_of_supply, ""); v = t.setdefault(k, [0, 0, 0, 0]); v[0] += x.taxable; v[1] += x.igst
    yield ["section", "rate %", "place of supply", "", "taxable", "igst", "cgst", "sgst"]
    for k, v in sorted(t.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2])): yield [k[0], f"{k[1] / 100:g}", k[2], k[3], *(_rs(n) for n in v)]

def _tcs_tds(db, s, e):
    """TCS (GST section 52) and TDS (194-O) kept back from each store's part, as worked out when it was settled (shop_pay.settle). Rates: finance's tax rules."""
    from .models_shop import ShopSettlement as SE, ShopStore as ST
    yield ["time", "store", "store name", "part", "sold", "tcs", "tds", "state"]
    for x, n in db.execute(select(SE, ST.name).join(ST, ST.id == SE.store_id).where(SE.at >= s, SE.at < e).order_by(SE.at, SE.id).limit(ROWS + 1)):
        m = x.sums or {}
        if m.get("test"): continue
        if m.get("tcs") or m.get("tds"): yield [_when(x.at), x.store_id, n, x.part_id, _rs(m.get("sold")), _rs(m.get("tcs")), _rs(m.get("tds")), x.state]

def _payout_tax(db, s, e):
    """Tax held back on creators' payouts (payout_tax.py), for whoever files the return. A PAN stays masked here as everywhere: the full one never leaves the server in a file."""
    from . import crypto_store as C
    from .payout_tax import many
    from .payouts import CreatorKyc as K
    yield ["asked", "payout", "creator", "name", "pan", "payout amount", "taxed amount", "rate %", "tax", "sent", "section", "year", "status"]
    rows = db.scalars(select(M.Payout).where(M.Payout.at >= s, M.Payout.at < e).order_by(M.Payout.at, M.Payout.id).limit(ROWS + 1)).all(); t = many(db, [p.id for p in rows])
    who = {k.creator_id: k for k in db.scalars(select(K).where(K.creator_id.in_({p.creator_id for p in rows if p.id in t} or {""})))}
    for p in rows:
        if not (v := t.get(p.id)): continue
        k = who.get(p.creator_id); yield [_when(p.at), p.id, p.creator_id, k.legal_name if k else "", C.mask(C.decrypt(k.pan_enc)) if k else "", _rs(p.amount_paise), _rs(v["base"]), f"{v['bps'] / 100:g}", _rs(v["tax"]), _rs(p.amount_paise - v["tax"]), v.get("section") or "", v.get("fy") or "", p.status]

def _payouts(db, s, e):
    yield ["time", "payout", "creator", "amount", "status", "checked by"]
    for x in db.scalars(select(M.Payout).where(M.Payout.at >= s, M.Payout.at < e).order_by(M.Payout.at, M.Payout.id).limit(ROWS + 1)): yield [_when(x.at), x.id, x.creator_id, _rs(x.amount_paise), x.status, x.reviewed_by or ""]

def _utr(db, s, e):
    yield ["time", "order", "kind", "amount", "utr", "state", "checked by", "note", "paid by", "ID"]
    from .routes_txmon import payers
    rs = [r for r in db.scalars(select(M.KV).where(M.KV.ns == "utr_check")) if s <= ((r.value or {}).get("at") or 0) < e]; who = payers(db, {r.value.get("uid") for r in rs})
    for r in rs:
        v = r.value; p = who.get(v.get("uid"), {}); yield [_when(v["at"]), r.key, v.get("kind", ""), _rs(v.get("amount")), v.get("utr", ""), v.get("state", ""), v.get("by", ""), v.get("note", ""), p.get("payerName", ""), p.get("payerHandle", "")]

def _settlements(db, s, e):
    from .settlements import rows
    yield ["paid out", "company", "its number", "utr", "amount", "fees", "gst on fees", "to our bank", "written down", "by", "taken back"]
    for x in reversed(rows(db, s, e, most=ROWS + 1)): yield [_when(x["paidAt"]), x["company"], x["reference"], x["utr"], _rs(x["amount"]), _rs(x["fees"]), _rs(x["feeTax"]), _rs(x["toBank"]), _when(x["at"]), x["by"], "yes" if x["takenBack"] else ""]

def _coupons(db, s, e):
    """Every code and offer that ran in this time, with what it gave away until now. Plan codes: what was paid with them, from the orders."""
    from .code_desk import STATE, _rows as codes
    from .coupons import NS, note
    ks = [r.key for r in db.scalars(select(M.KV).where(M.KV.ns == NS))]; O = M.Order
    paid = {n: (c, int(t or 0)) for n, c, t in db.execute(select(O.note, func.count(), func.sum(O.amount)).where(O.note.in_([note(k) for k in ks]), O.paid_at.is_not(None), O.paid_at >= s, O.paid_at < e, O.provider != "parts").group_by(O.note))} if ks else {}
    yield ["code or offer", "for", "what it is for", "gives", "made", "used", "most uses", "given away", "budget", "state", "paid with it in this time", "sum of those payments"]
    for r in codes(db):
        if r["at"] >= e: continue
        n, t = paid.get(note(r["code"]), (0, 0)) if r["id"].startswith("plan-") else ("", None)
        yield [r["code"] or r["name"], r["for"], r["text"], r["gives"], _when(r["at"]), r["used"], r["most"] or "no limit", "" if r["given"] is None else _rs(r["given"]), _rs(r["budget"]) if r["budget"] else "no limit", STATE[r["state"]], n, "" if t is None else _rs(t)]

FILES = {"coupons": _coupons, "settlements": _settlements, "refunds": _refunds, "disputes": _disputes, "journal": _journal, "trial-balance": _trial, "credits": _credits, "service-credits": _service, "ad-wallet": _ads, "gstr3b": _gstr3b, "tcs-tds": _tcs_tds, "payout-tax": _payout_tax, "payouts": _payouts, "utr-checks": _utr}

@router.get("/admin/money/files/{what}")
def file(what: str, frm: int = Query(alias="from", ge=0), to: int = Query(ge=0), format: str = Query(default="csv", pattern="^(csv|xlsx)$"), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    from .csv_safe import as_asked, row
    if what not in FILES: raise HTTPException(404, "No such file")
    if not frm < to <= frm + 367 * 86_400_000: raise HTTPException(400, "Choose up to one year")
    rows = list(FILES[what](db, frm, to))
    if len(rows) > ROWS + 1: raise HTTPException(400, "Too many rows. Choose a shorter time")      # never a file with some missing
    buf = io.StringIO(); w = csv.writer(buf)
    for r in rows: w.writerow(row(r))
    audit(db, a.handle, "money.file", f"{what} {_when(frm)} to {_when(to)}: {len(rows) - 1} rows"); db.commit()
    return as_asked(Response(buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{what}.csv"', "Cache-Control": "no-store"}), format)


# ---------- a month ----------
MONTHS = "finmonth"
def _month(m: str) -> list[str]:
    try: first = dt.date.fromisoformat(f"{m}-01")
    except ValueError: raise HTTPException(422, "month is YYYY-MM")
    d, out = first, []
    while d.month == first.month: out.append(d.isoformat()); d += dt.timedelta(days=1)
    return out

KEYS = ("gross", "fees", "refunded", "paidOut")
def _month_json(db: Session, m: str) -> dict:
    ds = _month(m); r = db.get(M.KV, (MONTHS, m)); v = (r.value if r else None) or {}; per = [figures(db, d, book=False) for d in ds if d < _today()]
    now = {k: sum(x[k] for x in per) for k in KEYS}; shut = {x.key for x in db.scalars(select(M.KV).where(M.KV.ns == DAYS, M.KV.key >= ds[0], M.KV.key <= ds[-1])) if x.value.get("closed")}
    return {"month": m, "ended": ds[-1] < _today(), "closed": bool(v.get("closed")), "closedBy": v.get("by"), "closedAt": v.get("at"), "note": v.get("note"), "figures": now, "openDays": [d for d in ds if d not in shut],
            "changedSinceClose": ({k: now[k] - v["figures"][k] for k in KEYS if now[k] != v["figures"][k]} or None) if v.get("closed") else None, "history": v.get("history", [])}

@router.get("/admin/money/close-month/{month}")
def month(month: str, a: M.User = Depends(READ), db: Session = Depends(get_db)): _on(db); return _month_json(db, month)

@router.post("/admin/money/close-month/{month}")
def close_month(month: str, b: CloseIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    _on(db); _month(month); r = kv_lock(db, MONTHS, month); x = _month_json(db, month); note = b.note.strip()
    if not x["ended"]: raise HTTPException(409, "Only a month that has ended can be closed")
    if x["closed"]: raise HTTPException(409, "This month is closed already")
    if x["openDays"] and len(note) < 10: raise HTTPException(409, f"{len(x['openDays'])} days of this month aren't closed. Close them, or write why the month closes anyway (10 letters or more)")
    now = M.now_ms(); r.value = {"closed": True, "by": a.handle, "at": now, "note": note or None, "figures": x["figures"], "history": [*x["history"], {"at": now, "by": a.handle, "what": "closed", "note": note[:200]}]}
    audit(db, a.handle, "finance.close_month", f"{month} open days {len(x['openDays'])}"); db.commit(); return _month_json(db, month)

@router.post("/admin/money/close-month/{month}/reopen")
def reopen_month(month: str, b: ReopenIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    _on(db); _month(month); r = kv_lock(db, MONTHS, month); v = dict(r.value or {})
    if not v.get("closed"): raise HTTPException(409, "This month isn't closed")
    r.value = {**v, "closed": False, "history": [*v["history"], {"at": M.now_ms(), "by": a.handle, "what": "reopened", "note": b.reason.strip()}]}
    audit(db, a.handle, "finance.reopen_month", f"{month}: {b.reason.strip()}"); db.commit(); return _month_json(db, month)


# ---------- the bank's statement ----------
class BankRow(BaseModel): date: dt.date = Field(ge=dt.date(2000, 1, 1), le=dt.date(2199, 12, 31)); amount: int = Field(ge=-100_000_000_000, le=100_000_000_000); text: str = Field(default="", max_length=300)      # paise; below zero: money out (payMatch)
class BankIn(BaseModel): rows: list[BankRow] = Field(min_length=1, max_length=5000)

@router.post("/admin/money/bank-check")
def bank_check(b: BankIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Each settlement booked to the bank, against what the bank shows: the same amount with its reference in the text, else the same amount within four days."""
    from .journal import JournalEntry as E, JournalLine as L
    from . import money_match as MM
    both = MM.on(db)
    if any(r.amount == 0 or (r.amount < 0 and not both) for r in b.rows): raise HTTPException(422, "Write an amount above zero on every line")
    P = aliased(E); day = lambda ms: dt.datetime.fromtimestamp(ms / 1000, ZoneInfo("Asia/Kolkata")).date()  # noqa: E731, P: a corrected entry and its correction were never at the bank
    lo, hi = min(r.date for r in b.rows), max(r.date for r in b.rows)
    if (hi - lo).days > 366: raise HTTPException(400, "At most one year at once")
    s = int(dt.datetime.combine(lo - dt.timedelta(days=4), dt.time(), ZoneInfo("Asia/Kolkata")).timestamp() * 1000); e = int(dt.datetime.combine(hi + dt.timedelta(days=1), dt.time(), ZoneInfo("Asia/Kolkata")).timestamp() * 1000)
    books = [{"ref": x.ref, "amount": int(n), "day": day(x.at), "memo": x.memo} for x, n in db.execute(select(E, func.sum(L.amount)).join(L, L.entry_id == E.id).where(L.account == "bank", L.amount > 0, E.test_mode.is_(False), E.at >= s, E.at < e, E.reverses_id.is_(None), E.id.not_in(select(P.reverses_id).where(P.reverses_id.is_not(None)))).group_by(E.id).order_by(E.at, E.id))]
    own = {k.key: (k.value or {}).get("utr") for k in db.scalars(select(M.KV).where(M.KV.ns == "utr_check", M.KV.key.in_([x["ref"] for x in books])))}; said = {k.key.partition(":")[2]: (k.value or {}).get("utr") for k in db.scalars(select(M.KV).where(M.KV.ns == "settlement"))}
    for x in books: x["ref"] = own.get(x["ref"]) or said.get(x["ref"]) or x["ref"]      # the bank's text shows the UTR: of a payment to our own UPI ID, or of a payment company's payout
    if both: books += [{**x, "day": day(x["at"])} for x in MM.went_out(db, s, e)]
    left = list(b.rows); wait, same = [], 0
    for want in (True, False):      # first those that name the reference
        rest = []
        for x in books:
            hit = next((r for r in left if r.amount == x["amount"] and (x["ref"] and x["ref"].lower() in r.text.lower() if want else abs((r.date - x["day"]).days) <= 4)), None)
            if hit: left.remove(hit); same += 1
            else: rest.append(x)
        books = rest
    if both: books = [x for x in books if x["day"] >= lo]      # the four days before are read only to explain a line; they stay in the list from their own file
    wait = [{k: v for k, v in x.items() if k not in ("at", "who")} | {"day": x["day"].isoformat()} for x in books]
    from .pay_direct import sent
    utr = []      # company UPI payments finance can still complete (pay_direct), also one not found before: a bank line with the same amount and a UTR of the payer's in its text. Only shown; finance still marks each one
    for r in db.scalars(select(M.KV).where(M.KV.ns == "utr_check", M.KV.value["state"].as_string().in_(("waiting", "refused")))):
        v = r.value or {}; hit = next((n for n in sent(v) if any(x.amount == v.get("amount") and n in x.text for x in b.rows)), None)
        if hit: utr.append({"orderId": r.key, "utr": hit, "amount": v["amount"], "state": v["state"]})
    kept = MM.keep_bank(db, a.handle, lo.isoformat(), hi.isoformat(), same, wait, [{"day": r.date.isoformat(), "amount": r.amount, "text": r.text} for r in left]) if both else None
    audit(db, a.handle, "money.bank_check", f"{lo} to {hi}: {same} agree, {len(wait)} not at the bank, {len(left)} not in the books"); db.commit()
    return {"agree": same, "notAtBank": wait[:500], "notInBooks": [{"day": r.date.isoformat(), "amount": r.amount, "text": r.text} for r in left][:500], "from": lo.isoformat(), "to": hi.isoformat(), "utrSeen": utr[:500], **({"kept": kept} if both else {})}


# ---------- the day a gateway should pay out ----------
def bank_day(start: dt.date, days: int) -> dt.date:
    """That many bank days later. Saturdays and Sundays don't count; bank holidays aren't known here, and the page says so."""
    while days > 0:
        start += dt.timedelta(days=1); days -= start.weekday() < 5
    return start

@router.get("/admin/money/expected")
def expected(a: M.User = Depends(READ), db: Session = Depends(get_db)): return coming(db)

def coming(db: Session) -> dict:
    """Live payments whose payout day is today or later, before the gateway's fee. A gateway without its days isn't guessed: it is named in `notSet`.
    late: what the payment companies still hold by our books beyond that, so its day is over. None while the days of one of them aren't set."""
    from .journal import balances
    from .money_limits import get
    days = {g: get(db, f"settleDays_{g}") for g in GATEWAYS}; today = dt.datetime.now(ZoneInfo("Asia/Kolkata")).date(); out: dict = {}; none = {}
    day = func.to_char(func.to_timestamp(M.Order.paid_at / 1000.0).op("AT TIME ZONE")("Asia/Kolkata"), "YYYY-MM-DD")
    for g, d, n, c in db.execute(select(M.Order.provider, day, func.sum(M.Order.amount), func.count()).where(M.Order.provider.in_(GATEWAYS), M.Order.test_mode.is_(False), M.Order.status.in_(("paid", "refunded")),
                                                                                                     M.Order.paid_at >= M.now_ms() - 60 * 86_400_000).group_by(M.Order.provider, day)):
        if not days[g]: none[g] = none.get(g, 0) + int(n); continue
        due = bank_day(dt.date.fromisoformat(d), days[g])
        if due >= today: x = out.setdefault((due.isoformat(), g), {"day": due.isoformat(), "gateway": g, "amount": 0, "payments": 0}); x["amount"] += int(n); x["payments"] += int(c)
    late = None if none else max(0, balances(db).get("gateway_clearing", 0) - sum(x["amount"] for x in out.values()))
    return {"rows": [out[k] for k in sorted(out)], "days": days, "late": late, "notSet": [{"gateway": g, "amount": n} for g, n in sorted(none.items())]}
