"""Debit notes (LOST_REQUESTS_16DEC row 1): a taxed sale was billed too low, so the customer owes more. features.debitNotes, OFF. Finance only; a second person always approves one.
  GET  /admin/finance/debit-notes                     every note, with what is still to come in
  POST /admin/finance/debit-notes {ref, amount, reason, idemKey}    ref: the invoice's order number or its tax reference; amount with GST, paise
  POST /admin/finance/debit-notes/{id}/received {reference}         the money arrived in the bank
  GET  /admin/finance/debit-notes/{id}/pdf
Books: to come in (receivable) + = revenue and GST owed; when the money arrives the bank takes its place. Nobody is charged from here."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import gst, journal, models as M
from .db import get_db
from .perms import perm
from .security import audit

router = APIRouter(tags=["finance"]); FIN = perm("finance"); READ = perm("finance.read"); NS = "debitnote"

def _on(db: Session):
    from .realtime import feature
    if feature(db, None, "debitNotes") is not True: raise HTTPException(404, "Not available")

def _sale(db: Session, ref: str) -> gst.TaxSnapshot:
    t = db.scalar(select(gst.TaxSnapshot).where(gst.TaxSnapshot.ref.in_((ref, f"sale:{ref}"))).order_by(gst.TaxSnapshot.at).limit(1))
    if not t or t.gross <= 0 or t.test_mode or t.source in ("refund", "debit"): raise HTTPException(404, "No tax invoice with this number")
    return t

def _json(db: Session, i: str, v: dict) -> dict:
    from .gst_series import number_for
    return {"id": i, "number": number_for(db, f"debit:{i}"), **v}

class NoteIn(BaseModel):
    ref: str = Field(min_length=4, max_length=80); amount: int = Field(ge=100, le=100_000_000); reason: str = Field(min_length=5, max_length=300); idemKey: str = Field(min_length=8, max_length=60, pattern=r"^[\w-]+$")

@router.get("/admin/finance/debit-notes")
def every(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    _on(db); rows = sorted((_json(db, r.key, r.value) for r in db.scalars(select(M.KV).where(M.KV.ns == NS))), key=lambda x: -x["at"])
    return {"items": rows[:300], "toCome": sum(x["amount"] for x in rows if not x.get("receivedAt"))}

@router.post("/admin/finance/debit-notes")
def make(b: NoteIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    from . import makerchecker as MC
    _on(db); s = _sale(db, b.ref)
    if not gst.on(db): raise HTTPException(409, "GST is off, so there are no tax invoices to correct")
    if (g := MC.gate(db, a, "policy", "finance.debit_note", b.model_dump(), b.amount, f"debit note of ₹{b.amount / 100:,.2f} on {s.ref}: {b.reason}", always=True)): return g
    from .kvutil import kv_lock
    r = kv_lock(db, NS, b.idemKey, {})
    if r.value.get("at"): return _json(db, b.idemKey, r.value)      # the same request twice
    part = lambda v: v * b.amount // s.gross  # noqa: E731  the invoice's own rate and place of supply
    cgst, sgst, igst = part(s.cgst), part(s.sgst), part(s.igst); tax = cgst + sgst + igst; ref = f"debit:{b.idemKey}"; now = M.now_ms()
    t = gst.TaxSnapshot(source="debit", ref=ref, party_id=s.party_id, buyer_gstin=s.buyer_gstin, place_of_supply=s.place_of_supply, gross=b.amount, taxable=b.amount - tax, rate_bps=s.rate_bps, cgst=cgst, sgst=sgst, igst=igst, at=now)
    db.add(t); db.flush(); gst.keep_seller(db, ref)
    from .gst_series import assign; assign(db, ref, "dn", now, False)
    acct = "revenue_subscription" if s.source == "subscription" else "revenue_ads" if s.source == "ad_spend" else "revenue_commission"
    journal.post(db, "debit_note", [("receivable", None, b.amount), (acct, None, -(b.amount - tax)), ("tax_payable", None, -tax)], idem=ref, ref=s.ref, memo=f"debit note on {s.ref}", by=a.handle)
    r.value = {"ref": s.ref, "party": s.party_id, "gstin": s.buyer_gstin, "amount": b.amount, "taxable": b.amount - tax, "cgst": cgst, "sgst": sgst, "igst": igst, "rateBps": s.rate_bps, "placeOfSupply": s.place_of_supply, "reason": b.reason, "at": now, "by": a.handle, "receivedAt": None}
    audit(db, a.handle, "finance.debit_note", f"{b.idemKey} {s.ref} {b.amount}: {b.reason}"[:300]); db.commit(); return _json(db, b.idemKey, r.value)

class GotIn(BaseModel): reference: str = Field(min_length=4, max_length=80)

@router.post("/admin/finance/debit-notes/{nid}/received")
def received(nid: str, b: GotIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    _on(db); r = db.get(M.KV, (NS, nid[:60]), with_for_update=True, populate_existing=True)
    if not r or not r.value.get("at"): raise HTTPException(404, "No such note")
    if r.value.get("receivedAt"): raise HTTPException(409, "Written down already")
    journal.post(db, "debit_paid", [("bank", None, r.value["amount"]), ("receivable", None, -r.value["amount"])], idem=f"debitpaid:{nid}", ref=b.reference, memo=f"debit note {nid} paid", by=a.handle)
    r.value = {**r.value, "receivedAt": M.now_ms(), "bankRef": b.reference.strip(), "receivedBy": a.handle}; audit(db, a.handle, "finance.debit_note_paid", f"{nid} {b.reference}"); db.commit(); return _json(db, nid, r.value)

@router.get("/admin/finance/debit-notes/{nid}/pdf")
def pdf(nid: str, a: M.User = Depends(READ), db: Session = Depends(get_db)):
    from fastapi.responses import Response
    from . import buyer_gst, invoice_pdf
    from .gst_series import number_for
    _on(db); r = db.get(M.KV, (NS, nid[:60]))
    if not r or not r.value.get("at"): raise HTTPException(404, "No such note")
    v = r.value; u = db.get(M.User, v["party"]) if v["party"] else None; k = buyer_gst.kept(db, v["ref"]) or {}
    if not u:
        from .models_ads import Advertiser
        adv = db.get(Advertiser, v["party"]) if v["party"] else None; k = k or ({"name": adv.legal_name or adv.business_name, "address": adv.address} if adv else {})
    body = invoice_pdf.render_debit({**v, "id": nid, "number": number_for(db, f"debit:{nid}"), "original": number_for(db, v["ref"]) or v["ref"]}, gst.seller_for(db, f"debit:{nid}"), {"name": k.get("name") or (u.name if u else ""), "address": k.get("address", ""), "gstin": v["gstin"]})
    return Response(body, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="debit-note-{nid}.pdf"', "Cache-Control": "private, no-store"})

from . import makerchecker as _MC  # noqa: E402
_MC.register("finance.debit_note")(lambda db, p, ap: make(NoteIn(**p), ap, db))
