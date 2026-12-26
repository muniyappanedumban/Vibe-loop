"""Quotations in a Hush business chat (owner 19 Dec via vibeloop1, from vibeloop8's list; features.bizQuotes OFF). The only missing part of the
Hush storefront: catalogue (biz_shop /me/catalogue), leads (biz_inbox), staff roles (biz_access), orders and GST papers (shop_papers) were already there.
  POST /conv/{cid}/quotes          a business account sends a priced quotation in its 1:1 chat: lines, GST rate, valid days, a note
  GET  /quotes/{qid}               either side of that chat reads it
  POST /quotes/{qid}/answer {yes}  the customer accepts or declines while it is still valid; the answer is a message in the same chat
Amounts are whole paise. GST is shown CGST + SGST (half each), as on an intra-state bill; the GST bill itself comes from the order, never from here.
Nothing is paid or ordered by a quotation."""
import secrets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import biz_tools as BT, models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit
from .security import current_user

BASE["features"].setdefault("bizQuotes", False); META["bizQuotes"] = ("chat", "vibeloop4", "normal", [])
router = APIRouter(tags=["business-chat"])
NS, DAY, GST = "bizquote", 86_400_000, (0, 5, 12, 18, 28, 40)


class LineIn(BaseModel):
    title: str = Field(min_length=1, max_length=80); qty: int = Field(ge=1, le=100000); paise: int = Field(ge=0, le=10_000_000_00); productId: str | None = Field(default=None, max_length=40)

class QuoteIn(BaseModel):
    lines: list[LineIn] = Field(min_length=1, max_length=30); gstPct: int = 0; validDays: int = Field(default=7, ge=1, le=60); note: str = Field(default="", max_length=300)

def totals(lines: list[dict], gst: int) -> dict:
    sub = sum(x["qty"] * x["paise"] for x in lines); tax = round(sub * gst / 100); half = tax // 2
    return {"subtotal": sub, "cgst": half, "sgst": tax - half, "total": sub + tax}

def _get(db: Session, qid: str, u: M.User) -> tuple[dict, M.KV]:
    r = db.get(M.KV, (NS, qid)); v = r.value if r is not None and isinstance(r.value, dict) else None
    if not v or u.id not in (v["shop"], v["buyer"]): raise HTTPException(404, "Quotation not found")
    return v, r

def view(v: dict, now: int) -> dict:
    return {**{k: v[k] for k in ("id", "lines", "gstPct", "note", "at", "until", "status")}, **totals(v["lines"], v["gstPct"]),
            "open": v["status"] == "sent" and now < v["until"]}

@router.post("/conv/{cid}/quotes")
def send(cid: str, b: QuoteIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    from .routes_chat import MsgIn, get_conv, send_into
    BT._need(db, u, "bizQuotes"); c = get_conv(db, cid, u)
    if c.group or len(c.members or []) != 2: raise HTTPException(400, "Quotations go in a chat with one customer")
    if b.gstPct not in GST: raise HTTPException(400, "GST rate: 0, 5, 12, 18, 28 or 40")
    for x in b.lines:
        if x.productId:
            p = db.get(M.Product, x.productId)
            if not p or p.creator_id != u.id: raise HTTPException(400, "Pick items from your own catalogue")
    now = M.now_ms(); qid = "qt_" + secrets.token_hex(8); buyer = next(m for m in c.members if m != u.id)
    v = {"id": qid, "shop": u.id, "buyer": buyer, "conv": c.id, "lines": [x.model_dump() for x in b.lines], "gstPct": b.gstPct, "note": b.note.strip(),
         "at": now, "until": now + b.validDays * DAY, "status": "sent"}
    db.add(M.KV(ns=NS, key=qid, value=v)); db.flush()
    t = totals(v["lines"], b.gstPct)
    send_into(db, c, MsgIn(text=f"Quotation: ₹{t['total'] / 100:,.2f} incl. GST, valid {b.validDays} days"), u, ref={"quote": {"id": qid}})
    return view(v, now)

@router.get("/quotes/{qid}")
def one(qid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not BT._on(db, u, "bizQuotes"): raise HTTPException(404, "Not available")
    v, _ = _get(db, qid, u); return view(v, M.now_ms())

class AnswerIn(BaseModel): yes: bool

@router.post("/quotes/{qid}/answer")
def answer(qid: str, b: AnswerIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    from .routes_chat import MsgIn, get_conv, send_into
    if not BT._on(db, u, "bizQuotes"): raise HTTPException(404, "Not available")
    v, r = _get(db, qid, u); now = M.now_ms()
    if u.id != v["buyer"]: raise HTTPException(403, "Only the customer answers a quotation")
    if v["status"] != "sent": raise HTTPException(409, "Already answered")
    if now >= v["until"]: raise HTTPException(409, "This quotation has expired")
    v = {**v, "status": "accepted" if b.yes else "declined", "answeredAt": now}; r.value = v
    send_into(db, get_conv(db, v["conv"], u), MsgIn(text="Quotation accepted" if b.yes else "Quotation declined"), u, ref={"quote": {"id": qid}})
    return view(v, now)
