"""LoopVib Business step 4 (owner 14 Dec, preview rows 3, 24, 25): numbers, reviews of a business with the owner's answer, and the customers list.
Three switches, all OFF, all under the Business master: features.bizNumbers, bizReviews (also needs reviews), bizCustomers.

  POST /companies/{id}/tap {what: visit|call|directions|message}   a count for the day; never who
  GET  /org/numbers?days=7|28            the business's own counts                              owner/admin
  GET  /companies/{id}/reviews           stars, count, the list, each with the owner's answer
  POST /companies/{id}/reviews {rating, text}     one per person per business, changed by sending again; not for the business's own people
  PUT  /org/reviews/{rid}/reply {text}   the owner's answer under a review; empty text takes it away      owner/admin
  GET  /org/customers?days=7|30|90       people who wrote to the business in its 1:1 chats: counts and times, never the words

State: reviews are rows of the reviews table (type "business", target = the business), so download and erasure treat them as every other review.
KV biznum (key = business:day, value.owner; counts only, kept 60 days by the reader) and KV bizrev_reply (key = review, value.owner = the business owner)."""
import datetime as dt
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M, models_ads as A
from .security import current_user, audit
from .config_resolver import BASE, resolve as _resolve
from .feature_registry import META
from .kvutil import kv_lock, kv_put
from .ratelimit import write_limit
from .loopvib_business import MASTER

for _k, _deps in (("bizNumbers", [MASTER, "businessPage"]), ("bizReviews", [MASTER, "businessPage", "reviews"]), ("bizCustomers", [MASTER])):
    BASE["features"].setdefault(_k, False); META[_k] = ("business", "vibeloop10", "normal", _deps)

router = APIRouter(tags=["business"])
NUM, REPLY = "biznum", "bizrev_reply"
WHAT = ("visit", "call", "directions", "message")
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
DAY = 86_400_000


def on(db: Session, u: M.User, key: str) -> bool: return _resolve(db, u)["features"].get(key) is True
def need(db: Session, u: M.User, key: str):
    if not on(db, u, key): raise HTTPException(404, "Not available")

def _shown(db: Session, oid: str, u: M.User) -> A.Advertiser:
    """The business, if its page is there for this person (the page's own rules: live, not closed, no block either way)."""
    from . import business_page as BP
    oid = BP.resolve(db, oid, u); adv = db.get(A.Advertiser, oid) if oid else None
    if BP.visible(db, adv, u) is None: raise HTTPException(404, "Business not found")
    return adv

def _mine(db: Session, u: M.User, manage: bool = True) -> A.Advertiser:
    from .routes_org import my_org, _need
    adv, _org, role = my_org(db, u)
    if manage: _need(role)
    return adv

def _day(ms: int | None = None) -> str: return dt.datetime.fromtimestamp((ms or M.now_ms()) / 1000, IST).strftime("%Y%m%d")


# ---------------- numbers ----------------
class TapIn(BaseModel): what: Literal[WHAT]  # type: ignore[valid-type]

@router.post("/companies/{oid}/tap")
def tap(oid: str, b: TapIn, u: M.User = Depends(write_limit("edge")), db: Session = Depends(get_db)):
    """Counts only. The business's own people are not counted, and nothing says who looked."""
    need(db, u, "bizNumbers"); adv = _shown(db, oid, u)
    from .routes_org import _org
    if adv.owner_id == u.id or u.id in _org(db, adv.id)["members"]: return {"ok": True, "counted": False}
    r = kv_lock(db, NUM, f"{adv.id}:{_day()}", {"owner": adv.owner_id, "day": _day()})      # two first taps at once: one row, both counted
    r.value = {**(r.value or {}), b.what: int((r.value or {}).get(b.what, 0)) + 1}; db.commit(); return {"ok": True, "counted": True}

