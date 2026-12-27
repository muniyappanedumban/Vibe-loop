"""My payments (EM-17-110/111/113; owner spec 28 Nov §4): the payer's own orders — history, status after checkout,
receipt detail and safe retry.

Read-only over M.Order. Status is whatever the server recorded: an order becomes `paid` only through the verified
provider webhook (routes_money.mark_paid) — never because the app came back from checkout. "Retry" on an unpaid order
re-opens the SAME order's hosted payment link (one order, so a retry can never charge twice); a failed or expired order
is not re-opened, the person starts again from the thing they were buying. Price-book service orders have their own
receipts (/me/service-orders, PR #278); refund requests live in /me/refund-requests (PR #340).
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models as M
from . import order_open, pay_words
from .db import get_db
from .legal_settings import support_email
from .money_limits import link_ttl_ms, pending_ttl_ms
from .ratelimit import ip_limit
from .security import current_user

router = APIRouter()

LABEL = {"shop": "Shop order", "join_fee": "Joining fee", "join_second": "Another account", "cater_fee": "Catering: fee to LoopVib", "edition_fee": "Creator or brand edition", "subscription": "Backstage Pass", "membership": "Membership", "product": "Kiosk purchase", "tip": "Props (tip)", "gift": "Gift",
         "ad_topup": "Ad wallet top-up", "coaching": "Coaching session", "booking": "Booked service", "service": "LoopVib services", "ticket": "Live ticket", "early": "Early access", "apply_fee": "Application fee", "shop_order": "Shop order", "shop_fee": "Shop plan", "lift_fee": "Lift fee", "shop_wallet": "Shop wallet", "shop_banner": "Shop banner",
         "rji": "RAJI plan", "myday": "My Day", "brief": "Partnership", "part": "Part of a payment", "upi_test": "Test of our own UPI ID"}
# Where the person starts again after a failed / expired payment (app route names; the web portal maps ad_topup itself).
RESTART = {"join_fee": "JoinFee", "join_second": "JoinFee", "cater_fee": "StoreHome", "subscription": "BackstagePass", "membership": "CreatorProfile", "product": "CreatorProfile", "tip": "CreatorProfile", "gift": "CreatorProfile", "ad_topup": "BusinessBilling", "coaching": "CreatorProfile", "service": "CashFlow", "ticket": "Live", "booking": "MyMeetings"}
STATE = {"created": "pending", "creating": "pending", "unknown": "pending", "paid": "paid", "failed": "failed", "refunded": "refunded", "voided": "cancelled", "chargeback": "refunded"}      # an app from before `phase` has no word for a payment the bank took back; its money is back with the person


def status_note(db: Session, o: M.Order) -> str | None:
    age = M.now_ms() - o.at; real = not (o.provider_ref or "").startswith("sbx_")
    if o.status not in ("creating", "unknown") and not (o.status == "created" and real and age > pending_ttl_ms(db)): return None
    if o.status != "created" and age < 2 * pending_ttl_ms(db): return "We're still confirming this payment. If money left your account, don't pay again: check here first."
    how = f"Contact {support_email(db)} with {o.id}"
    return (f"We couldn't confirm this payment automatically. {how}. If money left your account, "
            "our team will check it and either complete the order or have it returned.")


def label_of(db: Session, o: M.Order) -> str:
    """A plan is called by its own name ("Monthly plan"), not by the name of the plans page."""
    p = db.get(M.Plan, o.ref_id) if o.kind == "subscription" and o.ref_id else None
    return p.name if p else LABEL.get(o.kind, o.kind.replace("_", " ").title())


def order_json(o: M.Order, db: Session, full: bool = False, back: dict | None = None) -> dict:
    """back: pay_words.given for a whole list, asked once."""
    from .first_release import open_link
    state = STATE.get(o.status, o.status)
    if full:
        from .money_pauses import sees
        back = pay_words.given(db, [o.id]) if sees(db, db.get(M.User, o.user_id), "refunds") else {}
    done, coming = (back or {}).get(o.id, (0, 0)); ph = pay_words.phase(db, o, done)
    if o.status == "created" and ph == "expired": state = "expired"
    restart, params = RESTART.get(o.kind), None      # the app has no page called "Money": Try again led nowhere for plans, tips and gifts
    if restart == "CreatorProfile" and not o.creator_id: restart = "CashFlow"
    if restart == "CreatorProfile": params = {"id": o.creator_id}
    if o.kind == "booking" and (o.ref_id or "").startswith("sbk_"): restart = None      # a store's booking fee: its own page, not the meetings
    if not restart and (page := order_open.see(db, o)): restart, params = page["route"], page["params"] or None      # every other kind starts again on the page of the thing itself
    d = {"id": o.id, "kind": o.kind, "label": label_of(db, o), "amount": o.amount, "currency": o.currency,
         "status": state, "testMode": bool(o.test_mode), "at": o.at, "paidAt": o.paid_at,
         "canRetry": ph == "unpaid" and bool(open_link(o.pay_url)), "restartRoute": restart, "restartParams": params, "phase": ph, "word": pay_words.WORDS[ph][1], "credits": o.provider == "credits"}      # credits: paid with service credits, no bank is in it
    if full:
        w = pay_words.told(o, ph, done)
        d.update({"statusNote": status_note(db, o), "title": w["title"], "say": w["say"], "back": {"done": done, "coming": coming}, "providerRef": o.provider_ref,   # ONE LIST 684: no gateway name in the person's own view
                  "note": o.note or "",
                  # What the payer paid; the creator/platform split is internal and not a tax invoice (GST invoices: ads → /business/invoices).
                  "receipt": {"number": f"RCPT-{o.id.removeprefix('ord_').upper()}", "paidTotal": o.amount, "isTaxInvoice": False} if o.status in ("paid", "refunded") else None,
                  "support": support_email(db), "open": order_open.see(db, o)})
    if o.provider == "upi_direct":      # paid to the company's UPI ID (pay_direct): the link while open, and whether a UTR was sent
        from .pay_accounts import of
        from .pay_direct import NS, intent
        u = db.get(M.KV, (NS, o.id)); d.update({"providerRef": o.provider_ref or ((u.value if u else None) or {}).get("utr")} if full and o.paid_at else {})      # the receipt's reference: the payer's own bank number
        d["direct"] = {**(intent(db, o) if o.status == "created" and of(db, o.id) else {}),
                                                     **({"late": True} if o.status == "expired" else {}), "utr": ((u.value if u else None) or {}).get("state")}
    if o.provider == "parts" or o.kind == "part":      # pay_parts.py: the parts, what is paid and what is open
        from .pay_parts import main_of, view
        m = main_of(db, o) or o; d["parts"] = view(db, m); d["partOf"] = {"id": m.id, "label": label_of(db, m)} if m.id != o.id else None
    d["canCancel"] = o.status == "created" and o.provider != "parts" and ph != "utr"      # money was reported: our team looks first
    return d


@router.get("/me/orders")
def my_orders(status: str | None = Query(default=None, pattern="^(pending|paid|failed|refunded|cancelled|expired)$"),
              before: int | None = None, limit: int = Query(default=30, ge=1, le=100), kind: str | None = Query(default=None, max_length=20),
              u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    q = select(M.Order).where(M.Order.user_id == u.id)
    if before: q = q.where(M.Order.at < before)
    if kind: q = q.where(M.Order.kind == kind)
    from .money_pauses import sees
    many = limit * 3 if status else limit; os_ = db.scalars(q.order_by(M.Order.at.desc()).limit(many)).all(); back = pay_words.given(db, [o.id for o in os_ if o.status == "paid"]) if sees(db, u, "refunds") else {}
    rows = [order_json(o, db, back=back) for o in os_]; last = rows[-1]["at"] if len(rows) == many else None
    if status: rows = [r for r in rows if r["status"] == status]; last = rows[limit - 1]["at"] if len(rows) >= limit else last; rows = rows[:limit]      # few of this kind among them: go on after the last one looked at
    return {"orders": rows, "next": last}


def own(db: Session, u: M.User, oid: str) -> M.Order:
    o = db.get(M.Order, oid)
    if not o or o.user_id != u.id: raise HTTPException(404, "Payment not found")  # same answer for someone else's order
    return o


@router.get("/me/orders/{oid}")
def my_order(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return order_json(own(db, u, oid), db, full=True)


CHECK_GAP_MS = 10_000

@router.post("/me/orders/{oid}/check")
def check_again(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """"Check again": asks the gateway (at most once every 10 s per order, and only where pay_orders.may_ask allows); otherwise the stored status."""
    from . import pay_orders as PO
    from .kvutil import kv_lock
    o = own(db, u, oid)
    if o.status in PO.OPEN and PO.may_ask(db, o):
        k = kv_lock(db, "paycheck", o.id); now = M.now_ms()
        if now - (k.value or {}).get("at", 0) >= CHECK_GAP_MS:
            k.value = {**(k.value or {}), "at": now}; db.commit(); o, _ = PO.check(db, oid, u.handle)
    k = db.get(M.KV, ("paycheck", oid), populate_existing=True); at = k.value.get("at") if k else None
    db.commit(); return {**order_json(own(db, u, oid), db, full=True), "checkedAt": at}


@router.post("/me/orders/{oid}/retry")
def retry(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Re-open the same order's checkout. Never creates a second order or charge."""
    from .first_release import payments_closed; payments_closed()
    o = own(db, u, oid); d = order_json(o, db)
    if d["status"] == "paid": raise HTTPException(409, "Already paid — nothing to retry")
    from . import money_limits, money_pauses; money_pauses.check_order(db, o.kind, o.note)
    if not d["canRetry"]: raise HTTPException(409, "This payment can't be reopened. Start again from where you were buying.")
    from .kvutil import kv_lock
    if most := money_limits.times(db, o.kind)["tries"]:      # staff's limit for this kind; the same order each time, so it can never charge twice
        k = kv_lock(db, "paycheck", o.id); n = (k.value or {}).get("tries", 0)
        if n >= most: raise HTTPException(409, "You opened this payment too often. Start again from where you were buying. If money left your account, write to us in Help")
        k.value = {**(k.value or {}), "tries": n + 1}; db.commit()
    return {"orderId": o.id, "payUrl": o.pay_url, "testMode": bool(o.test_mode)}


