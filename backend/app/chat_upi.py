"""Owner decision 4 (12 Dec): UPI in chat. features.chatUpi OFF.
A person asks the other person in a one-to-one chat for an amount. The payer's phone opens THEIR UPI app with the payee's UPI ID and
the amount filled in; the payer's own app asks for their PIN. LoopVib holds no money and has no way of knowing if it was paid, so it
never says "paid": the person who asked can mark the request settled or cancelled themselves.
The UPI ID is kept encrypted (crypto_store, as payouts), shown masked to its owner, and given in full only to the other person of a
chat with an open request, inside the upi:// link. Amount cap: admin setting limits.chatUpiMaxRupees.
"""
import re, secrets
from urllib.parse import urlencode, quote
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from . import crypto_store as C
from .security import current_user
from .ratelimit import write_limit
from .config_resolver import BASE
from .feature_registry import META

router = APIRouter(tags=["chat-upi"])
BASE["features"].setdefault("chatUpi", False); META["chatUpi"] = ("hush", "vibeloop3", "money", [])
VPA = re.compile(r"^[a-zA-Z0-9.\-_]{2,256}@[a-zA-Z]{2,64}$")
NS = "upireq"


def on(db: Session, u: M.User) -> bool:
    from . import realtime
    return realtime.feature(db, u, "chatUpi")

def _need(db: Session, u: M.User):
    if not on(db, u): raise HTTPException(404, "Not available")

def _need_id(db: Session, u: M.User):
    from .realtime import feature
    if not on(db, u) and feature(db, u, "paySellerUpi") is not True: raise HTTPException(404, "Not available")      # a store keeps its UPI ID here too (pay_direct)

def _vpa(u: M.User) -> str | None:
    enc = (u.settings or {}).get("upiIdEnc")
    return C.decrypt(enc) if enc else None


class VpaIn(BaseModel): upiId: str = Field(default="", max_length=320)

