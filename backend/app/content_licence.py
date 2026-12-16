"""L1421 / PRD-151 Content licensing terms (vibeloop5, 11 Dec; features.contentLicensing, OFF).
An author picks the terms others may reuse a post under. The list of terms is an admin setting (appcfg/licenceTerms), not hard-coded
in the app: staff can rename a term, rewrite its text or switch it off. A post with no choice is "All rights reserved".
  GET  /posts/{pid}/licence              anyone who can see the post: the terms in force (works with the switch off: the default)
  PUT  /posts/{pid}/licence {term}       the author only; 404 while the switch is off
  GET  /licence-terms                    the terms people may pick now
  GET  /admin/licence-terms              (config.read)
  PUT  /admin/licence-terms {terms, reason} (config.write) audited; "all-rights" can't be removed or switched off
Stored as kv content_licence/<post id> {term, name, text, at}: the wording the author agreed to, kept as it was. Staff rewriting or
switching off a term changes what people can pick from now on, never what a post already chose. Erased with the post's author (erase_extra BY_POST)."""
import re, secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

BASE["features"].setdefault("contentLicensing", False); META["contentLicensing"] = ("glow", "vibeloop5", "normal", [])
router = APIRouter(tags=["content-licence"])
NS, CFG, DEFAULT = "content_licence", "licenceTerms", "all-rights"
STARTING = [
    {"id": "all-rights", "name": "All rights reserved", "text": "Nobody may reuse this without asking me.", "on": True},
    {"id": "credit", "name": "Reuse with credit", "text": "You may reuse this if you name me and link to the post.", "on": True},
    {"id": "credit-no-money", "name": "Reuse with credit, not for money", "text": "You may reuse this with credit, but not to earn money or in ads.", "on": True},
]


def terms(db: Session) -> list[dict]:
    r = db.get(M.KV, ("appcfg", CFG))
    return list((r.value or {}).get("terms") or STARTING) if r else list(STARTING)


def _visible(db: Session, pid: str, u: M.User) -> M.Post:
    p = db.get(M.Post, pid[:40])
    if p is None: raise HTTPException(404, "Post not found")
    from .routes_feed import can_see
    if not can_see(db, p, u): raise HTTPException(404, "Post not found")
    return p


def of(db: Session, pid: str) -> dict:
    by_id = {t["id"]: t for t in terms(db)}
    v = (r.value or {}) if (r := db.get(M.KV, (NS, pid))) else {}
    if v.get("name") and v.get("text"): return {"term": v["term"], "name": v["name"], "text": v["text"]}     # as agreed when picked
    t = by_id.get(DEFAULT) or STARTING[0]
    return {"term": t["id"], "name": t["name"], "text": t["text"]}


@router.get("/posts/{pid}/licence")
def get_licence(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = _visible(db, pid, u)
    return {"postId": p.id, **of(db, p.id)}


@router.get("/licence-terms")
def pickable(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "contentLicensing"): raise HTTPException(404, "Not available")
    return [{k: t[k] for k in ("id", "name", "text")} for t in terms(db) if t.get("on")]


class PickIn(BaseModel): term: str = Field(min_length=1, max_length=40)


@router.put("/posts/{pid}/licence")
def pick(pid: str, b: PickIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "contentLicensing"): raise HTTPException(404, "Not available")
    p = _visible(db, pid, u)
    if p.author_id != u.id: raise HTTPException(403, "Only the author sets the terms")
    t = next((t for t in terms(db) if t["id"] == b.term and t.get("on")), None)
    if t is None: raise HTTPException(422, "Pick one of the terms on offer")
    from .kvutil import kv_put
    kv_put(db, NS, p.id, {"term": t["id"], "name": t["name"], "text": t["text"], "at": M.now_ms()}); db.commit()
    return {"postId": p.id, **of(db, p.id)}


class TermIn(BaseModel):
    id: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=60)
    text: str = Field(min_length=5, max_length=400)
    on: bool = True


class TermsIn(BaseModel):
    terms: list[TermIn] = Field(min_length=1, max_length=20)
    reason: str = Field(min_length=5, max_length=300)


