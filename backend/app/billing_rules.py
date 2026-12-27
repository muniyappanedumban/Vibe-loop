"""Owner R30 (#72): store billing (Google Play / Apple) or direct payment (our hosted checkout), per item type — a decision table
the ADMIN sets, OFF by default. Values are the owner's to choose; nothing here guesses them.

Google Play payment is play_billing.py (switch playBilling, OFF) and sells LoopVib and RAJI plans. While it is off or not set up, a rule
saying "store" is recorded and shown to staff, and checkout for that item type answers a plain 409 ("not available in the app yet") instead of
silently going direct: store policies can forbid steering a digital purchase to an outside payment page. Once it is open, the rule holds for
the app from the Play Store only; the website and our own app file go on paying directly. Apple's payment isn't built.
"""
import contextvars
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from typing import Literal
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .perms import perm
from .security import audit

router = APIRouter()
FIN = perm("finance")
ITEM_TYPES = ("subscription", "membership", "tip", "gift", "product", "coaching", "ad_topup", "service", "brief", "shop", "ticket", "rji", "myday", "early", "apply_fee", "shop_order", "shop_fee", "shop_wallet", "shop_banner", "lift_fee", "booking", "join_fee", "join_second", "edition_fee", "cater_fee")   # early: paying to see a creator's Drop early (early_access.py)
# shop: an order placed with a business in its chat (biz_tools bizCatalog/bizPay). brief: paid brand partnership (marketplace.py). service: LoopVib's own services sold from the price book (/pricing/quotes). rji: a RAJI plan subscription (rji_plans.py), kept as its own item so the owner can bill it store or direct and track RAJI revenue separately
DEFAULT = {"enabled": False, "rules": {k: None for k in ITEM_TYPES}}   # None = not decided by the owner yet (treated as direct)


def rules(db: Session) -> dict:
    r = db.get(M.KV, ("money", "billingRules")); v = (r.value if r else None) or {}
    return {"enabled": bool(v.get("enabled", False)), "rules": {**DEFAULT["rules"], **{k: x for k, x in (v.get("rules") or {}).items() if k in ITEM_TYPES}}}


def route_for(db: Session, kind: str) -> str:
    """'direct' or 'store' for an item type. With the table OFF, or no decision for that type: direct (today's behaviour)."""
    r = rules(db)
    return (r["rules"].get(kind) or "direct") if r["enabled"] else "direct"


CHANNEL: contextvars.ContextVar = contextvars.ContextVar("vl_app_channel", default="")      # "play": the request comes from the app of the Play Store (flags_enforce)

def check(db: Session, kind: str):
    if route_for(db, kind) != "store": return
    if kind in ("subscription", "rji"):
        from .play_billing import ready
        if ready(db):
            if CHANNEL.get() != "play": return
            raise HTTPException(409, "In this app you pay for this through the app store. Nothing was charged.")
    raise HTTPException(409, "This purchase isn't available in the app yet. Nothing was charged.")


class RulesIn(BaseModel):
    enabled: bool | None = None
    rules: dict[Literal["subscription", "membership", "tip", "gift", "product", "coaching", "ad_topup", "early", "apply_fee", "booking", "join_fee", "join_second", "edition_fee", "cater_fee"], Literal["store", "direct"] | None] = Field(default_factory=dict)
    reason: str = Field(min_length=3, max_length=300)


@router.get("/admin/money/billing-rules")
def get_rules(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    return {**rules(db), "itemTypes": list(ITEM_TYPES), "storeBillingBuilt": __import__("app.play_billing", fromlist=["x"]).ready(db)}


@router.put("/admin/money/billing-rules")
def put_rules(b: RulesIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    cur = rules(db)
    new = {"enabled": cur["enabled"] if b.enabled is None else b.enabled, "rules": {**cur["rules"], **b.rules}}
    db.merge(M.KV(ns="money", key="billingRules", value=new))
    audit(db, a.handle, "money.billing_rules", f"enabled={new['enabled']} {b.rules} · {b.reason[:120]}"); db.commit()
    return {**rules(db), "itemTypes": list(ITEM_TYPES), "storeBillingBuilt": __import__("app.play_billing", fromlist=["x"]).ready(db)}
