"""Help about one ad (owner 26 Dec, ads text §21). adsHelpAsk, OFF.
  POST /business/campaigns/{cid}/ask {what: numbers | money | again | refund, text}
It opens an ordinary help ticket (support_desk.create: its limits, queue, times and first answer) with the campaign attached, so nobody has to describe which ad they mean. No second ticket system.
A refund is asked for here and decided by finance on the campaign's own refund page; nothing is paid back by this route."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import current_user

KEY = "adsHelpAsk"
BASE["features"].setdefault(KEY, False); META[KEY] = ("glow", "vibeloop4", "normal", ["adsManager"])
router = APIRouter(tags=["ads-help"])
WHAT = {"numbers": ("The numbers look wrong", "ads_billing"), "money": ("Money problem", "ads_billing"), "again": ("Look at my ad again", "ads_billing"), "refund": ("Refund", "ads_billing")}


class AskIn(BaseModel): what: Literal[tuple(WHAT)]; text: str = Field(min_length=10, max_length=1500)      # type: ignore[valid-type]

@router.post("/business/campaigns/{cid}/ask")
def ask(cid: str, b: AskIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import support_desk as SD
    from .realtime import feature
    from .routes_advertisers import owned_campaign
    if feature(db, u, KEY) is not True: raise HTTPException(404, "Not found")
    _, c = owned_campaign(db, u, cid); name, cat = WHAT[b.what]
    if b.what in ("refund", "money") and c.pricing == "free": raise HTTPException(400, "Nothing was paid for this ad. Pick another reason")
    for t in db.scalars(select(M.Ticket).where(M.Ticket.reporter_id == u.id, M.Ticket.category == cat, M.Ticket.status.in_(SD.OPEN_STATES)).order_by(M.Ticket.at.desc()).limit(50)):
        k = SD.meta(db, t.id).get("campaign") or {}
        if k.get("id") == cid and k.get("what") == b.what: raise HTTPException(409, f"You asked this already: {t.code}. Write there, so that one person answers all of it")
    v = SD.create(SD.NewIn(module="glow", category=cat, subject=f"{name}: {c.name}"[:120], details=b.text.strip()), req, u, db)
    m = SD.meta(db, v["id"]); m["campaign"] = {"id": c.id, "name": c.name, "what": b.what, "status": c.status, "free": c.pricing == "free"}; SD._save_meta(db, v["id"], m); db.commit()
    return SD.view(db, db.get(M.Ticket, v["id"]))