@router.get("/me/upi-id")
def my_vpa(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need_id(db, u); v = _vpa(u)
    return {"upiId": C.mask(v) if v else None}

@router.put("/me/upi-id")
def set_vpa(b: VpaIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Save (or with "" remove) the UPI ID people pay you at. Checked for shape only; your UPI app checks the rest."""
    from .private_account import fresh_settings
    _need_id(db, u); v = b.upiId.strip()
    if v and not VPA.match(v): raise HTTPException(400, "That doesn't look like a UPI ID (name@bank)")
    u = fresh_settings(db, u); s = dict(u.settings or {})
    if v: s["upiIdEnc"] = C.encrypt(v.lower())
    else: s.pop("upiIdEnc", None)
    u.settings = s; db.commit()
    return {"upiId": C.mask(v.lower()) if v else None}


class AskIn(BaseModel): amount: int = Field(ge=100, le=10_000_000); note: str = Field(default="", max_length=80)      # paise

@router.post("/conv/{cid}/upi-request")
def ask(cid: str, b: AskIn, u: M.User = Depends(write_limit("upi_request")), db: Session = Depends(get_db)):
    from .routes_chat import MsgIn, get_conv, send_into
    from .routes_meetings import check_words
    from .user_app import limit
    _need(db, u); c = get_conv(db, cid, u)
    if u.id not in c.members: raise HTTPException(404, "Chat not found")
    if c.group or len(c.members) != 2: raise HTTPException(400, "Only in a chat with one person")
    if not _vpa(u): raise HTTPException(409, "Add your UPI ID first")
    cap = limit(db, "limits.chatUpiMaxRupees", 2000, 1, 100000, user=u)
    if b.amount > cap * 100: raise HTTPException(400, f"Up to ₹{cap:,} per request")
    note = b.note.strip()
    if note: check_words(note)
    to = next(i for i in c.members if i != u.id); rid = "upi_" + secrets.token_hex(6)
    db.add(M.KV(ns=NS, key=rid, value={"conv": cid, "from": u.id, "to": to, "amount": b.amount, "note": note, "status": "open", "at": M.now_ms()}))
    return send_into(db, c, MsgIn(text=f"UPI request: ₹{b.amount / 100:,.2f}" + (f" · {note}" if note else "")), u,
                     ref={"upiRequest": {"id": rid, "amount": b.amount, "currency": "INR"}})

def _get(db: Session, rid: str, u: M.User) -> dict:
    r = db.get(M.KV, (NS, rid)); v = (r.value if r else None) or {}
    if not v or u.id not in (v["from"], v["to"]): raise HTTPException(404, "Request not found")
    from .v2common import blocked_between
    from .leaving import gone_for
    other = v["to"] if u.id == v["from"] else v["from"]
    if blocked_between(db, u.id, other) or gone_for(u, db.get(M.User, other)): raise HTTPException(404, "Request not found")
    return v

@router.get("/upi-requests/{rid}")
def request_now(rid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """How a request stands, for its card in the chat: never says paid."""
    _need(db, u); v = _get(db, rid, u); from .handy_live import first_payment
    return {"id": rid, "status": v["status"], "amount": v["amount"], "note": v["note"], "mine": v["from"] == u.id, **first_payment(db, u, v)}

@router.get("/upi-requests/{rid}/link")
def link(rid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """For the payer only, while the request is open: the upi:// link their UPI app opens. Nothing is recorded as paid."""
    _need(db, u); v = _get(db, rid, u)
    if u.id != v["to"]: raise HTTPException(403, "Only the person asked can pay")
    if v["status"] != "open": raise HTTPException(409, f"This request is {v['status']}")
    payee = db.get(M.User, v["from"]); vpa = _vpa(payee) if payee else None
    if not vpa: raise HTTPException(409, "They removed their UPI ID")
    from .handy_live import opened; opened(db, u, rid)      # Slow-down hold (OFF)
    q = {"pa": vpa, "pn": (payee.name or payee.handle or "")[:40], "am": f"{v['amount'] / 100:.2f}", "cu": "INR", "tn": (v["note"] or "LoopVib")[:80]}
    return {"url": "upi://pay?" + urlencode(q, quote_via=quote), "amount": v["amount"], "status": v["status"]}

class SettleIn(BaseModel): status: Literal["settled", "cancelled"]

@router.post("/upi-requests/{rid}/status")
def settle(rid: str, b: SettleIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Only the person who asked closes it: they see the money in their own bank app, we don't."""
    from .kvutil import kv_lock
    _need(db, u); v = _get(db, rid, u)
    if u.id != v["from"]: raise HTTPException(403, "Only the person who asked can close it")
    r = kv_lock(db, NS, rid); val = dict(r.value)
    if val["status"] != "open": raise HTTPException(409, f"This request is {val['status']}")
    val.update(status=b.status, closedAt=M.now_ms()); r.value = val; db.commit()
    return {"id": rid, "status": b.status}


# ---- next phase 28 splitBill (owner yes 21 Dec; features.splitBill OFF, with chatUpi): a bill split in a GROUP chat ----
# One ordinary request per other member (the same rows, links and closing as above), tied by "split". No money moves through LoopVib.
# A payer may say they paid ("marked paid", their own word, never a bank check); only the person who asked marks a share settled.
class SplitIn(BaseModel):
    total: int = Field(ge=100, le=10_000_000); note: str = Field(default="", max_length=80)
    shares: dict[str, int] | None = None      # paise per member; None = equal, the asker's own share included

@router.post("/conv/{cid}/upi-split")
def split(cid: str, b: SplitIn, u: M.User = Depends(write_limit("upi_request")), db: Session = Depends(get_db)):
    from .realtime import feature
    from .routes_chat import MsgIn, get_conv, send_into
    from .routes_meetings import check_words
    from .user_app import limit
    _need(db, u)
    if feature(db, u, "splitBill") is not True: raise HTTPException(404, "Not available")
    c = get_conv(db, cid, u)
    if u.id not in c.members or not c.group: raise HTTPException(400, "Splitting is for group chats")
    if not _vpa(u): raise HTTPException(409, "Add your UPI ID first")
    others = [m for m in c.members if m != u.id]
    if not others or len(others) > 50: raise HTTPException(400, "A split is for 2 to 51 people")
    if b.shares is None:
        n = len(others) + 1; each = b.total // n; shares = {m: each for m in others}
    else:
        if set(b.shares) - set(others) or any(v < 100 for v in b.shares.values()): raise HTTPException(400, "Each share is for a member, at least ₹1")
        if sum(b.shares.values()) > b.total: raise HTTPException(400, "The shares add up to more than the total")
        shares = dict(b.shares)
    cap = limit(db, "limits.chatUpiMaxRupees", 2000, 1, 100000, user=u)
    if any(v > cap * 100 for v in shares.values()): raise HTTPException(400, f"Up to ₹{cap:,} per person")
    note = b.note.strip()
    if note: check_words(note)
    sid = "spl_" + secrets.token_hex(6); now = M.now_ms()
    for m, amt in shares.items():
        db.add(M.KV(ns=NS, key="upi_" + secrets.token_hex(6), value={"conv": cid, "from": u.id, "to": m, "amount": amt, "note": note, "status": "open", "at": now, "split": sid}))
    db.add(M.KV(ns=NS, key=sid, value={"conv": cid, "from": u.id, "total": b.total, "note": note, "at": now, "members": list(shares)}))
    return send_into(db, c, MsgIn(text=f"Split bill: ₹{b.total / 100:,.2f}" + (f" · {note}" if note else "")), u, ref={"upiSplit": {"id": sid, "total": b.total, "currency": "INR"}})

def _parts(db: Session, sid: str) -> list[tuple[str, dict]]:
    from sqlalchemy import select
    return [(r.key, r.value) for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like("upi_%"), M.KV.value["split"].as_string() == sid))]

@router.get("/upi-splits/{sid}")
def split_now(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The split card: each share, open / marked paid / settled / cancelled. Only members of the chat see it."""
    from .routes_chat import get_conv
    _need(db, u); r = db.get(M.KV, (NS, sid)); v = (r.value if r else None) or {}
    if not v: raise HTTPException(404, "Not found")
    c = get_conv(db, v["conv"], u)
    if u.id not in c.members: raise HTTPException(404, "Not found")
    rows = [{"id": k, "to": x["to"], "amount": x["amount"], "status": x["status"], "markedPaid": bool(x.get("markedPaid")), "mine": x["to"] == u.id} for k, x in _parts(db, sid)]
    return {"id": sid, "total": v["total"], "note": v["note"], "asker": v["from"], "iAsked": v["from"] == u.id, "items": rows, "settled": sum(1 for x in rows if x["status"] == "settled")}

@router.post("/upi-requests/{rid}/marked-paid")
def marked_paid(rid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The payer's own word that they paid their share, shown as "marked paid" until the asker settles it."""
    from .kvutil import kv_lock
    _need(db, u); v = _get(db, rid, u)
    if u.id != v["to"]: raise HTTPException(403, "Only the person asked can mark it")
    r = kv_lock(db, NS, rid); val = dict(r.value)
    if val["status"] != "open": raise HTTPException(409, f"This request is {val['status']}")
    val["markedPaid"] = M.now_ms(); r.value = val; db.commit()
    return {"id": rid, "status": val["status"], "markedPaid": True}
