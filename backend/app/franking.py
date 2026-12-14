"""L1531 message franking on reports (features.messageFranking, OFF).

Sealed Hush messages stay sealed; this only lets a person PROVE to staff what someone sent them, if they choose to report it.
  sender:   picks a fresh 32-byte franking key fk, puts {t: text, fk} INSIDE the sealed box and sends fc = HMAC-SHA512(fk, text)
            in the clear (enc.fc). fc says nothing about the text without fk.
  server:   binds fc to who sent it, in which chat, which message, when: enc.ft = MAC("hush.franking", fc|sender|chat|msg|at).
  reporter: opens the box, so knows text and fk; reports by sending them. The server checks HMAC(fk, text) == fc and its own ft:
            if both hold, the sender really sent exactly this text. A forged text, a forged fk or a message moved to another chat fails.
Staff see the proven text only on that report. Nothing is decrypted by the server, and nothing is ever proven unless the reporter shares it.
"""
import base64, hashlib, hmac
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .security import current_user
from .db import get_db
from .hmac_keys import mac, macs
from .perms import perm

router = APIRouter()
LABEL = "hush.franking"
NS = "frankproof"

def _bind(fc: str, sender: str, cid: str, mid: str, at: int) -> bytes: return f"{fc}|{sender}|{cid}|{mid}|{at}".encode()

def stamp(db: Session, u: M.User, m) -> None:
    """After a sealed message is stored: the server's tag binding its commitment to sender, chat, message and time. Switch OFF: fc is dropped."""
    from .realtime import feature
    enc = m.enc if isinstance(m.enc, dict) else None
    if not enc or not enc.get("fc"): return
    if not feature(db, u, "messageFranking"): m.enc = {k: v for k, v in enc.items() if k != "fc"}; return
    db.flush(); m.enc = {**enc, "ft": mac(LABEL, _bind(enc["fc"], m.sender, m.conv_id, m.id, int(m.at)))}

def commitment(fk: bytes, text: str) -> str: return base64.b64encode(hmac.new(fk, text.encode(), hashlib.sha512).digest()).decode()

class FrankIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000); fk: str = Field(pattern=r"^[A-Za-z0-9+/]{43}=$"); reason: str = Field(default="", max_length=120)

@router.post("/conv/{cid}/messages/{mid}/report-proven")
def report_proven(cid: str, mid: str, b: FrankIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    from .routes_chat import get_conv
    from .leaving import gone_for
    if not feature(db, u, "messageFranking"): raise HTTPException(403, "Proven reports are switched off")
    c = get_conv(db, cid, u); m = db.get(M.ChatMsg, mid)
    if not m or m.conv_id != c.id or m.sender == u.id or getattr(m, "deleted", False): raise HTTPException(404, "Message not found")
    if gone_for(u, db.get(M.User, m.sender)): raise HTTPException(404, "Message not found")
    enc = m.enc if isinstance(m.enc, dict) else {}
    if not enc.get("fc") or not enc.get("ft"): raise HTTPException(409, "This message can't be proven: it was sent without proof. Report the person instead.")
    fc_ok = hmac.compare_digest(commitment(base64.b64decode(b.fk), b.text), enc["fc"])
    ft_ok = any(hmac.compare_digest(t, enc["ft"]) for t in macs(LABEL, _bind(enc["fc"], m.sender, m.conv_id, m.id, int(m.at))))
    if not (fc_ok and ft_ok): raise HTTPException(400, "That text doesn't match what was sent. Nothing was reported.")
    from .report_target import well_formed
    r = M.Report(reporter_id=u.id, target=well_formed(f"msg:{m.id}"), reason=(b.reason or "Proven message")[:120], reason_code="proven"); db.add(r); db.flush()
    db.add(M.KV(ns=NS, key=f"{r.id}:{m.sender}:{u.id}", value={"text": b.text, "sender": m.sender, "conv": c.id, "msg": m.id, "at": int(m.at)}))
    from .security import audit; audit(db, u.handle, "report.proven", f"msg:{m.id}")
    db.commit(); return {"id": r.id, "status": r.status, "proven": True}

@router.get("/admin/reports/{rid}/proof")
def proof(rid: str, a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    """Staff: the text a reporter proved, for that report only (every look is audited)."""
    from sqlalchemy import select
    row = db.execute(select(M.KV).where(M.KV.ns == NS, M.KV.key.like(f"{rid}:%"))).scalars().first()
    if not row: raise HTTPException(404, "No proof on this report")
    from .security import audit; audit(db, a.handle, "report.proof_read", rid); db.commit()
    return {"report": rid, "proven": True, **row.value}
