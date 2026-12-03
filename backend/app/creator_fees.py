"""R137 creator fees: what VibeLoop keeps of each kind of sale and how this month went. Read-only. features.creatorFees is OFF.
The shares come from ledger.split, the same rule the paid path books; nothing is worked out in the app."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import ledger as L, models as M
from .config_resolver import BASE
from .db import get_db
from .security import current_user

BASE["features"].setdefault("creatorFees", False)
router = APIRouter(tags=["money"])
KINDS = ("tip", "gift", "membership", "digital")


@router.get("/me/earnings/fees")
def my_fees(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    from .routes_advertisers import month_range
    if not feature(db, u, "creatorFees"): raise HTTPException(404, "Not available")      # needs money on too (feature_registry)
    start, end, label = month_range(None); E = L.LedgerEntry
    by = {k: (int(n), int(net or 0), int(fee or 0)) for k, n, net, fee in db.execute(
        select(E.kind, func.count(), func.sum(E.net), func.sum(E.commission)).where(E.account == "creator", E.creator_id == u.id, E.at >= start, E.at < end,
                                                                                E.kind.in_((*KINDS, "refund"))).group_by(E.kind))}
    keep = {k: 10000 - L.split(db, 10000, k, u.id)["creatorShareBps"] for k in KINDS}
    return {"fees": [{"kind": k, "feePct": b / 100, "youKeepPct": (10000 - b) / 100} for k, b in keep.items()],
            "month": {"label": label, "earned": sum(v[1] for v in by.values()), "fee": sum(v[2] for v in by.values()),      # refunds are negative rows: both are after refunds
                      "sales": sum(by[k][0] for k in KINDS if k in by), "refunds": by.get("refund", (0,))[0]}}