@router.get("/admin/licence-terms")
def admin_terms(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    return {"terms": terms(db)}


@router.put("/admin/licence-terms")
def save_terms(b: TermsIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    ids = [t.id for t in b.terms]
    if any(not re.fullmatch(r"[a-z0-9-]+", i) for i in ids): raise HTTPException(422, "Term ids are lower-case letters, digits and dashes")
    if len(set(ids)) != len(ids): raise HTTPException(422, "Each term id once")
    keep = next((t for t in b.terms if t.id == DEFAULT), None)
    if keep is None or not keep.on: raise HTTPException(422, '"all-rights" is the default for every post: it stays, switched on')
    from .kvutil import kv_put
    kv_put(db, "appcfg", CFG, {"terms": [t.model_dump() for t in b.terms]})
    audit(db, a.handle, "licence_terms.save", f"{','.join(ids)}: {b.reason}"[:300]); db.commit()
    return {"terms": terms(db)}


# ---- M12 (owner 16 Dec): permission with a price. features.contentLicencePaid under contentLicensing, OFF; each person's own off switch too.
#   GET/PUT/DELETE /posts/{pid}/licence-price    the author's own price and words; everybody else reads it when it is open
#   POST /posts/{pid}/licence-asks               {use, pricePaise, note, days}: the first yes, to exactly the words on the screen (409 when they changed meanwhile)
#   GET  /me/licence-asks?side=in|out            what people asked me, what I asked
#   GET  /licence-asks/{aid}                     the written record, for the two of them only
#   POST /licence-asks/{aid}/{step}              yes (the author's yes) · paid (the author has the money: the permission begins) · no · cancel
#   GET/PUT /admin/licence-price                 the most and least an author may ask; no most set = only free permissions; and how many there are, no names
# LoopVib takes, holds and moves no money here and says so; there is no payment door. KV licence_price/<post>, licence_deal/<id>: each record keeps a copy of the
# words both said yes to, so a later change of price or text touches no agreement. When one of the two is erased the other keeps the record without that person.

PAID, PRICE, DEAL, PAID_CFG, DAY, OPEN_MOST = "contentLicencePaid", "licence_price", "licence_deal", "licencePaid", 86_400_000, 20
BASE["features"].setdefault(PAID, False); META[PAID] = ("glow", "vibeloop6", "normal", ["contentLicensing"])
NO_MONEY = "LoopVib takes no money for this. The two of you settle the payment yourselves."
OVER = ("no", "cancelled")


def _paid_on(db: Session, u: M.User | None) -> bool:
    from .feature_center import may
    return may(db, u, "contentLicensing") and may(db, u, PAID)


def _need_paid(db: Session, u: M.User):
    from .adult import is_known_adult
    if not _paid_on(db, u): raise HTTPException(404, "Not available")
    if not is_known_adult(u): raise HTTPException(403, "Agreements about money are for people aged 18 or over")


def bounds(db: Session) -> dict:
    v = (r.value or {}) if (r := db.get(M.KV, ("appcfg", PAID_CFG))) else {}
    return {"leastPaise": int(v.get("leastPaise") or 0), "mostPaise": int(v.get("mostPaise") or 0)}


def _offer(db: Session, pid: str) -> dict | None:
    r = db.get(M.KV, (PRICE, pid)); return dict(r.value) if r and r.value else None


class Words(BaseModel):
    pricePaise: int = Field(ge=0, le=10_000_000_000); note: str = Field(min_length=5, max_length=600); days: int = Field(ge=0, le=3650)      # days 0: no end


class AskIn(Words): use: str = Field(min_length=5, max_length=400)


@router.get("/posts/{pid}/licence-price")
def get_price(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need_paid(db, u); p = _visible(db, pid, u); mine = p.author_id == u.id
    o = _offer(db, p.id) if mine or _paid_on(db, db.get(M.User, p.author_id)) else None
    ask = None if mine else next((r for r in db.scalars(select(M.KV).where(M.KV.ns == DEAL, M.KV.value["buyer"].as_string() == u.id, M.KV.value["post"].as_string() == p.id)) if r.value["state"] not in OVER), None)
    return {"postId": p.id, "mine": mine, "offer": {k: o[k] for k in ("pricePaise", "note", "days")} if o else None, "limits": bounds(db) if mine else None, "myAsk": _view(db, ask, u) if ask else None, "money": NO_MONEY}


@router.put("/posts/{pid}/licence-price")
def set_price(pid: str, b: Words, u: M.User = Depends(write_limit("licence_price")), db: Session = Depends(get_db)):
    _need_paid(db, u); p = _visible(db, pid, u)
    if p.author_id != u.id: raise HTTPException(403, "Only the author sets the price")
    lim = bounds(db)
    if b.pricePaise and not lim["leastPaise"] <= b.pricePaise <= lim["mostPaise"]:
        raise HTTPException(422, f"The price can be ₹{lim['leastPaise'] / 100:,.2f} to ₹{lim['mostPaise'] / 100:,.2f}, or free" if lim["mostPaise"] else "Only free permissions are possible now")
    from .kvutil import kv_put
    kv_put(db, PRICE, p.id, {"pricePaise": b.pricePaise, "note": b.note.strip(), "days": b.days, "at": M.now_ms()}); db.commit(); return get_price(p.id, u, db)


@router.delete("/posts/{pid}/licence-price")
def drop_price(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Closing it always works, also with the switch off. Agreements that were made stay."""
    p = db.get(M.Post, pid[:40])
    if p is None or p.author_id != u.id: raise HTTPException(404, "Post not found")
    if r := db.get(M.KV, (PRICE, p.id)): db.delete(r)
    db.commit(); return {"ok": True}


def _who(db: Session, me: M.User, uid: str | None) -> dict:
    from .leaving import gone_for
    t = db.get(M.User, uid) if uid else None
    return {"id": None, "name": "Somebody who left", "handle": ""} if gone_for(me, t) else {"id": t.id, "name": t.name, "handle": t.handle}


def _view(db: Session, r: M.KV, u: M.User) -> dict:
    v = r.value; now = M.now_ms(); until = v.get("until"); state = "ended" if v["state"] == "active" and until and until <= now else v["state"]; mine = v.get("author") == u.id
    can = {"asked": ["yes", "no"] if mine else ["cancel"], "agreed": ["paid", "cancel"] if mine else ["cancel"]}.get(state, [])
    return {"id": r.key, "side": "in" if mine else "out", "state": state, "postId": v["post"], "use": v["use"], "pricePaise": v["pricePaise"], "note": v["note"], "days": v["days"], "until": until, "author": _who(db, u, v.get("author")),
            "buyer": _who(db, u, v.get("buyer")), "at": {k: v.get(k) for k in ("askedAt", "yesAt", "paidAt", "overAt")}, "can": can, "money": NO_MONEY}


def _tell(db: Session, to: str, title: str, body: str, pid: str):
    db.add(M.Notice(user_id=to, module="social", kind="system", title=title[:200], body=body, route="PostDetail", params={"id": pid}))


@router.post("/posts/{pid}/licence-asks")
def ask(pid: str, b: AskIn, u: M.User = Depends(write_limit("licence_ask")), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    from .leaving import gone_for
    from .v2common import blocked_between
    _need_paid(db, u); p = _visible(db, pid, u); a = db.get(M.User, p.author_id)
    if p.author_id == u.id: raise HTTPException(400, "This is your own post")
    if gone_for(u, a) or blocked_between(db, u.id, p.author_id) or not _paid_on(db, a): raise HTTPException(404, "Not available")
    db.get(M.User, u.id, with_for_update=True)      # two taps at once: one ask
    o = kv_lock(db, PRICE, p.id).value
    if not o: db.rollback(); raise HTTPException(404, "The author doesn't offer this now")
    if (o["pricePaise"], o["note"], o["days"]) != (b.pricePaise, b.note.strip(), b.days): db.rollback(); raise HTTPException(409, "The author changed the price or the words. Look again before you say yes")
    mine = [r for r in db.scalars(select(M.KV).where(M.KV.ns == DEAL, M.KV.value["buyer"].as_string() == u.id)) if r.value["state"] not in OVER]
    if old := next((r for r in mine if r.value["post"] == p.id and _view(db, r, u)["state"] != "ended"), None): out = _view(db, old, u); db.commit(); return out
    if sum(r.value["state"] == "asked" for r in mine) >= OPEN_MOST: raise HTTPException(409, f"You have {OPEN_MOST} questions open. Wait for an answer or take one back")
    r = M.KV(ns=DEAL, key="lic_" + secrets.token_hex(8), value={"post": p.id, "author": p.author_id, "buyer": u.id, "use": b.use.strip(), "pricePaise": o["pricePaise"], "note": o["note"], "days": o["days"], "state": "asked", "askedAt": M.now_ms()})
    db.add(r); _tell(db, p.author_id, "Somebody asks to use your post", "Read what it is for and say yes or no.", p.id); db.flush(); out = _view(db, r, u); db.commit(); return out


@router.get("/me/licence-asks")
def my_asks(side: Literal["in", "out"] = "in", limit: int = Query(50, ge=1, le=100), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Also with the switch off: what was agreed stays readable for the two."""
    rows = db.scalars(select(M.KV).where(M.KV.ns == DEAL, M.KV.value["author" if side == "in" else "buyer"].as_string() == u.id)).all(); rows.sort(key=lambda r: -r.value["askedAt"])
    return {"on": _paid_on(db, u), "items": [_view(db, r, u) for r in rows[:limit]]}


def _mine(db: Session, aid: str, u: M.User, lock: bool = False) -> M.KV:
    r = db.get(M.KV, (DEAL, aid[:40]), with_for_update=lock, populate_existing=True)
    if not r or u.id not in (r.value.get("author"), r.value.get("buyer")): raise HTTPException(404, "Not found")
    return r


@router.get("/licence-asks/{aid}")
def one_ask(aid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _view(db, _mine(db, aid, u), u)


@router.post("/licence-asks/{aid}/{step}")
def step_ask(aid: str, step: Literal["yes", "paid", "no", "cancel"], u: M.User = Depends(write_limit("licence_ask")), db: Session = Depends(get_db)):
    """No and cancel always work; yes and paid need the switch."""
    r = _mine(db, aid, u, lock=True); v = dict(r.value); now = M.now_ms(); done = {"yes": ("agreed", "active"), "paid": ("active",), "no": ("no",), "cancel": ("cancelled",)}[step]
    if v["state"] in done: return _view(db, r, u)      # pressed twice
    if step not in _view(db, r, u)["can"]: raise HTTPException(409, "This can't be done any more")
    if step in ("yes", "paid"): _need_paid(db, u)
    other = v["buyer"] if v["author"] == u.id else v["author"]
    if step == "yes" and _who(db, u, other)["id"] is None: raise HTTPException(409, "The other person has left LoopVib")
    if step == "yes": v |= {"state": "agreed", "yesAt": now}
    if step == "paid" or (step == "yes" and not v["pricePaise"]): v |= {"state": "active", "paidAt": now if v["pricePaise"] else None, "until": now + v["days"] * DAY if v["days"] else None}
    if step in ("no", "cancel"): v |= {"state": done[0], "overAt": now}
    r.value = v
    words = {"agreed": ("The author said yes", "The permission begins when the author has the money."), "active": ("You may use the post now", "The agreed words are kept for both of you."), "no": ("The author said no", "You may not use the post."), "cancelled": ("An agreement about a post was taken back", "The post may not be used.")}[v["state"]]
    if other and _who(db, u, other)["id"]: _tell(db, other, *words, v["post"])
    out = _view(db, r, u); db.commit(); return out


def forget_person(db: Session, uid: str) -> None:
    """Erasure: what was only asked goes; an agreement stays for the other one, without this person, and goes when both have left."""
    for side, free in (("author", "buyer"), ("buyer", "author")):
        for key in sorted(db.scalars(select(M.KV.key).where(M.KV.ns == DEAL, M.KV.value[side].as_string() == uid))):
            r = db.get(M.KV, (DEAL, key), with_for_update=True, populate_existing=True)
            if not r or r.value.get(side) != uid: continue
            if not r.value.get(free) or r.value["state"] not in ("agreed", "active"): db.delete(r)
            else: r.value = {**r.value, side: None}


class BoundsIn(BaseModel):
    leastPaise: int = Field(ge=0, le=10_000_000_000); mostPaise: int = Field(ge=0, le=10_000_000_000); reason: str = Field(min_length=5, max_length=300)


@router.get("/admin/licence-price")
def admin_price(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    from sqlalchemy import func
    st = M.KV.value["state"].as_string()
    return {**bounds(db), "count": {k: n for k, n in db.execute(select(st, func.count()).where(M.KV.ns == DEAL).group_by(st))}, "money": NO_MONEY}


@router.put("/admin/licence-price")
def save_price(b: BoundsIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    if b.mostPaise and b.leastPaise > b.mostPaise: raise HTTPException(422, "The least is above the most")
    from .kvutil import kv_put
    kv_put(db, "appcfg", PAID_CFG, {"leastPaise": b.leastPaise, "mostPaise": b.mostPaise}); audit(db, a.handle, "licence_price.save", f"{b.leastPaise}-{b.mostPaise} paise: {b.reason}"[:300]); db.commit(); return admin_price(a, db)
