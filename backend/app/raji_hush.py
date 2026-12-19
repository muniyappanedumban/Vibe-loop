"""RAJI inside Hush (owner 19 Dec, conversational commerce). features.rajiHush OFF (needs rji); OFF = 404 on the route.
Extends RAJI, no second engine: no model is asked here. A question is answered only from real rows found through an
ALLOWLIST of search_all finders (each keeps its own visibility rules); RAJI never reads tables freely.
  POST /rji/hush/find {q, kind?}  -> {cards, found, say}
Rules: answer what is asked; nothing invented; nothing found -> say so; unknown kind -> one clarifying question.
Cards are organic only: ads never enter (Sponsored stays in its own labelled place). Private chats are never searched.
Actions on a card go through raji_yes (one clear yes, with a receipt); nothing is sent, paid or booked from here."""
import re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from . import models as M
from .security import current_user

BASE["features"].setdefault("rajiHush", False); META["rajiHush"] = ("rji", "vibeloop10", "medium", ["rji"])
router = APIRouter(tags=["rji-ai"])

# kind -> (search_all category, card type). Only these are ever searched.
TOOLS = {"product": ("products", "product"), "business": ("businesses", "business"), "job": ("jobs", "job"), "helper": ("helpers", "booking"),
         "order": ("orders", "order"), "service": ("services", "business"), "offer": ("offers", "business")}
WORDS = {"product": r"buy|product|price of|shop", "job": r"job|work|vacanc|hiring", "helper": r"helper|cook|maid|guide|home help",
         "order": r"my order|order\s*#?\w*\d", "business": r"business|store|shop near", "service": r"service|repair|plumber|electrician", "offer": r"offer|discount|deal"}
KEY = {"product": "rajiShopping", "business": "rajiShopping", "service": "rajiShopping", "offer": "rajiShopping", "job": "rajiJobs", "order": "rajiOrders"}
NOT_FOUND = "I found nothing for that in LoopVib. I won't guess: try other words or another kind."
ASK = "What are you looking for: a product, a business, a job, a home helper, a service, an offer or one of your orders?"


class FindIn(BaseModel):
    q: str = Field(min_length=1, max_length=80); kind: str = Field("", max_length=20)


def guess(q: str) -> str | None:
    hit = [k for k, w in WORDS.items() if re.search(w, q, re.I)]
    return hit[0] if len(hit) == 1 else None


def find(db: Session, u: M.User, q: str, kind: str) -> dict:
    from .search_all import finders
    from .routes_search2 import norm
    k = kind or guess(q)
    if k not in TOOLS: return {"cards": [], "found": False, "say": ASK, "ask": list(TOOLS)}
    try: from .raji_commerce_switches import raji_need      # vibeloop9's per-kind switches (404 when off, held or limited); absent before the join
    except ImportError: raji_need = None
    if raji_need and KEY.get(k): raji_need(db, u, KEY[k])
    cat, card = TOOLS[k]; text = norm(q)[:60]
    rows = finders()[cat](db, u, text, 5) if text else []
    cards = [{"type": card, "kind": k, **r} for r in rows if not r.get("label")]      # a row with a label (Sponsored) never becomes a RAJI card
    return {"cards": cards, "found": bool(cards), "say": "" if cards else NOT_FOUND}


@router.post("/rji/hush/find")
def hush_find(b: FindIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .rji_ai import on_for
    from .realtime import feature
    if not on_for(db, u) or feature(db, u, "rajiHush") is not True: raise HTTPException(404, "Not available")
    from .ratelimit import enforce_write
    enforce_write("search", u.id, "", db, u)
    return find(db, u, b.q, b.kind)