@router.post("/companies/{oid}/message")
def message(oid: str, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    """The page's Message button: opens THE chat of this person and the business's owner. Nothing is sent, and it is no stranger's
    request for the shop (the shop asked for messages by showing the button). Counted as a tap when numbers are on."""
    from . import business_page as BP
    from .leaving import gone_for
    from .routes_chat import open_dm, set_state
    from .routes_trust import assert_not_restricted
    adv = _shown(db, oid, u); owner = db.get(M.User, adv.owner_id)
    if not (BP.page(db, adv.id).get("buttons") or {}).get("message"): raise HTTPException(404, "Not available")
    if not owner or owner.id == u.id: raise HTTPException(400, "That's your own business")
    if _resolve(db, u).get("modules", {}).get("chat") is False: raise HTTPException(404, "Not available")
    assert_not_restricted(u)
    if gone_for(u, owner): raise HTTPException(404, "Business not found")
    c = open_dm(db, u, owner); set_state(c, owner.id, request=False)
    if on(db, u, "bizNumbers"):
        r = kv_lock(db, NUM, f"{adv.id}:{_day()}", {"owner": adv.owner_id, "day": _day()})
        r.value = {**(r.value or {}), "message": int((r.value or {}).get("message", 0)) + 1}
    db.commit(); return {"convId": c.id}

@router.get("/org/numbers")
def numbers(days: int = Query(7), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "bizNumbers"); adv = _mine(db, u)
    if days not in (7, 28): raise HTTPException(422, "days is 7 or 28")
    now = M.now_ms(); keys = [f"{adv.id}:{_day(now - i * DAY)}" for i in range(days)]
    rows = {r.key: r.value or {} for r in db.scalars(select(M.KV).where(M.KV.ns == NUM, M.KV.key.in_(keys))).all()}
    per = [{"day": k.split(":")[-1], **{w: int(rows.get(k, {}).get(w, 0)) for w in WHAT}} for k in reversed(keys)]
    followers = db.scalar(select(func.count()).select_from(M.Edge).where(M.Edge.kind == "bizfollow", M.Edge.target == adv.id)) or 0
    return {"days": days, "total": {w: sum(d[w] for d in per) for w in WHAT}, "perDay": per, "followers": followers,
            "note": "Counts only: how many times, never who. Your own team's visits are not counted."}


# ---------------- reviews of a business ----------------
class ReviewIn(BaseModel): rating: int = Field(ge=1, le=5); text: str = Field(default="", max_length=1000)
class ReplyIn(BaseModel): text: str = Field(default="", max_length=600)

def _with_replies(db: Session, out: dict) -> dict:
    ids = [x["id"] for x in out["items"]]
    got = {r.key: r.value or {} for r in db.scalars(select(M.KV).where(M.KV.ns == REPLY, M.KV.key.in_(ids))).all()} if ids else {}
    for x in out["items"]: x["reply"] = {"text": got[x["id"]]["text"], "at": got[x["id"]]["at"]} if x["id"] in got else None
    return out

@router.get("/companies/{oid}/reviews")
def reviews(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "bizReviews"); adv = _shown(db, oid, u)
    from .routes_reviews import summary
    mine = db.scalar(select(M.Review).where(M.Review.type == "business", M.Review.author_id == u.id, M.Review.target_id == adv.id))
    return {**_with_replies(db, summary(db, u, "business", adv.id)), "mine": {"id": mine.id, "rating": mine.rating, "text": mine.text} if mine else None}

@router.post("/companies/{oid}/reviews")
def review(oid: str, b: ReviewIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    need(db, u, "bizReviews"); adv = _shown(db, oid, u)
    from .routes_reviews import may_write, review_json, upsert
    from .routes_org import _org
    may_write(db, u)
    if adv.owner_id == u.id or u.id in _org(db, adv.id)["members"]: raise HTTPException(400, "You can't review your own business")
    r, new = upsert(db, u, "business", adv.id, b.rating, b.text)
    audit(db, u.handle, "bizreview.create" if new else "bizreview.update", f"{r.id} {adv.id} {b.rating}"); db.commit(); return review_json(db, r)

@router.put("/org/reviews/{rid}/reply")
def reply(rid: str, b: ReplyIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    """The business answers in public, once per review; sending again changes it, empty takes it away."""
    need(db, u, "bizReviews"); adv = _mine(db, u); r = db.get(M.Review, rid)
    if not r or r.type != "business" or r.target_id != adv.id or r.status != "visible": raise HTTPException(404, "Review not found")
    text = b.text.strip(); row = db.get(M.KV, (REPLY, rid))
    if not text:
        if row: db.delete(row)
    else:
        from .system_voice import impersonates
        if (x := impersonates(text, adv.business_name, "")): raise HTTPException(400, f"Your answer can't speak as {x}")
        from . import safety_words; safety_words.look(db, u, "glow", text, f"bizreply:{rid}")
        kv_put(db, REPLY, rid, {"owner": adv.owner_id, "biz": adv.id, "text": text, "at": M.now_ms()})
    audit(db, u.handle, "bizreview.reply", f"{rid} {adv.id} {'set' if text else 'removed'}"); db.commit(); return {"ok": True, "reply": {"text": text} if text else None}


# ---------------- customers ----------------
@router.get("/org/customers")
def customers(days: int = Query(30), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """People who wrote to the business in its own 1:1 chats. Counts and times only: the words are never read here."""
    need(db, u, "bizCustomers")
    from .biz_tools import is_business
    if not is_business(db, u.id): raise HTTPException(403, "The customers list is for business accounts")
    if days not in (7, 30, 90): raise HTTPException(422, "days is 7, 30 or 90")
    from sqlalchemy import cast
    from sqlalchemy.dialects.postgresql import JSONB
    since = M.now_ms() - days * DAY; C, X = M.Conv, M.ChatMsg
    mine = select(C.id).where(C.group.is_(False), cast(C.members, JSONB).contains([u.id])).scalar_subquery()
    live = (X.conv_id.in_(mine), X.at >= since, X.deleted.is_(False), X.send_at.is_(None))
    got = db.execute(select(X.sender, X.conv_id, func.count(), func.max(X.at)).where(*live, X.sender != u.id).group_by(X.sender, X.conv_id).order_by(func.max(X.at).desc()).limit(200)).all()
    answered = {c for (c,) in db.execute(select(X.conv_id).where(*live, X.sender == u.id).group_by(X.conv_id)).all()}
    from .blink_rule import removed
    from .v2common import blocked_between
    people = {p.id: p for p in db.scalars(select(M.User).where(M.User.id.in_({s for s, *_ in got}))).all()} if got else {}
    from .routes_chat import my_state
    shut = {c.id for c in db.scalars(select(C).where(C.id.in_({c for _, c, *_ in got}))) if my_state(c, u.id).get("locked")} if got else set()      # a locked chat's name stays behind its PIN
    got = [r for r in got if r[1] not in shut]
    items = [{"id": s, "name": people[s].name, "handle": people[s].handle, "convId": c, "messages": int(n), "lastAt": int(at), "answered": c in answered}
             for s, c, n, at in got if s in people and not removed(people[s]) and not blocked_between(db, u.id, s)]
    return {"days": days, "count": len(items), "waiting": sum(1 for x in items if not x["answered"]), "items": items,
            "note": "People who wrote to you in this time. Counts and times only."}