# ---------------------------------------------------------------- R67 part 3: the payer's own receipts, tax invoices and credit notes (vibeloop5)
# Built only from verified records: an order the provider confirmed (paid / refunded), its GST snapshot taken when the sale was booked
# (journal._gst, ref "sale:<order>"), and the credit notes taken when a refund was COMPLETED (ref "refund:<refund>"). Nothing is
# recomputed with today's rates, nothing is editable, and a test-mode order is never shown as a tax invoice.
def _doc(db: Session, o: M.Order, full: bool, taxed: set | None = None) -> dict:
    from .gst import TaxSnapshot
    from . import models_recon as RR
    snap = db.scalar(select(TaxSnapshot).where(TaxSnapshot.ref == f"sale:{o.id}")) if taxed is None else None
    tax_inv = (bool(snap) if taxed is None else f"sale:{o.id}" in taxed) and not o.test_mode
    d = {"id": f"RCPT-{o.id.removeprefix('ord_').upper()}", "orderId": o.id, "kind": o.kind, "label": label_of(db, o), "amount": o.amount,
         "currency": o.currency, "paidAt": o.paid_at, "status": STATE.get(o.status, o.status), "taxDetails": tax_inv,
         # Not a GST tax invoice yet (vibeloop2 read): GST needs a consecutive per-financial-year serial taken when the sale is booked. Until
         # that series exists (and the CA confirms it), this is a receipt with tax details, never called a tax invoice and never given an INV- number.
         "taxInvoice": False, "document": "Receipt with tax details" if tax_inv else "Receipt", "testMode": bool(o.test_mode)}
    from .gst_series import number_for
    no = number_for(db, f"sale:{o.id}") if tax_inv else None
    if no and not (snap.rate_bps if snap else db.scalar(select(TaxSnapshot.rate_bps).where(TaxSnapshot.ref == f"sale:{o.id}"))): d["document"] = "Bill of supply"      # numbered, and sold without GST: no tax may be shown as charged
    elif no: d["taxInvoice"], d["document"] = True, "Tax invoice"       # R82: only with a number from the owner's series
    if not full: return d
    if tax_inv:
        from .buyer_gst import kept
        from .gst import seller_for
        d["tax"] = {"supplier": seller_for(db, snap.ref),      # R111: as when the sale was taxed
                    "placeOfSupply": snap.place_of_supply, "taxable": snap.taxable, "rateBps": snap.rate_bps, "cgst": snap.cgst, "sgst": snap.sgst,
                    "igst": snap.igst, "total": snap.gross, "number": no, "onFee": bool(o.creator_id) and snap.gross < o.amount,      # the money is the seller's; the GST here is only that of LoopVib's fee in it
                     **({"buyer": b} if (b := kept(db, snap.ref)) else {})}   # R82 series number, or None while numbering is off
    if o.provider == "upi_direct":      # paid to our own UPI ID: no payment company confirmed it, our team did with the bank
        from .transactions import told
        x = told(db, o); d["direct"] = {"to": x["to"], "utr": x["utr"]}
    refunds = db.scalars(select(RR.Refund).where(RR.Refund.order_id == o.id, RR.Refund.status == "processed").order_by(RR.Refund.id)).all()
    notes = {t.ref: t for t in db.scalars(select(TaxSnapshot).where(TaxSnapshot.ref.in_([f"refund:{r.id}" for r in refunds] or [""])))}
    d["creditNotes"] = [{"number": number_for(db, f"refund:{r.id}"), "ref": f"RFND-{r.id.upper()}", "refundId": r.id, "amount": r.amount,
                         **({"taxable": -notes[f"refund:{r.id}"].taxable, "tax": -(notes[f"refund:{r.id}"].cgst + notes[f"refund:{r.id}"].sgst + notes[f"refund:{r.id}"].igst)}
                            if f"refund:{r.id}" in notes else {})} for r in refunds]
    return d


