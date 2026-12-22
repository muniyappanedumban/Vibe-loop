"""Business UPI / bank details under control (owner payment spec §3, 22 Dec, vl5). Switch payConfigGuard OFF (staff only).
One store stays the truth: KV money/direct (pay_direct). The account number is always kept encrypted (crypto_store) and shown masked.
While payConfigGuard is on:
  - the UPI ID, payee name, QR picture, account number, IFSC and bank change only here: a second finance person approves
    (maker-checker, the maker can't approve their own), then the new values wait out a cooling-off (admin hours, default 24)
    before people see them; until then the old values stay in use;
  - every version is kept (who asked, who approved, when it took effect, the reason), with the account number masked;
  - pay_direct's own form refuses these fields.
  PUT  /admin/money/pay-config {upiId?, payee?, qr?, accountNo?, ifsc?, bank?, coolHours?, reason}     finance write → approval
  GET  /admin/money/pay-config                                                                         finance read (masked, pending, history)"""
import re
from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy.orm import Session
from . import crypto_store as CS, makerchecker as MC, models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .security import audit

BASE["features"].setdefault("payConfigGuard", False); META.setdefault("payConfigGuard", ("money", "vibeloop5", "money", []))
router = APIRouter(tags=["money"])
HOUR = 3_600_000; FIELDS = ("upiId", "payee", "qr", "accountNo", "ifsc", "bank")


def on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "payConfigGuard") is True

def seal(v: dict) -> dict:
    """The account number never rests in plain text: not in the store, the approval request or the history."""
    n = v.get("accountNo")
    if n and not str(n).startswith(CS.PREFIX): v = {**v, "accountNo": CS.encrypt(str(n))}
    return v

def account(d: dict) -> str | None:
    n = d.get("accountNo"); return CS.decrypt(n) if n and str(n).startswith(CS.PREFIX) else n

def masked(d: dict) -> dict:
    return {**{k: d.get(k) for k in FIELDS if k != "accountNo"}, "accountNo": CS.mask(account(d))}

def check(v: dict) -> dict:
    from .pay_direct import VPA
    out = {k: (str(v[k]).strip() if v[k] is not None else None) for k in FIELDS if k in v}
    if out.get("upiId") and not VPA.match(out["upiId"]): raise HTTPException(422, "That isn't a UPI ID (name@bank)")
    if out.get("payee") is not None and len(out["payee"]) > 50: raise HTTPException(422, "The name is at most 50 letters")
    if out.get("qr") and not re.fullmatch(r"/media/[\w./-]{1,180}\.(png|jpg|jpeg|webp)", out["qr"]): raise HTTPException(422, "Upload the QR picture (PNG, JPG or WebP) in LoopVib first")
    if out.get("accountNo") and not out["accountNo"].startswith(CS.PREFIX) and not re.fullmatch(r"\d{9,18}", out["accountNo"]): raise HTTPException(422, "An account number is 9 to 18 digits")
    if out.get("ifsc"):
        out["ifsc"] = out["ifsc"].upper()
        if not re.fullmatch(r"[A-Z]{4}0[A-Z0-9]{6}", out["ifsc"]): raise HTTPException(422, "That isn't an IFSC")
    if out.get("bank") is not None and len(out["bank"]) > 60: raise HTTPException(422, "The bank name is at most 60 letters")
    return out

def promote(db: Session) -> None:
    """A change whose cooling-off is over becomes the one in use (read time; nothing to schedule)."""
    p = db.get(M.KV, ("money", "direct_next"))
    if not p or not p.value or p.value.get("at", 0) > M.now_ms(): return
    r = kv_lock(db, "money", "direct", {}); r.value = {**(r.value or {}), **p.value["values"]}
    db.delete(p); db.flush()


MC.LOOK["pay.config"] = "Business payment details: is the new UPI ID, QR or account the company's own (checked outside LoopVib), and the waiting time as asked?"

@MC.register("pay.config")
def _apply(db: Session, payload: dict, approver: M.User) -> dict:
    vals = seal(check(payload["values"])); hours = int(payload.get("coolHours", 24)); now = M.now_ms()
    p = kv_lock(db, "money", "direct_next", {}); p.value = {"values": vals, "at": now + hours * HOUR, "by": payload.get("by"), "approvedBy": approver.handle, "reason": payload.get("reason", "")}
    h = kv_lock(db, "money", "direct_history", {"items": []}); items = list((h.value or {}).get("items", []))
    items.append({"values": masked(vals), "asked": payload.get("by"), "approvedBy": approver.handle, "from": now + hours * HOUR, "reason": payload.get("reason", "")[:300], "at": now}); h.value = {"items": items[-200:]}
    audit(db, approver.handle, "pay.config.approve", f"fields {sorted(vals)}, in force after {hours} h"); db.commit()
    return {"ok": True, "from": now + hours * HOUR}

@router.put("/admin/money/pay-config")
def ask_change(b: dict = Body(...), a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    if not on(db): raise HTTPException(404, "Not found")
    why = str(b.get("reason") or "").strip()
    if not 5 <= len(why) <= 300: raise HTTPException(422, "A reason (5–300 characters) is required")
    vals = seal(check({k: b[k] for k in FIELDS if k in b}))
    if not vals: raise HTTPException(422, "Nothing to change")
    hours = b.get("coolHours", 24)
    if not isinstance(hours, int) or not 0 <= hours <= 168: raise HTTPException(422, "Cooling-off is 0 to 168 hours")
    payload = {"values": vals, "coolHours": hours, "reason": why, "by": a.handle}
    if (g := MC.gate(db, a, "policy", "pay.config", payload, 0, f"Business payment details: {', '.join(sorted(vals))} (after {hours} h)", always=True)): return g
    return _apply(db, payload, a)

@router.get("/admin/money/pay-config")
def get_config(a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    promote(db); db.commit()
    d = db.get(M.KV, ("money", "direct")); p = db.get(M.KV, ("money", "direct_next")); h = db.get(M.KV, ("money", "direct_history"))
    return {"on": on(db), "now": masked(d.value if d and d.value else {}), "pending": {"values": masked(p.value["values"]), "from": p.value["at"], "approvedBy": p.value.get("approvedBy")} if p and p.value else None,
            "history": list(reversed((h.value or {}).get("items", [])))[:50] if h else []}
