"""WorthIt: a product somebody named on a Drop, as THEY stated it, and reviews of it. It only shows: nothing is sold, no link is opened by the server, no price is known.

Kept in KV, not in Post.canvas (a client writes that): worth_post/<post id> = {owner, name, url, host, code, facts, mark, at, off}. A review is models.Review of type "posted", target = the
post; worth_review/<review id> = {by, mark}: it belongs to the product AS IT WAS, so another name, link or code under good reviews takes them out of sight (facts may change).
ONE door: visible(). Every reader goes through it (tests/test_worthit.py looks for others): the switch, the reader and the poster known adults, the Drop seen by this person, public
and published, poster there, not blocked, not taken away by staff. Everything else is the same 404.

  PUT    /posts/{pid}/worthit            the poster          GET the same (whoever may see it)        DELETE the poster
  GET    /posts/{pid}/worthit/reviews    POST the same       DELETE: /me/reviews/{id}, as for every review
  DELETE /admin/worthit/{pid}?reason=    staff (moderation.delete): the product part without the Drop"""
import hashlib, re, unicodedata
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit


_LBL = set("abcdefghijklmnopqrstuvwxyz0123456789-")
def _host_ok(host: str) -> bool:
    """A public DNS name, checked label by label without a regex (CodeQL ReDoS): letters, digits and inner hyphens, 1-63 each; the last is
    2-24 letters or an xn-- name."""
    parts = host.split(".")
    if len(parts) < 2: return False
    for p in parts[:-1]:
        if not (1 <= len(p) <= 63) or not set(p) <= _LBL or p[0] == "-" or p[-1] == "-": return False
    t = parts[-1]
    return (2 <= len(t) <= 24 and t.isascii() and t.isalpha()) or (t.startswith("xn--") and 6 <= len(t) <= 63 and set(t) <= _LBL)
from .ratelimit import write_limit
from .perms import perm
from .adult import is_known_adult
from .blink_rule import removed
from .kvutil import kv_lock

router = APIRouter()
NS, NS_REVIEW = "worth_post", "worth_review"
GONE = "Not found"
SHORT = {"bit.ly", "t.co", "goo.gl", "tinyurl.com", "ow.ly", "is.gd", "buff.ly", "cutt.ly", "rb.gy", "t.ly", "shorturl.at", "amzn.to", "amzn.in", "fkrt.it", "fkrt.cc", "dl.flipkart.com", "bitli.in", "linktr.ee"}
LOCAL = ("local", "localhost", "internal", "lan", "home", "corp", "test", "invalid", "onion", "arpa")


def clean(s: str) -> str:
    """NFKC, no invisible letters, single spaces. Lengths are counted after it."""
    s = "".join(c for c in unicodedata.normalize("NFKC", s) if unicodedata.category(c) not in ("Cf", "Cc", "Cs", "Co", "Cn") or c in "\n\t ")
    return " ".join(s.split())

def clean_url(raw: str) -> tuple[str, str]:
    """https, a real host name; no sign-in part, port, IP address, local name, shortener. Never fetched. No fragment is kept."""
    t = raw.strip(); bad = HTTPException(400, "Enter a full https link to the product page")
    if not t or len(t) > 500 or re.search(r"[\s\\\x00-\x1f\x7f]", t) or not re.match(r"(?i)https://[^/]", t): raise bad
    rest = t[8:]; cut = re.search(r"[/?#]", rest); host, tail = (rest[:cut.start()], rest[cut.start():]) if cut else (rest, "")
    if "@" in host or ":" in host: raise bad
    try: host = host.encode("idna").decode("ascii").lower()
    except UnicodeError: raise bad
    if len(host) > 253 or not _host_ok(host) or host.rsplit(".", 1)[-1] in LOCAL: raise bad
    if host in SHORT or host.removeprefix("www.") in SHORT: raise HTTPException(400, "Short links don't show where they go. Paste the link of the product page itself")
    return "https://" + host + (tail.split("#", 1)[0] or "/"), host

def clean_code(raw: str) -> str:
    d = re.sub(r"[\s-]", "", raw)
    if not re.fullmatch(r"[0-9]{8}|[0-9]{12,14}", d) or set(d) == {"0"}: raise HTTPException(400, "That barcode isn't complete")
    n = [int(c) for c in d]; last = n.pop(); total = sum(x * (1 if i % 2 else 3) for i, x in enumerate(reversed(n)))
    if (10 - total % 10) % 10 != last: raise HTTPException(400, "That barcode doesn't add up. Please check the digits")
    return d

