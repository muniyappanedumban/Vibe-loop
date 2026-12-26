"""Who may make which ad (owner 26 Dec, ads text §1, §2 and §17). adsByAccount, OFF: everybody as before.
One table: nine kinds of account x free ads / paid ads, with limits of their own for free ads.
  GET|PUT /admin/ads/who
A person can be several kinds at once (a verified creator with a paid plan). One "no" of any of their kinds decides; else one "yes"; else free ads are closed and paid ads stay open.
Limits: the largest one among their kinds that say yes; a kind without its own uses the general rule of free ads. A paid plan opens free ads only when staff say so in its line."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import ads_sets as SETS, models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm

KEY, NAME = "adsByAccount", "who"
BASE["features"].setdefault(KEY, False); META[KEY] = ("glow", "vibeloop4", "normal", ["adsManager"])
router = APIRouter(tags=["ads-who"]); READ, WRITE = perm("adreview"), perm("config")
# from the most special to everybody: the first one that fits names the account
KINDS = (("staff", "LoopVib staff", "People who work in this admin panel"),
         ("special", "Special-edition creator", "Has a running special edition as a creator (People > Special accounts)"),
         ("partner", "Brand partner", "Has a running special edition as a brand, partner or ambassador"),
         ("business", "Business", "Its business account was checked by us, or it is an organisation account"),
         ("creator", "Creator", "Uses a professional account"),
         ("verified", "Verified", "Has the verified tick"),
         ("paid_plan", "Paid plan", "Has a running paid plan"),
         ("free_plan", "Free plan", "Has no paid plan"),
         ("person", "Every person", "Everybody, whatever else they are"))
IDS = tuple(k for k, _, _ in KINDS); NAMES = {k: n for k, n, _ in KINDS}
LIMITS = {"perMonth": (0, 1000), "running": (1, 100), "days": (1, 90), "viewsADay": (0, 10_000_000)}      # 0 = no limit, where 0 is allowed


def on(db: Session, u: M.User | None = None) -> bool:
    from .realtime import feature
    return feature(db, u, KEY) is True

def kinds(db: Session, u: M.User, adv=None) -> list[str]:
    from .config_resolver import plan_of
    from .perms import is_staff
    from .routes_account_mode import account_mode
    from .special_accounts import running
    ed = {v.get("kind") for v, _ in running(db, u)}; mode = account_mode(db, u)
    has = {"staff": is_staff(u), "special": "creator" in ed, "partner": bool(ed & {"brand", "partner", "ambassador"}), "business": mode == "organisation" or bool(adv and adv.status == "verified"),
           "creator": mode == "professional", "verified": bool(u.verified), "paid_plan": (p := bool(plan_of(db, u))), "free_plan": not p, "person": True}
    return [k for k in IDS if has[k]]

def table(db: Session) -> dict: return SETS.load(db, NAME, {})

def says(db: Session, ks: list[str], what: str) -> bool:
    """what: free | paid. The switch is the caller's question; here only the table is read."""
    t = table(db); got = {(t.get(k) or {}).get(what) for k in ks}
    return False if "no" in got else True if "yes" in got else what == "paid"

def limits(db: Session, ks: list[str], general: dict) -> dict:
    """The general rules of free ads with this account's own numbers in them."""
    t = table(db); out = dict(general)
    for k in LIMITS:
        own = [n for x in ks if (t.get(x) or {}).get("free") == "yes" and isinstance(n := ((t.get(x) or {}).get("limits") or {}).get(k), int)]
        if own: out[k] = 0 if 0 in own else max(own)
    return out

def paid_ok(db: Session, u: M.User, adv=None) -> bool: return not on(db, u) or says(db, kinds(db, u, adv), "paid")

def must_paid(db: Session, adv) -> None:
    """Before a paid campaign is made, sent or started again. The business owner's account counts, whoever of the team presses."""
    own = db.get(M.User, adv.owner_id)
    if own and not paid_ok(db, own, adv): raise HTTPException(403, "Paid ads aren't open for your kind of account")


class LimitsIn(BaseModel):
    perMonth: int | None = Field(None, ge=0, le=1000); running: int | None = Field(None, ge=1, le=100); days: int | None = Field(None, ge=1, le=90); viewsADay: int | None = Field(None, ge=0, le=10_000_000)
class LineIn(BaseModel): free: Literal["yes", "no", ""] = ""; paid: Literal["yes", "no", ""] = ""; limits: LimitsIn = Field(default_factory=LimitsIn)
class WhoIn(SETS.Saved): kinds: dict[Literal[IDS], LineIn]      # type: ignore[valid-type]

def _page(db: Session) -> dict:
    p = SETS.page(db, NAME, {}); t = p.pop("settings"); empty = LineIn().model_dump()
    return {**p, "on": on(db), "kinds": [{"id": k, "name": n, "line": w, **empty, **(t.get(k) or {})} for k, n, w in KINDS], "limits": {k: {"min": a, "max": b} for k, (a, b) in LIMITS.items()}}

@router.get("/admin/ads/who")
def get_who(a: M.User = Depends(READ), db: Session = Depends(get_db)): return _page(db)

@router.put("/admin/ads/who")
def put_who(b: WhoIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """The whole table. A kind that isn't named says nothing."""
    SETS.save(db, a, NAME, {}, {k: {**x.model_dump(), "limits": x.limits.model_dump(exclude_none=True)} for k, x in b.kinds.items()}, b); return _page(db)
