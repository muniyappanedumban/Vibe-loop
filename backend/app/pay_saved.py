"""Saved ways to pay, and a plan that renews by UPI or card when the person asked for it (owner 16 Dec, parts 14 and 15). Both OFF.
TEST MODE ONLY, as auto_topup.py: it works in the money sandbox with no gateway set up, and stops as soon as one is. No card or UPI number is ever taken here:
with a real gateway it keeps the number and gives us a token; here the token is a made-up one.

  savedPay    GET /me/saved-pay, POST {kind}, DELETE /me/saved-pay/{id}        KV ("savedpay", uid) {items: [{id, kind, label, token, at}]}
  autoRenew   GET/PUT /me/subscription/auto-renew {on, payId?, amount?}        KV ("autorenew", sub id) {owner, payId, most, at, told}
              Told at least 24 hours before, with the amount and the day. Never more than the amount agreed to. A higher price, a pause by staff (money_pauses "renewals"),
              a cancelled plan or a removed card: nothing is taken, and the person pays by hand as before. run() goes with the subscription job (routes_subs.subs_loop)."""
import logging
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import feature_center as _FC, models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock, kv_put
from .more_chat import _kv, need, on
from .security import audit, current_user

SWITCHES = {"savedPay": ("money", "money", []), "autoRenew": ("money", "money", ["savedPay", "subscriptions"])}
for _k, (_m, _risk, _need) in SWITCHES.items(): BASE["features"].setdefault(_k, False); META[_k] = (_m, "vibeloop5", _risk, _need)
_FC.USER_OFF |= set(SWITCHES)
router = APIRouter(tags=["saved payments"])
log = logging.getLogger("vibeloop.pay_saved")
NS, AR = "savedpay", "autorenew"; HOUR = 3_600_000; DAY = 24 * HOUR
TELL, CHARGE = 72 * HOUR, 12 * HOUR      # told from 3 days before, taken in the last 12 hours: at least 24 hours lie between


def test_mode(db: Session) -> bool:
    from . import sandbox
    from .auto_topup import live_gateway
    return sandbox.enabled() and not live_gateway(db)

def _open(db: Session):
    if not test_mode(db): raise HTTPException(503, "This isn't open yet. You can pay as usual")

def _items(db: Session, uid: str) -> list[dict]: return _kv(db, NS, uid).get("items") or []
def _shown(i: dict) -> dict: return {k: i[k] for k in ("id", "kind", "label", "at")}

class SaveIn(BaseModel):
    model_config = ConfigDict(extra="forbid")      # a number sent by mistake is refused, not ignored
    kind: Literal["card", "upi"]

@router.get("/me/saved-pay")
def saved(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "savedPay"); return {"items": [_shown(i) for i in _items(db, u.id)], "open": test_mode(db), "test": True}

@router.post("/me/saved-pay")
def save(b: SaveIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "savedPay"); _open(db); r = kv_lock(db, NS, u.id, {"items": []}); had = r.value.get("items") or []
    if len(had) >= 5: raise HTTPException(409, "You can keep up to 5. Remove one first")
    i = {"id": M.nid("pay"), "kind": b.kind, "label": "Test card" if b.kind == "card" else "Test UPI", "token": M.nid("tok_test"), "at": M.now_ms()}
    r.value = {"items": [*had, i]}; audit(db, u.handle, "pay.saved", b.kind); db.commit(); return _shown(i)

