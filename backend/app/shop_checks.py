"""Checks when somebody opens a store, and a warning when a price jumps (owner's list of 27 Dec, section 4; three switches, all OFF).

shopContact    who LoopVib may call about a store: name, what they do there, phone, e-mail. Kept encrypted in the store's settings. Staff see it on the Sellers desk, buyers never. A store
               can't be sent or opened without it. Staff also see other stores with the same details, and can ask for papers from the same desk (the ask itself is shop_paper_rules' own).
storeJoinStop  no new stores: everywhere, in the places where the admin turns it on (Places), or only for some kinds. Stores that were sent or are open go on.
priceJump      a price that moves by the admin's percent or more: the store is asked once more, and the product waits in a list for staff. The number is 0 until the admin sets it: no warning."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_put
from .pii import bidx
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["shop"]); WRITE = write_limit("shop"); ST = S.ShopStore; JUMP = "shopjump"
for _k, _v in {"shopContact": ("Contact person and sign-up checks", "A new store names who we may call. Staff see it, see stores with the same details, and ask for papers.", "Who sells"),
               "storeJoinStop": ("No new stores", "Nobody can send a new store, in the places you choose or for some kinds. Open stores go on.", "Who sells"),
               "priceJump": ("Warning when a price jumps", "A store is asked again when a price moves a lot, and staff see it in a list.", "Who sells")}.items():
    SA.PARTS.setdefault(_k, _v); BASE["features"].setdefault(_k, False); META.setdefault(_k, ("core", "vibeloop14", "normal", [SA.MASTER]))
B.NUMBERS["priceJumpPct"] = (0, 0, 1000, "Price warning: percent up or down within a day from which a store is asked again (0: no warning)")
ROLES = {"owner": "Owner", "partner": "Partner", "manager": "Manager", "other": "Somebody else"}


# ---------------------------------------------------------------- who we may call
class ContactIn(BaseModel):
    name: str = Field(min_length=2, max_length=80); role: Literal["owner", "partner", "manager", "other"]; phone: str = Field(pattern=r"^[6-9]\d{9}$"); email: str = Field("", max_length=120, pattern=r"^([^@\s]+@[^@\s]+\.[^@\s]+)?$")

def contact(s: S.ShopStore) -> dict | None:
    v = B.choices(s).get("contact"); return B.unseal(v["body"]) if isinstance(v, dict) and v.get("body") else None

@router.get("/shop/stores/{sid}/contact")
def get_contact(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid, "owner"); B.need(db, u, "shopContact", s); return {"contact": contact(s)}

@router.put("/shop/stores/{sid}/contact")
def put_contact(sid: str, b: ContactIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid, "owner", lock=True); B.need(db, u, "shopContact", s)
    if s.state in ("blocked", "closed"): raise HTTPException(409, "This store can't be changed now")
    v = {"name": b.name.strip(), "role": b.role, "phone": b.phone, "email": b.email.strip().lower()}
    if len(v["name"]) < 2: raise HTTPException(422, "Write the name of the person")
    s.settings = {**(s.settings or {}), "contact": {"body": B.seal(v), "key": bidx("phone", b.phone)}}; audit(db, u.handle, "shop.store.contact", sid); db.commit(); return {"contact": v}

def given(db: Session, uid: str, rows: list[dict]) -> list[dict]:
    """The contact in the owner's own copy of their data."""
    have = {s.id: c for s in db.scalars(select(ST).where(ST.owner_id == uid)) if (c := contact(s))}; return [{**r, **({"contact": have[r["id"]]} if r.get("id") in have else {})} for r in rows]

def _missing(db: Session, s: S.ShopStore) -> str | None: return "Say who we may call about the store" if SA.live(db, "shopContact") and SA.open_at(db, "shopContact", s.state_code or None, s.district or None, s.id) and not contact(s) else None

def same(db: Session, s: S.ShopStore) -> list[tuple[str, str]]:
    """Other stores with the same details. Only a hint for staff: a family can have two stores, and a market has one address."""
    from .trust_models import TrustDoc
    say = []; low = lambda c: func.lower(func.trim(c)); other = (ST.id != s.id, ST.state != "closed")  # noqa: E731
    def look(what: str, *w) -> None:
        if n := list(db.scalars(select(ST).where(*other, *w).order_by(ST.at, ST.id).limit(5))): say.append((what, ", ".join(f"{x.name} ({x.id})" for x in n)))
    if key := (B.choices(s).get("contact") or {}).get("key"): look("Same phone", ST.settings["contact"]["key"].as_string() == key)
    if s.pin and s.address.strip(): look("Same address", ST.pin == s.pin, low(ST.address) == s.address.strip().lower())
    if s.pin and s.name.strip(): look("Same name in this PIN code", ST.pin == s.pin, low(ST.name) == s.name.strip().lower(), ST.owner_id != s.owner_id)
    if s.site_url: look("Same website", low(ST.site_url) == s.site_url.lower(), ST.owner_id != s.owner_id)
    mine = [x for x in db.scalars(select(TrustDoc.number_bidx).where(TrustDoc.user_id == s.owner_id, TrustDoc.status != "withdrawn", TrustDoc.number_bidx.is_not(None)))]
    if mine: look("Same PAN or GST number", ST.owner_id != s.owner_id, ST.owner_id.in_(select(TrustDoc.user_id).where(TrustDoc.number_bidx.in_(mine), TrustDoc.status != "withdrawn")))
    return say

def facts(db: Session, s: S.ShopStore) -> list[list]:
    """Lines for the Sellers desk."""
    if not SA.live(db, "shopContact"): return []
    c = contact(s); return [["Who we may call", ROLES[c["role"]] if c else "", ", ".join(x for x in (c["name"], c["phone"], c["email"]) if x) if c else "not given yet"], *([what, "Another store has it too. Only a hint", x] for what, x in same(db, s))]