def mark_of(name: str, url: str | None, code: str | None) -> str:
    return hashlib.sha256("\x00".join([clean(name).casefold(), url or "", code or ""]).encode()).hexdigest()

def on(db: Session, u: M.User, key: str = "worthit") -> bool:
    """The keys are in feature_registry: OFF, and worthit stands above the others."""
    from .realtime import feature
    sub = {"worthit": True, "worthitShops": feature(db, u, "worthitShops", "glow"), "worthitReviews": feature(db, u, "worthitReviews", "glow"),
           "worthitBest": feature(db, u, "worthitBest", "glow")}.get(key)      # literal names, so test_switches_closed can check every one
    return feature(db, u, "worthit", "glow") is True and sub is True

def row_of(db: Session, pid: str) -> dict | None:
    r = db.get(M.KV, (NS, pid), populate_existing=True); v = r.value if r and isinstance(r.value, dict) else None
    return v if v and v.get("owner") and v.get("mark") and not v.get("off") else None

def visible(db: Session, pid: str, me: M.User) -> tuple[M.Post, dict]:
    """The only door to a product on a Drop. Anything that isn't for `me` is one and the same 404."""
    from .routes_feed import viewable_post
    if not on(db, me) or not is_known_adult(me): raise HTTPException(404, GONE)
    try: p = viewable_post(db, pid, me)
    except HTTPException: raise HTTPException(404, GONE)
    a = db.get(M.User, p.author_id); v = row_of(db, pid)
    if not v or v["owner"] != p.author_id or removed(a) or not is_known_adult(a): raise HTTPException(404, GONE)
    if p.author_id != me.id and ((p.audience or "public") != "public" or p.publish_at is not None): raise HTTPException(404, GONE)
    return p, v

def own_post(db: Session, pid: str, u: M.User) -> M.Post:
    if not on(db, u) or not is_known_adult(u): raise HTTPException(404, GONE)
    p = db.get(M.Post, pid)
    if not p or p.author_id != u.id or p.hidden: raise HTTPException(404, GONE)
    return p

def out(v: dict) -> dict: return {k: v.get(k) for k in ("name", "url", "host", "code", "facts", "at")}


class Fact(BaseModel):
    key: str = Field(max_length=60); value: str = Field(max_length=120)
class ProductIn(BaseModel):
    name: str = Field(max_length=400); url: str | None = Field(default=None, max_length=600); code: str | None = Field(default=None, max_length=40); facts: list[Fact] = Field(default_factory=list, max_length=12)
    @field_validator("facts")
    @classmethod
    def _facts(cls, v):
        r = [(clean(f.key), clean(f.value)) for f in v]
        if any(not (1 <= len(k) <= 24 and 1 <= len(x) <= 60) for k, x in r): raise ValueError("A fact is a short name and a short value")
        if len({k.casefold() for k, _ in r}) != len(r): raise ValueError("Each fact once")
        return [Fact(key=k, value=x) for k, x in r]

