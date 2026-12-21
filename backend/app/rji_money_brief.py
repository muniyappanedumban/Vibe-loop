"""Idea 13 (owner yes 21 Dec): RAJI's morning money brief for staff. features.rajiMoneyBrief OFF.
Read only, over vibeloop5's money data: orders paid, refunds processed, ledger mismatches, GST collected, UTR checks waiting.
It never runs a reconcile (that writes a run) and never changes a payment. Staff with the finance permission only.
GET /admin/raji/money-brief?hours=24 (1-168)."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import models as M
from .config_resolver import BASE
from .feature_registry import META
from .db import get_db
from .perms import perm

BASE["features"].setdefault("rajiMoneyBrief", False); META["rajiMoneyBrief"] = ("core", "vibeloop10", "medium", ["rji"])
router = APIRouter(tags=["rji"])


def brief(db: Session, start: int, end: int) -> dict:
    from .models_recon import Refund
    paid = db.execute(select(func.count(), func.coalesce(func.sum(M.Order.amount), 0)).where(
        M.Order.status == "paid", M.Order.paid_at >= start, M.Order.paid_at < end, M.Order.test_mode == False)).one()  # noqa: E712
    ref = db.execute(select(func.count(), func.coalesce(func.sum(Refund.amount), 0)).where(
        Refund.status == "processed", func.coalesce(Refund.processed_at, Refund.at) >= start, func.coalesce(Refund.processed_at, Refund.at) < end)).one()
    try:
        from .routes_recon import ledger_check; _s, issues = ledger_check(db)
    except Exception: issues = None                                   # the brief still shows the rest
    try:
        from .gst import report; g = report(db, start, end)["totals"]
    except Exception: g = None
    waiting = db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == "utr_check", M.KV.value["state"].as_string() == "waiting")) or 0
    lines = [f"{paid[0]} orders paid, ₹{paid[1] / 100:,.2f}.", f"{ref[0]} refunds done, ₹{ref[1] / 100:,.2f}."]
    lines.append("Ledger check could not be read." if issues is None else (f"{len(issues)} ledger mismatches to look at." if issues else "Ledger matches."))
    if g: lines.append(f"GST collected: ₹{(g['cgst'] + g['sgst'] + g['igst']) / 100:,.2f} on {g['count']} bills.")
    if waiting: lines.append(f"{waiting} bank-reference checks waiting for a person.")
    return {"from": start, "to": end, "paid": {"count": paid[0], "paise": int(paid[1])}, "refunded": {"count": ref[0], "paise": int(ref[1])},
            "mismatches": None if issues is None else len(issues), "gst": g, "utrWaiting": waiting, "say": " ".join(lines), "readOnly": True}


@router.get("/admin/raji/money-brief")
def money_brief(hours: int = Query(24, ge=1, le=168), db: Session = Depends(get_db), staff: M.User = Depends(perm("finance"))):
    from .realtime import feature
    if not feature(db, staff, "rajiMoneyBrief"): raise HTTPException(404, "Not available")
    end = M.now_ms(); return brief(db, end - hours * 3_600_000, end)
