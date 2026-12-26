"""Which ad comes first when several fit (owner 26 Dec, ads text §16). adsOrder, OFF: paid (with our own campaigns) first, then a free one, then our small own ads, as built.
  GET|PUT /admin/ads/order
Groups: given = campaigns of our own products and gifts from staff; paid; free; others = our small own ads (routes_ads). Notices from LoopVib have their own place above any ad (announcements), so they are
always first and can't be moved below one. A free ad stands before a paid one only where staff said so on purpose (freeFirst). own: a picture of our own when nothing fits."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import ads_sets as SETS, models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm

KEY, NAME = "adsOrder", "order"
BASE["features"].setdefault(KEY, False); META[KEY] = ("glow", "vibeloop4", "normal", ["adsManager"])
router = APIRouter(tags=["ads-order"]); READ, WRITE = perm("adreview"), perm("config")
GROUPS = {"given": "Ads we give: our own products and gifts", "paid": "Paid ads", "free": "Free ads", "others": "Our small own ads"}
Group = Literal[tuple(GROUPS)]      # type: ignore[valid-type]
DEFAULT = {"order": ["given", "paid", "free", "others"], "freeFirst": False, "own": {"on": False, "title": "", "body": "", "cta": "Learn more", "url": "", "picture": ""}}


def on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, KEY) is True

def lanes(db: Session, cands: list) -> list[tuple[str, list]]:
    """The campaigns that fit, in the order they are asked. Inside a lane the auction (or, for free ads, ads_free.pick) decides."""
    from .ad_pools import is_house
    from .ads_free import is_free
    if not on(db): return [("paid", [c for c in cands if not is_free(c)]), ("free", [c for c in cands if is_free(c)])]
    by: dict = {"given": [], "paid": [], "free": []}
    for c in cands: by["given" if is_house(db, c) or (is_free(c) and (c.creative or {}).get("giftId")) else "free" if is_free(c) else "paid"].append(c)
    return [(k, by[k]) for k in SETS.load(db, NAME, DEFAULT)["order"] if k in by]

def small_first(db: Session, lane: str) -> bool:
    """Do our small own ads stand before this lane?"""
    o = SETS.load(db, NAME, DEFAULT)["order"]; return on(db) and o.index("others") < o.index(lane)

def own_ad(db: Session) -> dict | None:
    """Our own picture when nothing fits. Counted nowhere: it is no campaign."""
    v = SETS.load(db, NAME, DEFAULT)["own"]
    if not on(db) or not v.get("on") or not v.get("title"): return None
    return {"id": "own", "title": v["title"], "body": v["body"], "cta": v["cta"] or "Learn more", "url": v["url"], "mediaUrl": v["picture"] or None, "sponsor": "LoopVib", "label": "From LoopVib"}


class OwnIn(BaseModel):
    on: bool = False; title: str = Field("", max_length=80); body: str = Field("", max_length=200); cta: str = Field("Learn more", max_length=20); url: str = Field("", max_length=300); picture: str = Field("", max_length=200, pattern=r"^(/media/[\w-]+(\.\w+)?)?$")
class OrderIn(SETS.Saved): order: list[Group] = Field(min_length=4, max_length=4); freeFirst: bool = False; own: OwnIn = Field(default_factory=OwnIn)

def _page(db: Session) -> dict: return {**SETS.page(db, NAME, DEFAULT), "on": on(db), "groups": [{"id": k, "name": n} for k, n in GROUPS.items()]}

@router.get("/admin/ads/order")
def get_order(a: M.User = Depends(READ), db: Session = Depends(get_db)): return _page(db)

@router.put("/admin/ads/order")
def put_order(b: OrderIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from .safe_links import need
    if set(b.order) != set(GROUPS): raise HTTPException(400, "Each group stands in the list once")
    if b.order.index("free") < b.order.index("paid") and not b.freeFirst: raise HTTPException(400, "This puts free ads before paid ones. Tick “Free ads may come first” if you want that")
    if b.own.on and (not b.own.title.strip() or not b.own.url.strip()): raise HTTPException(400, "Our own ad needs a headline and a link")
    need(db, b.own.url.strip() or None)
    SETS.save(db, a, NAME, DEFAULT, {"order": list(b.order), "freeFirst": b.freeFirst, "own": {k: v.strip() if isinstance(v, str) else v for k, v in b.own.model_dump().items()}}, b); return _page(db)