@router.put("/posts/{pid}/worthit")
def put_product(pid: str, b: ProductIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .routes_reviews import may_write
    own_post(db, pid, u); may_write(db, u); name = clean(b.name)
    if not 2 <= len(name) <= 120: raise HTTPException(400, "Enter the product's name (2 to 120 letters)")
    url, host = clean_url(b.url) if b.url and b.url.strip() else (None, None); code = clean_code(b.code) if b.code and b.code.strip() else None
    db.get(M.User, u.id, with_for_update=True, populate_existing=True)      # the person's row first, as an erasure takes it
    r = kv_lock(db, NS, pid, {}); old = r.value if isinstance(r.value, dict) else {}
    if old.get("off"): raise HTTPException(403, "The product on this post was taken away by VibeLoop")
    mark = mark_of(name, url, code)
    r.value = {"owner": u.id, "name": name, "url": url, "host": host, "code": code, "facts": [f.model_dump() for f in b.facts], "mark": mark, "at": M.now_ms()}
    audit(db, u.handle, "worthit.put", f"{pid} {'changed' if old.get('mark') not in (None, mark) else 'same' if old else 'new'}"); db.commit(); return out(r.value)

@router.get("/posts/{pid}/worthit")
def get_product(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _, v = visible(db, pid, u); return out(v)

@router.get("/posts/{pid}/worthit/shops")
def get_shops(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Where the person may look for it themselves. Nothing is counted or kept about the look."""
    from .routes_app_family import live, _shown_here
    from .worthit_shops import shops_for
    _, v = visible(db, pid, u)
    return {"shops": shops_for(live(db)["shops"], v["name"], lambda s: _shown_here(s, u)) if on(db, u, "worthitShops") else []}

@router.delete("/posts/{pid}/worthit")
def del_product(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always possible for the poster, also when the switch is off. What staff took away stays taken away."""
    p = db.get(M.Post, pid)
    if not p or p.author_id != u.id: raise HTTPException(404, GONE)
    r = db.get(M.KV, (NS, pid), with_for_update=True, populate_existing=True)
    if r and not (r.value or {}).get("off"): db.delete(r); audit(db, u.handle, "worthit.delete", pid)
    db.commit(); return {"ok": True}


class ReviewIn(BaseModel):
    rating: int = Field(ge=1, le=5); text: str = Field(default="", max_length=1200); gifted: bool = False

@router.post("/posts/{pid}/worthit/reviews")
def post_review(pid: str, b: ReviewIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .routes_reviews import may_write, upsert, review_on, review_json
    from .v2common import find_by_handle
    p, v = visible(db, pid, u)
    if not on(db, u, "worthitReviews") or not review_on(db, u, "posted"): raise HTTPException(404, GONE)
    may_write(db, u); text = clean(b.text)
    if len(text) > 1000: raise HTTPException(400, "A review is at most 1000 letters")
    co = find_by_handle(db, p.collab) if p.collab else None
    if u.id == p.author_id or (co and co.id == u.id): raise HTTPException(400, "You can't review a product you posted yourself")
    db.get(M.User, u.id, with_for_update=True, populate_existing=True)
    r, new = upsert(db, u, "posted", pid, b.rating, text, context="gifted" if b.gifted else None)      # a review staff hid stays hidden: upsert leaves the status
    m = kv_lock(db, NS_REVIEW, r.id, {}); m.value = {"by": u.id, "mark": v["mark"]}
    audit(db, u.handle, "worthit.review" if new else "worthit.review_edit", f"{r.id} {pid} {b.rating}"); db.commit(); return review_json(db, r)

@router.get("/posts/{pid}/worthit/reviews")
def get_reviews(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """List, count and average are the same rows, for this reader: of the product as it is now, by people who are there, known adults and not blocked either way. No average under three."""
    from .routes_reviews import review_on, review_json
    from .routes_feed import blocked_ids
    _, v = visible(db, pid, u)
    if not on(db, u, "worthitReviews") or not review_on(db, u, "posted"): raise HTTPException(404, GONE)
    blocked = blocked_ids(db, u)
    rs = db.scalars(select(M.Review).where(M.Review.type == "posted", M.Review.target_id == pid, M.Review.status == "visible").order_by(M.Review.at.desc()).limit(2000)).all()
    marks = {k.key: (k.value or {}).get("mark") for k in db.scalars(select(M.KV).where(M.KV.ns == NS_REVIEW, M.KV.key.in_([r.id for r in rs] or [""])))}
    people = {a.id: a for a in db.scalars(select(M.User).where(M.User.id.in_({r.author_id for r in rs} or {""})))}
    rs = [r for r in rs if marks.get(r.id) == v["mark"] and r.author_id not in blocked and not removed(people.get(r.author_id)) and is_known_adult(people.get(r.author_id))]
    return {"avg": round(sum(r.rating for r in rs) / len(rs), 1) if len(rs) >= 3 else None, "count": len(rs), "items": [{**review_json(db, r), "gifted": r.context == "gifted"} for r in rs[:100]]}


@router.delete("/admin/worthit/{pid}")
def staff_take_away(pid: str, reason: str = Query(min_length=3, max_length=300), a: M.User = Depends(perm("moderation.delete")), db: Session = Depends(get_db)):
    p = db.get(M.Post, pid); r = db.get(M.KV, (NS, pid), with_for_update=True, populate_existing=True)
    if not r or not (r.value or {}).get("owner"): raise HTTPException(404, GONE)
    if r.value["owner"] == a.id: raise HTTPException(403, "Somebody else has to look at your own post")
    owner = r.value["owner"]; r.value = {"owner": owner, "off": True, "at": M.now_ms()}
    if p: db.add(M.Notice(user_id=owner, kind="system", title="The product on your post was taken away", body=reason))
    audit(db, a.handle, "worthit.take_away", f"{pid} {reason[:200]}"); db.commit(); return {"ok": True}
