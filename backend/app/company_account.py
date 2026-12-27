"""Owner, 16 Dec: everything LoopVib earns (a shop's opening fee, plans, fees, banners, wallet top-ups, ads, subscriptions) goes to ONE account, the company's own.
The account itself is legal_settings.company_account: in the company's name, two people for a change, the owner is told. Here is what ties our income to it:
  GET | PUT /admin/company/account/gateways  {gateway, last4, yes}   "this gateway pays out to the account ending 1234", as read in the gateway's own page
A live gateway takes no order until the owner ticks, when activating it, that it pays into the company's own account (pay_live.activate, owner 17 Dec); this page is the written record beside it.
A changed account takes every confirmation here with it. An account a member gave for their own earnings is refused (a_persons, asked by legal_settings).
There is no UPI ID of ours on purpose: people pay on the gateway's page, never to an ID typed by hand. The store's share of an order isn't income: the payment company sends it to the store."""
import json
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import crypto_store as C, models as M
from .db import get_db
from .perms import perm
from .security import audit

router = APIRouter(tags=["legal"])
KEY = ("money", "companyGateways")      # {gateway: {account: which one it was, by, at}}
LINES = {"join_fee": "Verification amounts", "join_second": "Verification for another account", "cater_fee": "Catering & Events: registration, booking and platform fees", "edition_fee": "Creator and brand editions", "shop_fee": "Opening a shop, plans and fees", "shop_wallet": "Money added to a shop wallet", "shop_banner": "Banners", "lift_fee": "Lift fees", "ad_topup": "Ads", "subscription": "Subscriptions"}


def _confirmed(db: Session) -> dict:
    v = db.scalar(select(M.KV.value).where(M.KV.ns == KEY[0], M.KV.key == KEY[1])); return dict(v) if isinstance(v, dict) else {}

def _mark(a: dict) -> str: return f"{a['at']}:{a['last4']}"

def why_not(db: Session, gateway: str | None = None) -> str | None:
    """What stops the company's account from receiving money, in words for staff; None = fine."""
    from .legal_settings import company_account
    a = company_account(db)
    if not a: return "the company's own bank account is not set"
    if not a["matches"]: return "the bank account is not in the company's registered name"
    return "not confirmed that it pays into the company's account" if gateway and (_confirmed(db).get(gateway) or {}).get("account") != _mark(a) else None

def a_persons(db: Session, number: str) -> bool:
    """Is this a number that a member gave for their own earnings? Read once per change, never per payment."""
    from .payouts import CreatorKyc
    for e in db.scalars(select(CreatorKyc.bank_enc).where(CreatorKyc.bank_enc.is_not(None)).execution_options(yield_per=500)):
        try: n = json.loads(C.decrypt(e) or "{}").get("account")
        except Exception: continue      # noqa: BLE001  an unreadable old value says nothing
        if n and n.lstrip("0") == number.lstrip("0"): return True
    return False

def shown(db: Session) -> dict:
    from .pay_live import ENV
    return {"missing": why_not(db), "gateways": [{"name": g, "confirmed": not (w := why_not(db, g)), "missing": w} for g in ENV], "income": [{"kind": k, "name": w} for k, w in LINES.items()]}


@router.get("/admin/company/account/gateways")
def read(a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)): return shown(db)

class GatewayIn(BaseModel): gateway: Literal["razorpay", "cashfree", "phonepe", "paytm", "payu"]; last4: str = Field(default="", pattern=r"^(\d{4})?$"); yes: bool

@router.put("/admin/company/account/gateways")
def confirm(b: GatewayIn, a: M.User = Depends(perm("finance.write")), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    from .legal_settings import company_account
    row = kv_lock(db, *KEY, {}); v = {k: x for k, x in (row.value or {}).items() if k != b.gateway}
    if b.yes:
        if (w := why_not(db)): raise HTTPException(409, w[0].upper() + w[1:])
        c = company_account(db)
        if c["last4"] != b.last4: raise HTTPException(400, "That is not the company's account. Change the payout account in the gateway's own page first")
        v[b.gateway] = {"account": _mark(c), "by": a.handle, "at": M.now_ms()}
    row.value = v; audit(db, a.handle, "company.account.gateway", f"{b.gateway} {b.yes}"); db.commit(); return shown(db)