@router.delete("/me/saved-pay/{pid}")
def drop(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always, also with the switch off. A renewal that used it ends too."""
    r = kv_lock(db, NS, u.id, {"items": []}); r.value = {"items": [i for i in r.value.get("items") or [] if i["id"] != pid]}
    for k in db.scalars(select(M.KV).where(M.KV.ns == AR, M.KV.value["owner"].as_string() == u.id, M.KV.value["payId"].as_string() == pid)): db.delete(k)
    audit(db, u.handle, "pay.saved_removed", pid[:40]); db.commit(); return {"ok": True}


# ---- a plan that renews by itself ----
class AutoIn(BaseModel): on: bool; payId: str | None = Field(default=None, max_length=40); amount: int | None = Field(default=None, ge=1)

def _sub(db: Session, u: M.User):
    from .routes_subs import current_sub, renewal
    s = current_sub(db, u.id); return s, (renewal(db, s, u) if s else None)

@router.get("/me/subscription/auto-renew")
def auto(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "autoRenew"); s, r = _sub(db, u); v = _kv(db, AR, s.id) if s else {}; pay = next((i for i in _items(db, u.id) if i["id"] == v.get("payId")), None)
    return {"can": bool(r) and test_mode(db), "on": bool(pay), "pay": _shown(pay) if pay else None, "most": v.get("most"), "amount": r["amount"] if r else None, "display": r["display"] if r else None, "renewsAt": s.renews_at if s else None, "test": True}

@router.put("/me/subscription/auto-renew")
def set_auto(b: AutoIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s, r = _sub(db, u)
    if not s: raise HTTPException(404, "You have no plan")
    if not b.on:      # stopping always works
        if k := db.get(M.KV, (AR, s.id)): db.delete(k); audit(db, u.handle, "plan.auto_renew_off", s.id)
        db.commit(); return {"on": False}
    need(db, u, "autoRenew"); _open(db)
    from .adult import need_adult; need_adult(u, "Renewing by itself isn't available on teen accounts")
    if not r: raise HTTPException(409, "This plan can't be renewed")
    if b.amount != r["amount"]: raise HTTPException(409, "The price has changed since you saw it. Look at the new price and confirm it")
    if not any(i["id"] == b.payId for i in _items(db, u.id)): raise HTTPException(400, "Choose one of your saved ways to pay")
    kv_put(db, AR, s.id, {"owner": u.id, "payId": b.payId, "most": r["amount"], "at": M.now_ms()}); audit(db, u.handle, "plan.auto_renew_on", f"{s.id} up to {r['amount']}"); db.commit(); return {"on": True}

def _tell(db: Session, s, title: str, body: str): db.add(M.Notice(user_id=s.user_id, kind="subscription", title=title, body=body, route="Subscription"))

def _one(db: Session, k: M.KV, now: int) -> str | None:
    from . import sandbox
    from .routes_money import mark_paid
    from .routes_subs import RenewIn, fmt, renew, renewal
    v = k.value; s = db.get(M.Subscription, k.key); u = db.get(M.User, v["owner"])
    if not s or not u or s.user_id != u.id or s.status not in ("active", "past_due"): db.delete(k); return None
    if s.status != "active" or s.renews_at - now > TELL or s.renews_at <= now or not on(db, u, "autoRenew"): return None
    r = renewal(db, s, u)
    if not r or not any(i["id"] == v["payId"] for i in _items(db, u.id)): return None
    told = v.get("told") or {}
    if told.get("for") != s.renews_at:
        if r["amount"] > v["most"]: _tell(db, s, "Your plan costs more now", f"The new price is {r['display']}. Nothing is taken by itself. Look at it and pay under My plan."); out = "dearer"
        else: _tell(db, s, "Your plan renews soon", f"{r['display']} will be taken on {fmt(s.renews_at)}. You can stop this any time under My plan."); out = "told"
        k.value = {**v, "told": {"for": s.renews_at, "at": now, "amount": r["amount"], "take": out == "told"}}; return out
    if not told.get("take") or told.get("tried") or told["amount"] != r["amount"] or now < told["at"] + DAY or now < s.renews_at - CHARGE: return None
    k.value = {**v, "told": {**told, "tried": now}}; db.commit()      # written down first: once for each period, whatever happens next
    o = renew(RenewIn(amount=told["amount"]), u, db); row = db.get(M.Order, o["orderId"])
    if not row.test_mode or row.provider_ref != sandbox.link(row.id)["ref"]: raise RuntimeError("not a test order")      # only LoopVib's own test page, never a gateway's
    mark_paid(db, row.id, row.provider, row.amount); return "paid"

def run(db: Session, now: int | None = None) -> dict:
    keys = db.scalars(select(M.KV.key).where(M.KV.ns == AR)).all()
    if not keys or not test_mode(db): return {"ran": False}
    now = now or M.now_ms(); out: dict = {"ran": True, "told": 0, "paid": 0, "dearer": 0, "failed": 0}
    for key in keys:      # _one asks each person's switch, so a rule about people works
        k = db.get(M.KV, (AR, key), with_for_update={"skip_locked": True}, populate_existing=True)
        if not k: continue
        try:
            if what := _one(db, k, now): out[what] += 1
            db.commit()
        except Exception:
            log.exception("renewal of %s", key); db.rollback(); out["failed"] += 1
            if s := db.get(M.Subscription, key): _tell(db, s, "Your plan wasn't renewed", "The payment didn't go through. Nothing was taken. You can pay under My plan."); db.commit()
    return out
