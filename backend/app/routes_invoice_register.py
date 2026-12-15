"""R193 part 4: one invoice register for finance across every category (features.invoiceRegister, OFF: 404). Read-only over what is
already recorded: paid or refunded orders (receipts, tax invoices, wallet deposit receipts) and monthly ad invoices. Nothing is computed
fresh: numbers and tax come from the saved snapshots.
  GET /admin/finance/invoices?from=YYYY-MM&to=YYYY-MM&category=&format=json|csv   (finance)"""
import csv, io, datetime as dt
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .perms import perm
from .security import audit

router = APIRouter()
FIN = perm("finance")
IST_MS = 19_800_000
COLS = ["date", "category", "document", "number", "ref", "customer", "gross", "taxable", "cgst", "sgst", "igst", "status", "test_mode"]


def rows(db: Session, s: int, e: int, category: str | None) -> list[dict]:
    from .gst import TaxSnapshot
    from .gst_series import number_for
    from .routes_my_orders import LABEL, STATE
    from .routes_ad_billing import AdInvoice
    out = []
    if category in (None, "", "orders"):
        os_ = db.scalars(select(M.Order).where(M.Order.status.in_(("paid", "refunded")), M.Order.paid_at >= s, M.Order.paid_at < e).order_by(M.Order.paid_at).limit(5000)).all()
        snaps = {t.ref: t for t in db.scalars(select(TaxSnapshot).where(TaxSnapshot.ref.in_([f"sale:{o.id}" for o in os_] or [""])))}
        for o in os_:
            t = snaps.get(f"sale:{o.id}"); no = number_for(db, f"sale:{o.id}") if t and not o.test_mode else None
            doc = "Tax invoice" if no else "Wallet deposit receipt" if o.kind == "ad_topup" else "Receipt with tax details" if t else "Receipt"
            out.append({"at": o.paid_at, "category": LABEL.get(o.kind, o.kind), "document": doc, "number": no or "", "ref": o.id, "customer": o.user_id,
                        "gross": o.amount, "taxable": t.taxable if t else None, "cgst": t.cgst if t else None, "sgst": t.sgst if t else None, "igst": t.igst if t else None,
                        "status": STATE.get(o.status, o.status), "testMode": bool(o.test_mode)})
    if category in (None, "", "ads"):
        for i in db.scalars(select(AdInvoice).where(AdInvoice.at >= s, AdInvoice.at < e).order_by(AdInvoice.at).limit(5000)):
            out.append({"at": i.at, "category": "Advertising", "document": ("Tax invoice" if i.tax_invoice else "Invoice") if i.kind == "invoice" else "Credit note",
                        "number": i.number or "", "ref": i.id, "customer": i.advertiser_id, "gross": i.gross, "taxable": i.taxable, "cgst": i.cgst, "sgst": i.sgst,
                        "igst": i.igst, "status": "issued", "testMode": False})
    return sorted(out, key=lambda r: (r["at"], r["ref"]))


@router.get("/admin/finance/invoices")
def register(frm: str = Query(..., alias="from", pattern=r"^\d{4}-\d{2}$"), to: str = Query(..., pattern=r"^\d{4}-\d{2}$"),
             category: Literal["", "orders", "ads"] = "", format: Literal["json", "csv", "xlsx"] = "json", a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    from .realtime import feature
    if feature(db, None, "invoiceRegister") is not True: raise HTTPException(404, "Not available")
    from .routes_ad_billing import _period
    s, e = _period(frm, to); rs = rows(db, s, e, category or None)
    if format == "json": return {"items": rs, "count": len(rs)}
    buf = io.StringIO(); w = csv.writer(buf); w.writerow(COLS)
    m = lambda v: "" if v is None else f"{v / 100:.2f}"
    for r in rs:
        w.writerow([dt.datetime.fromtimestamp((r["at"] + IST_MS) / 1000, dt.timezone.utc).strftime("%Y-%m-%d"), r["category"], r["document"], r["number"], r["ref"],
                    r["customer"], m(r["gross"]), m(r["taxable"]), m(r["cgst"]), m(r["sgst"]), m(r["igst"]), r["status"], "yes" if r["testMode"] else "no"])
    audit(db, a.handle, "finance.invoices.export", f"{frm}..{to} {category}"); db.commit()
    from .csv_safe import as_asked
    return as_asked(Response(buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="invoices-{frm}-{to}.csv"'}), format)