# ---------------------------------------------------------------- papers asked at the Sellers desk
def paper_button(db: Session, a: M.User, s: S.ShopStore) -> list[dict]:
    if not SA.live(db, "shopContact") or s.state not in ("waiting", "refused"): return []
    from .shop_paper_rules import _choices, _f
    return [{"key": "papers", "name": "Ask for a paper", "fields": [_f("paper", "Paper", "choice", True, choices=_choices(db)), _f("name", "Name of a new paper", note="Only for a new paper"), _f("why", "Why", must=True, note="The store reads it"), _f("until", "Until which day", "date", True)]}]

def ask_paper(db: Session, a: M.User, s: S.ShopStore, reason: str, v: dict) -> dict:
    """The paper goes on the person's own list of asked papers; the store goes back to its owner, who sends it again with the paper."""
    from .shop_paper_rules import decide
    decide(db, a, s.id, "more", reason, v); db.flush(); from .shop_paper_rules import _one
    said = max((g for g in _one(db, s.owner_id).values() if g.get("store") == s.id), key=lambda g: g["at"]); s.state = "refused"; s.reason = f"We need a paper: {said['name']}. {said['why']}"[:300]; s.decided_at = M.now_ms(); return {"said": "Asked. The store sends itself again when the paper is there"}


def lack(db: Session, s: S.ShopStore, papers: list[dict]) -> dict | None:
    """A paper asked at the desk has a last day, but a store that isn't open yet is not sent again without it."""
    return next((p for p in papers if p.get("ask") and p["how"] == "needed" and p["state"] in ("missing", "again", "ended")), None) if s.state == "refused" and SA.live(db, "shopContact") else None


# ---------------------------------------------------------------- no new stores
def _kinds_shut(db: Session) -> list[str]:
    r = db.get(M.KV, ("shop", "joinStop")); return [x for x in ((r.value or {}).get("kinds") or [] if r and isinstance(r.value, dict) else []) if isinstance(x, str)]

def may_join(db: Session, u: M.User, kind: str = "", state: str = "", district: str = "") -> None:
    """Asked when a store is made and when it is sent. With kinds chosen, only those are stopped."""
    if not SA.live(db, "storeJoinStop") or not SA.open_at(db, "storeJoinStop", state or None, district or None): return
    kinds = _kinds_shut(db)
    if not kinds or kind in kinds: raise HTTPException(409, "We take no new stores of this kind now" if kinds else "We take no new stores here now" if state else "We take no new stores now")

def settings(db: Session) -> list[dict]:
    return [{"key": "noKinds", "name": "No new stores of these kinds", "note": "Codes with a comma, like street, kitchen. Empty: all kinds. It works while the switch No new stores is on", "kind": "text", "value": ", ".join(_kinds_shut(db))}] if SA.live(db, "storeJoinStop") else []
def save(db: Session, v: dict) -> None:
    from .shop_kinds_start import STORES
    want = list(dict.fromkeys(x.strip().lower() for x in str(v.get("noKinds") or "").split(",") if x.strip())); known = [k["id"] for k in STORES]
    if bad := [x for x in want if x not in known]: raise HTTPException(422, f"Unknown kind: {bad[0][:40]}. The kinds are {', '.join(known)}")
    kv_put(db, "shop", "joinStop", {"kinds": want})


# ---------------------------------------------------------------- a price that jumps
def rs(n: int) -> str: return f"₹{n / 100:,.2f}"
def _far(db: Session, s: S.ShopStore, pid: str, vid: str, old: int, new: int) -> tuple[int, int] | None:
    """(the price it moved from, percent) when it is as far as the admin's number. Every price of the last day counts, so many small steps are one jump."""
    if not old or not new or old == new or not SA.live(db, "priceJump") or not SA.open_at(db, "priceJump", s.state_code or None, s.district or None, s.id): return None
    most = B.rule(db, "priceJumpPct", s)
    if not most: return None
    T = S.ShopPrice; w = (T.product_id == pid, T.variant_id == vid); day = M.now_ms() - B.DAY; first = db.scalar(select(T.price).where(*w, T.at < day).order_by(T.at.desc(), T.id.desc()).limit(1))      # what it cost when the day began
    seen = [old, *(x for x in (first, *db.scalars(select(T.price).where(*w, T.at >= day))) if x)]
    was = max(seen, key=lambda x: abs(new - x) / x); pct = abs(new - was) * 100 / was; return (was, int(pct)) if pct >= most else None

def jumped(db: Session, s: S.ShopStore, pid: str, name: str, old: int | None, new: int | None, sure: bool, vid: str = "") -> None:
    """Asked before a new price is kept. sure: the store saw the question, or nobody can be asked (the price came from its own page)."""
    if not (far := _far(db, s, pid, vid, old or 0, new or 0)): return
    was, pct = far
    if not sure: raise HTTPException(409, {"code": "price_jump", "message": f"{name}: the price goes from {rs(was)} to {rs(new)}. That is {pct}% {'more' if new > was else 'less'}. Look at it again", "name": name, "was": was, "now": new, "percent": pct})
    kv_put(db, JUMP, pid, {"was": was, "now": new, "percent": pct, "size": vid, "at": M.now_ms()})

def flagged(): return select(M.KV.key).where(M.KV.ns == JUMP)
def flag(db: Session, pid: str) -> dict | None: r = db.get(M.KV, (JUMP, pid)); return r.value if r else None
def seen(db: Session, pid: str) -> None:
    if r := db.get(M.KV, (JUMP, pid)): db.delete(r)
def tab(db: Session) -> list[tuple]: return [("jump", "Price moved a lot")] if SA.live(db, "priceJump") else []
