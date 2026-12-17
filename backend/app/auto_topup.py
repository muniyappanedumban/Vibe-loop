"""R175 automatic ad-wallet top-up. Test mode only: the run never calls a gateway, and it is off until the money switch
adAutoTopup is on. The payment mandate is recorded when the advertiser accepts; it is never executed from here."""
import datetime as dt
import logging
import threading
import uuid

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import models as M
from . import models_ads as A

DEFAULT = {"enabled": False, "thresholdPaise": 0, "amountPaise": 0, "monthlyCapPaise": 0, "mandate": None}
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
log = logging.getLogger("vibeloop.autotopup")


def cfg(db: Session, adv_id: str) -> dict:
    r = db.get(M.KV, ("autotopup", adv_id))
    return {**DEFAULT, **((r.value if r else None) or {})}


def month_start_ms() -> int:
    now = dt.datetime.now(IST)
    return int(now.replace(day=1, hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000)


def used_this_month(db: Session, adv_id: str) -> int:
    return int(db.scalar(select(func.coalesce(func.sum(A.AdWalletEntry.amount), 0)).where(
        A.AdWalletEntry.advertiser_id == adv_id, A.AdWalletEntry.kind == "auto_topup", A.AdWalletEntry.at >= month_start_ms())) or 0)


def validate(c: dict, min_topup: int) -> None:
    if c["amountPaise"] < min_topup: raise HTTPException(400, f"Top-up amount must be at least ₹{min_topup / 100:g}")
    if c["monthlyCapPaise"] < c["amountPaise"]: raise HTTPException(400, "The monthly cap must be at least one top-up")


def live_gateway(db: Session) -> bool:
    from .routes_money import get_config, usable
    return any(usable(db, p) and get_config(db, p) for p in ("razorpay", "cashfree", "phonepe", "paytm", "payu"))


def new_mandate() -> dict:
    return {"ref": f"mdt_{uuid.uuid4().hex[:16]}", "recordedAt": M.now_ms(), "executed": False, "testOnly": True,
            "note": "Test mode: no real payment mandate was taken and nothing is charged."}


def _one(db: Session, adv_id: str, c: dict, out: dict) -> bool:
    """One advertiser's top-up, inside its own savepoint. Returns True when a top-up was credited."""
    from .journal import on_ad_topup
    from .routes_advertisers import wallet, wallet_add
    from .money_settled import may_begin; from .pay_orders import PayError
    a = db.get(A.Advertiser, adv_id, with_for_update=True)
    if a is None: out["skipped"].append({"advertiser": adv_id, "reason": "not found"}); return False
    try: may_begin(db, None, a.owner_id)      # a background run: nothing may start while a money change is held (vibeloop1)
    except PayError: out["skipped"].append({"advertiser": adv_id, "reason": "account closing"}); return False
    if wallet(db, adv_id) >= c["thresholdPaise"]: return False
    from . import money_pauses
    if not money_pauses.shown(db, db.get(M.User, a.owner_id), "ad_topup"): out["skipped"].append({"advertiser": adv_id, "reason": "payments for ads are switched off"}); return False
    if a.status != "verified": out["skipped"].append({"advertiser": adv_id, "reason": "not verified"}); return False
    if used_this_month(db, adv_id) + c["amountPaise"] > c["monthlyCapPaise"]:
        out["skipped"].append({"advertiser": adv_id, "reason": "monthly cap reached"}); return False
    o = M.Order(user_id=a.owner_id, kind="ad_topup", ref_id=adv_id, creator_id=None, amount=c["amountPaise"], currency="INR", provider="sandbox",
                status="paid", paid_at=M.now_ms(), test_mode=True, note="auto top-up (test mode)")
    db.add(o); db.flush()
    if wallet_add(db, adv_id, "auto_topup", c["amountPaise"], idem=f"autotopup:{o.id}", order_id=o.id, note="test mode"):
        on_ad_topup(db, o); return True
    return False


def run(db: Session) -> dict:
    from .routes_money import settings
    s = settings(db)
    from . import sandbox
    if not (s["money"] and s["ads"] and s["adAutoTopup"]): return {"ran": False, "reason": "switched off"}
    if not sandbox.enabled(): return {"ran": False, "reason": "test mode only"}
    if live_gateway(db): return {"ran": False, "reason": "a live gateway is configured; automatic top-up stays in test mode"}
    out = {"ran": True, "topups": 0, "skipped": []}
    for row in db.scalars(select(M.KV).where(M.KV.ns == "autotopup")).all():      # materialised: no savepoint runs against a live cursor
        adv_id, c = row.key, cfg(db, row.key)
        if not c["enabled"] or c["thresholdPaise"] <= 0: continue
        from .enterprise import stopped
        if stopped(db, adv_id): out["skipped"].append({"advertiser": adv_id, "reason": "company frozen"}); continue
        if not c["mandate"]: out["skipped"].append({"advertiser": adv_id, "reason": "no payment mandate"}); continue
        try:
            with db.begin_nested():      # a SAVEPOINT per advertiser: one failure rolls back only that advertiser (bg vibeloop8)
                topped = _one(db, adv_id, c, out)
        except Exception as e:
            out["skipped"].append({"advertiser": adv_id, "reason": f"check failed: {type(e).__name__}"}); continue
        if topped: out["topups"] += 1      # counted only after its savepoint has been committed
    db.commit()
    return out


def loop(stop: threading.Event, every_sec: int = 900):
    from .db import SessionLocal
    while not stop.wait(every_sec):
        db = SessionLocal()
        try: run(db)
        except Exception: log.exception("auto top-up run failed"); db.rollback()
        finally: db.close()