@router.get("/me/invoices")
def my_invoices(limit: int = Query(50, ge=1, le=100), before: str | None = Query(None, max_length=80, pattern=r"^\d{1,15}:[\w-]{1,60}$"), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The person's receipts: every order of theirs the provider confirmed (paid or later refunded), newest first."""
    from . import money_pauses; money_pauses.check_sees(db, u, "receipts")
    q = select(M.Order).where(M.Order.user_id == u.id, M.Order.status.in_(("paid", "refunded")), M.Order.paid_at.isnot(None))
    if before is not None:                                             # cursor "<paidAt>:<orderId>": ties on paidAt are never skipped
        from sqlalchemy import and_, or_
        t, bid = before.split(":", 1); t = int(t)
        q = q.where(or_(M.Order.paid_at < t, and_(M.Order.paid_at == t, M.Order.id < bid)))
    rows = db.scalars(q.order_by(M.Order.paid_at.desc(), M.Order.id.desc()).limit(limit)).all()
    from .gst import TaxSnapshot
    taxed = set(db.scalars(select(TaxSnapshot.ref).where(TaxSnapshot.ref.in_([f"sale:{o.id}" for o in rows] or [""]))))   # one query, not one per order
    return {"items": [_doc(db, o, False, taxed) for o in rows], "next": f"{rows[-1].paid_at}:{rows[-1].id}" if len(rows) == limit else None}


@router.get("/me/invoices/{oid}")
def my_invoice(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    o = db.get(M.Order, oid)
    if not o or o.user_id != u.id or o.status not in ("paid", "refunded") or not o.paid_at: raise HTTPException(404, "Receipt not found")
    from . import money_pauses; money_pauses.check(db, "receipts"); money_pauses.check_sees(db, u, "receipts")
    return _doc(db, o, True)


@router.get("/me/invoices/{oid}/pdf")
def my_invoice_pdf(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """R193: the same receipt as an A4 PDF (features.invoicePdf, OFF: 404). Only the payer's own paid or refunded orders."""
    from .realtime import feature
    if feature(db, None, "invoicePdf") is not True: raise HTTPException(404, "Not available")
    d = my_invoice(oid, u, db)
    from fastapi.responses import Response
    pdf = receipt_pdf(db, d, u)
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{d["id"]}.pdf"', "Cache-Control": "private, no-store"})


def receipt_pdf(db: Session, d: dict, u: M.User) -> bytes:
    from .gst import seller_now
    from . import invoice_pdf
    from .tax_rules import sac_for
    return invoice_pdf.render({**d, "sac": sac_for(db, d.get("kind") or "")}, seller_now(db), u.name or u.handle)      # owner decision 2: only the SAC finance set, never a guess


# ---- a file the phone can open: a 15-minute link, because a browser can't send the sign-in. Paid: the receipt above. Not paid yet: a proforma invoice (proformaInvoice, OFF).
DOC_MS = 15 * 60_000

def _doc_sig(oid: str, end: int) -> str:
    from .hmac_keys import mac
    return mac("sandbox", f"paydoc:{oid}:{end}".encode(), 32)

def _doc_kind(db: Session, o: M.Order | None) -> str | None:
    from .realtime import feature
    if not o: return None
    if o.status in ("paid", "refunded") and o.paid_at: return "invoicePdf" if feature(db, None, "invoicePdf") is True else None
    return "proformaInvoice" if o.status == "created" and M.now_ms() - o.at <= link_ttl_ms(db, o.kind) and feature(db, None, "proformaInvoice") is True else None

@router.post("/me/invoices/{oid}/link")
def document_link(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .sandbox import base_url
    if not _doc_kind(db, own(db, u, oid)): raise HTTPException(404, "Not available")
    end = M.now_ms() + DOC_MS; return {"url": f"{base_url()}/pay/document/{oid}?e={end}&t={_doc_sig(oid, end)}", "until": end}

@router.get("/pay/document/{oid}", dependencies=[Depends(ip_limit("sandbox_pay"))])
def document(oid: str, e: int = 0, t: str = Query("", max_length=80), db: Session = Depends(get_db)):
    import hmac
    from fastapi.responses import Response
    if e < M.now_ms() or not hmac.compare_digest(t.encode(), _doc_sig(oid, e).encode()): raise HTTPException(404, "This link has ended. Open it again in the LoopVib app.")
    o = db.get(M.Order, oid); kind = _doc_kind(db, o); u = db.get(M.User, o.user_id) if o else None
    if not kind or not u: raise HTTPException(404, "Not available")
    if kind == "invoicePdf": return my_invoice_pdf(oid, u, db)
    from . import gst, invoice_pdf
    from .tax_rules import rate_for, sac_for
    bps = rate_for(db, o.kind) if gst.on(db) else None; taxable, tax = gst.split_inclusive(o.amount, bps) if bps else (o.amount, 0)
    pdf = invoice_pdf.render_proforma({"id": f"PRO-{o.id.removeprefix('ord_').upper()}", "orderId": o.id, "label": label_of(db, o), "sac": sac_for(db, o.kind), "amount": o.amount, "taxable": taxable, "tax": tax,
                                       "rateBps": bps or 0, "at": o.at, "until": o.at + link_ttl_ms(db, o.kind), "testMode": bool(o.test_mode)}, gst.seller_now(db), u.name or u.handle)
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="proforma-{o.id}.pdf"', "Cache-Control": "private, no-store"})


@router.get("/me/refunds/{rid}/pdf")
def my_refund_pdf(rid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """R193: refund receipt / credit note PDF (features.invoicePdf). Only processed refunds of the payer's own orders."""
    from .realtime import feature
    if feature(db, None, "invoicePdf") is not True: raise HTTPException(404, "Not available")
    from .models_recon import Refund
    r = db.get(Refund, rid); o = db.get(M.Order, r.order_id) if r else None
    if not r or not o or o.user_id != u.id or r.status != "processed": raise HTTPException(404, "Not found")
    from fastapi.responses import Response
    from .gst import seller_now
    from .gst_series import number_for
    from . import invoice_pdf
    d = {"id": r.id, "orderId": o.id, "amount": r.amount, "reason": r.reason, "providerRef": r.provider_ref, "processedAt": r.processed_at,
         "number": number_for(db, f"refund:{r.id}"), "invoiceNo": number_for(db, f"sale:{o.id}")}
    pdf = invoice_pdf.render_refund(d, seller_now(db), u.name or u.handle)
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{r.id}.pdf"', "Cache-Control": "private, no-store"})
