"""R143: compare the prices partners send us, and reviews of those products. features.priceCompare and partnerReviews (under oneTap): OFF. Known adults only.

Nothing is sold here and no page is read: a price is what a partner sent, with its time; older than limits.compareStaleHours it is no longer shown.
A product is one code (the barcode), described by the partner who sent it first; the others only add their own price. Pictures aren't taken from partners (opening one would tell them who looked).
  GET  /compare/products?q&category&cursor&limit     GET /compare/products/{id}     POST /compare/products/{id}/out {partner} -> {url}   (counted per partner and day, never per person)
  GET/POST /compare/products/{id}/reviews            POST /compare/reviews/{rid}/report {reason}      (delete: DELETE /me/reviews/{id}, as for every review)
  POST /partner-api/compare/feed      signed by the partner: X-Partner, X-Timestamp (seconds), X-Signature = HMAC-SHA256(key, "<timestamp>." + body), hex
  GET  /admin/compare/partners        PUT /admin/compare/partners/{id}      GET /admin/compare/products?q      GET /admin/compare/offers?product      PUT .../hidden"""
import hashlib, hmac, json, re, secrets, time
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import BigInteger, Boolean, ForeignKey, Index, Integer, JSON, String, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Mapped, Session, mapped_column
from .db import Base, get_db
from . import models as M
from .adult import is_known_adult
from .blink_rule import removed
from .perms import perm
from .ratelimit import ip_limit, write_limit
from .security import audit, current_user

router = APIRouter(tags=["compare"]); STAFF = perm("marketing")
NS = "compare_partner"; NOTE = "Prices come from the partners; check before you buy"; TYPE = "partner"; MAX_BYTES, MAX_ITEMS = 1_000_000, 500


class PartnerProduct(Base):
    __tablename__ = "partner_products"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)      # "pp_" + the code
    source: Mapped[str] = mapped_column(String(20)); title: Mapped[str] = mapped_column(String(160)); brand: Mapped[str] = mapped_column(String(80), default="")
    category: Mapped[str] = mapped_column(String(40), default="", index=True); specs: Mapped[dict] = mapped_column(JSON, default=dict)
    hidden: Mapped[bool] = mapped_column(Boolean, default=False); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


class PartnerOffer(Base):
    __tablename__ = "partner_offers"
    product_id: Mapped[str] = mapped_column(ForeignKey("partner_products.id", ondelete="CASCADE"), primary_key=True); partner_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    price: Mapped[int] = mapped_column(Integer); url: Mapped[str] = mapped_column(String(500)); in_stock: Mapped[bool] = mapped_column(Boolean, default=True)
    sponsored: Mapped[bool] = mapped_column(Boolean, default=False); hidden: Mapped[bool] = mapped_column(Boolean, default=False); as_of: Mapped[int] = mapped_column(BigInteger)
    __table_args__ = (Index("ix_partner_offers_fresh", "as_of"),)


def viewer(u: M.User = Depends(current_user), db: Session = Depends(get_db)) -> M.User:
    from .realtime import feature
    if feature(db, u, "priceCompare", "glow") is not True or not is_known_adult(u): raise HTTPException(404, "Not found")
    return u

def reviews_on(db: Session, u: M.User) -> None:
    from .realtime import feature
    if feature(db, u, "reviews") is not True or feature(db, u, "partnerReviews", "glow") is not True: raise HTTPException(404, "Not found")

def partners(db: Session) -> dict[str, dict]: return {k.key: k.value for k in db.scalars(select(M.KV).where(M.KV.ns == NS))}

def _fresh(db: Session) -> tuple:
    """What makes an offer one that is shown. Every reader uses it."""
    from .user_app import limit
    on = [k for k, p in partners(db).items() if p.get("enabled") is True]
    return (PartnerOffer.partner_id.in_(on), PartnerOffer.hidden == False, PartnerOffer.as_of > M.now_ms() - limit(db, "limits.compareStaleHours", 24, 1, 168) * 3_600_000)  # noqa: E712

def _link_ok(names: dict, o: PartnerOffer) -> bool:
    """Asked again whenever a link is shown or opened: staff may have taken the site off the partner's list since it was saved."""
    x = urlsplit(o.url); return x.scheme == "https" and _host_ok(x.hostname or "", (names.get(o.partner_id) or {}).get("hosts") or [])

def product(db: Session, pid: str) -> PartnerProduct:
    p = db.get(PartnerProduct, pid[:40])
    if not p or p.hidden: raise HTTPException(404, "Not found")
    return p

def _like(q: str) -> str: return "%" + re.sub(r"([\\%_])", r"\\\1", q.strip()) + "%"


@router.get("/compare/products")
def products(q: str = Query("", max_length=80), category: str = Query("", max_length=40), cursor: str = Query("", max_length=40), limit: int = Query(20, ge=1, le=50), u: M.User = Depends(viewer), db: Session = Depends(get_db)):
    P = PartnerProduct; names = partners(db); fresh = _fresh(db)
    s = select(P).where(P.hidden == False, P.id > cursor, select(PartnerOffer.product_id).where(PartnerOffer.product_id == P.id, *fresh).exists())  # noqa: E712
    if q.strip(): s = s.where(or_(P.title.ilike(_like(q), escape="\\"), P.brand.ilike(_like(q), escape="\\")))
    if category: s = s.where(P.category == category)
    rows = db.scalars(s.order_by(P.id).limit(limit + 1)).all(); more = len(rows) > limit; rows = rows[:limit]; offers: dict[str, list] = {}
    for o in db.scalars(select(PartnerOffer).where(PartnerOffer.product_id.in_([r.id for r in rows]), *fresh).order_by(PartnerOffer.in_stock.desc(), PartnerOffer.price, PartnerOffer.partner_id)):
        if _link_ok(names, o): offers.setdefault(o.product_id, []).append(o)
    return {"items": [{"id": r.id, "title": r.title, "brand": r.brand, "category": r.category, "image": None, "offers": len(os),
                       "lowest": {"priceMinor": os[0].price, "currency": "INR", "partner": names[os[0].partner_id]["name"]}} for r in rows if (os := offers.get(r.id))], "next": rows[-1].id if more else None}

@router.get("/compare/products/{pid}")
def one(pid: str, u: M.User = Depends(viewer), db: Session = Depends(get_db)):
    p = product(db, pid); names = partners(db)
    os = [o for o in db.scalars(select(PartnerOffer).where(PartnerOffer.product_id == p.id, *_fresh(db)).order_by(PartnerOffer.price, PartnerOffer.partner_id)) if _link_ok(names, o)]      # by price only: nobody pays for a place
    return {"id": p.id, "title": p.title, "brand": p.brand, "category": p.category, "image": None, "specs": p.specs, "note": NOTE, "cheapest": next((i for i, o in enumerate(os) if o.in_stock), None),
            "offers": [{"partner": {"id": o.partner_id, "name": names[o.partner_id]["name"]}, "priceMinor": o.price, "currency": "INR", "url": o.url, "inStock": o.in_stock, "asOf": o.as_of,
                        "source": "partner_feed", "sponsored": o.sponsored, "affiliate": bool(names[o.partner_id].get("affTag"))} for o in os]}

class OutIn(BaseModel): partner: str = Field(max_length=20)

@router.post("/compare/products/{pid}/out")
def out(pid: str, b: OutIn, u: M.User = Depends(viewer), _: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    p = product(db, pid); o = db.scalar(select(PartnerOffer).where(PartnerOffer.product_id == p.id, PartnerOffer.partner_id == b.partner, *_fresh(db)))
    names = partners(db)
    if not o or not _link_ok(names, o): raise HTTPException(404, "Not found")
    who = names[b.partner]; url = o.url
    if who.get("affTag"):
        x = urlsplit(url); url = urlunsplit(x._replace(query=urlencode([*((k, v) for k, v in parse_qsl(x.query, keep_blank_values=True) if k != who["affParam"]), (who["affParam"], who["affTag"])])))
    r = kv_lock(db, "compare_out", f"{b.partner}:{time.strftime('%Y%m%d', time.gmtime())}", {"n": 0}); r.value = {"n": int((r.value or {}).get("n", 0)) + 1}; db.commit()
    return {"url": url}


# ---------------------------------------------------------------- reviews
class ReviewIn(BaseModel): rating: int = Field(ge=1, le=5); text: str = Field(default="", max_length=1000)

@router.post("/compare/products/{pid}/reviews")
def review(pid: str, b: ReviewIn, u: M.User = Depends(viewer), _: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .routes_reviews import may_write, review_json, upsert
    from .routes_worthit import clean
    reviews_on(db, u); may_write(db, u); p = product(db, pid)
    r, new = upsert(db, u, TYPE, p.id, b.rating, clean(b.text))      # a review staff hid stays hidden: upsert leaves the status
    audit(db, u.handle, "compare.review" if new else "compare.review_edit", f"{r.id} {p.id} {b.rating}"); db.commit(); return review_json(db, r)

@router.get("/compare/products/{pid}/reviews")
def reviews(pid: str, cursor: str = Query("", max_length=80), u: M.User = Depends(viewer), db: Session = Depends(get_db)):
    """List, count and average are the same rows, for this reader. No average under three."""
    from .routes_feed import blocked_ids
    from .routes_reviews import review_json
    reviews_on(db, u); p = product(db, pid); blocked = blocked_ids(db, u)
    rs = db.scalars(select(M.Review).where(M.Review.type == TYPE, M.Review.target_id == p.id, M.Review.status == "visible").order_by(M.Review.at.desc(), M.Review.id.desc()).limit(2000)).all()
    people = {a.id: a for a in db.scalars(select(M.User).where(M.User.id.in_({r.author_id for r in rs})))}
    rs = [r for r in rs if r.author_id not in blocked and not removed(people.get(r.author_id)) and is_known_adult(people.get(r.author_id))]
    at = next((i + 1 for i, r in enumerate(rs) if r.id == cursor), 0); page = rs[at:at + 50]
    return {"avg": round(sum(r.rating for r in rs) / len(rs), 1) if len(rs) >= 3 else None, "count": len(rs), "items": [review_json(db, r) for r in page], "next": page[-1].id if len(rs) > at + 50 else None}

class ReportIn(BaseModel): reason: str = Field(min_length=2, max_length=500)

@router.post("/compare/reviews/{rid}/report")
def report(rid: str, b: ReportIn, req: Request, u: M.User = Depends(viewer), _: M.User = Depends(write_limit("report")), db: Session = Depends(get_db)):
    from .routes_speakup import SpeakUpIn, speak_up
    speak_up(SpeakUpIn(category="complaint", targetType="partner_rv", targetId=rid[:60], details=b.reason), req, u, db); return {"ok": True}

def _rv(db: Session, rid: str) -> M.Review | None: r = db.get(M.Review, rid); return r if r and r.type == TYPE else None
def _info(db: Session, rid: str): r = _rv(db, rid); return {"label": f"Product review: {r.text[:80]}", "userId": r.author_id, "status": r.status} if r else None
def _visible(db: Session, u: M.User, rid: str) -> bool:
    from .routes_feed import blocked_ids
    r = _rv(db, rid); return bool(r and r.status == "visible" and r.author_id not in blocked_ids(db, u))
def _remove(db: Session, rid: str) -> str | None:
    r = _rv(db, rid)
    if not r: return None
    r.status = "hidden"; return "Review hidden"
from .routes_speakup import register_target  # noqa: E402
register_target("partner_rv", info=_info, visible=_visible, remove=_remove)


# ---------------------------------------------------------------- what partners send
class Item(BaseModel):
    code: str = Field(pattern=r"^\d{8,14}$"); title: str = Field(min_length=2, max_length=160); brand: str = Field(default="", max_length=80); category: str = Field(default="", max_length=40)
    specs: dict[str, str] = Field(default_factory=dict, max_length=20); priceMinor: int = Field(gt=0, le=1_000_000_000, strict=True); url: str = Field(max_length=500)
    inStock: bool = True; sponsored: bool = False

def _host_ok(host: str, hosts: list[str]) -> bool: return any(host == h or host.endswith("." + h) for h in hosts)

def _not_sold_here(i: Item) -> bool:
    """R127 and the law: money games, and what is for adults only, never come in this way."""
    from .routes_advertisers import RESTRICTED, norm_cat, prohibited
    words = norm_cat(f"{i.title} {i.category}")
    return prohibited(words) or any(w in words for w in RESTRICTED) or bool(re.search(r"(^|_)(whisky|whiskey|vodka|rum|beer|wine|cigarettes?|tobacco|vapes?|escorts?|porn|sex)(_|$)", words))

async def _body(req: Request) -> bytes:
    if int(req.headers.get("content-length") or 0) > MAX_BYTES: raise HTTPException(413, "Too long")
    raw = bytearray()
    async for part in req.stream():      # counted while reading: not every caller says the length first
        raw += part
        if len(raw) > MAX_BYTES: raise HTTPException(413, "Too long")
    return bytes(raw)

@router.post("/partner-api/compare/feed", dependencies=[Depends(ip_limit("partner_feed"))])
def feed(req: Request, raw: bytes = Depends(_body), db: Session = Depends(get_db)):
    from .crypto_store import decrypt
    from .routes_worthit import clean, clean_url
    pid, ts, sig = (req.headers.get(h, "") for h in ("x-partner", "x-timestamp", "x-signature")); r = db.get(M.KV, (NS, pid[:20])); p = (r.value if r else None) or {}
    key = decrypt(p.get("key")) if p.get("key") else None; want = hmac.new((key or secrets.token_hex(16)).encode(), ts.encode() + b"." + raw, hashlib.sha256).hexdigest()
    if not key or p.get("enabled") is not True or not re.fullmatch(r"\d{10}", ts) or abs(time.time() - int(ts)) > 300 or not hmac.compare_digest(want.encode(), sig.encode()): raise HTTPException(401, "Not signed by a partner we know")
    try: items = json.loads(raw)["items"]
    except (ValueError, KeyError, TypeError): raise HTTPException(400, "Send {items: [...]}")
    if not isinstance(items, list) or len(items) > MAX_ITEMS: raise HTTPException(400, f"At most {MAX_ITEMS} products at once")
    good: dict[str, tuple[Item, str]] = {}; refused = []
    for n, x in enumerate(items):
        try:
            i = Item.model_validate(x); url, host = clean_url(i.url)
            if not _host_ok(host, p.get("hosts") or []): raise ValueError("the link isn't on one of your sites")
            if _not_sold_here(i): raise ValueError("this kind of product isn't shown")
            good[i.code] = (i, url)
        except ValidationError as e: refused.append({"n": n, "why": f"{e.errors()[0]['loc'][0] if e.errors()[0]['loc'] else 'item'}: {e.errors()[0]['msg']}"[:200]})
        except HTTPException as e: refused.append({"n": n, "why": str(e.detail)[:200]})      # our own messages
        except ValueError: refused.append({"n": n, "why": "This row isn't valid"})      # CodeQL stack-trace: no exception text
    at = int(ts) * 1000; P, O = PartnerProduct, PartnerOffer; on = [k for k, v in partners(db).items() if v.get("enabled") is True]
    for code in sorted(good):      # always in the same order: two partners sending the same products never wait for each other in a ring
        i, url = good[code]; d = {"title": clean(i.title), "brand": clean(i.brand), "category": clean(i.category).lower(), "specs": {clean(k)[:40]: clean(v)[:120] for k, v in i.specs.items()}, "at": at}
        s = insert(P).values(id="pp_" + code, source=pid, hidden=False, **d); db.execute(s.on_conflict_do_update(index_elements=[P.id], set_={**d, "source": pid}, where=((P.source == pid) & (P.at <= at)) | P.source.notin_(on)))
        o = {"price": i.priceMinor, "url": url, "in_stock": i.inStock, "sponsored": i.sponsored, "as_of": at}
        s = insert(O).values(product_id="pp_" + code, partner_id=pid, hidden=False, **o); db.execute(s.on_conflict_do_update(index_elements=[O.product_id, O.partner_id], set_=o, where=O.as_of <= at))      # an older feed that arrives late, or is sent again, changes nothing
    db.commit(); return {"accepted": len(good), "refused": refused}


# ---------------------------------------------------------------- admin
def _partner(k: str, p: dict) -> dict: return {"id": k, **{x: p.get(x) for x in ("name", "enabled", "hosts", "affParam", "affTag")}, "hasKey": bool(p.get("key"))}

@router.get("/admin/compare/partners")
def admin_partners(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    n = dict(db.execute(select(PartnerOffer.partner_id, func.count()).group_by(PartnerOffer.partner_id)).all())
    return [{**_partner(k, p), "offers": n.get(k, 0)} for k, p in sorted(partners(db).items())]

class PartnerIn(BaseModel):
    name: str = Field(min_length=2, max_length=40); enabled: bool = False; hosts: list[str] = Field(default_factory=list, max_length=10)
    affParam: str = Field(default="tag", pattern=r"^[A-Za-z_]{1,20}$"); affTag: str = Field(default="", pattern=r"^[\w.-]{0,60}$"); rotateKey: bool = False

@router.put("/admin/compare/partners/{pid}")
def put_partner(pid: str, b: PartnerIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """rotateKey gives a new signing key, shown this once."""
    from .crypto_store import encrypt
    from .kvutil import kv_lock
    from .routes_worthit import clean, clean_url
    if not re.fullmatch(r"[a-z0-9_-]{2,20}", pid): raise HTTPException(400, "The id is 2 to 20 small letters, digits, - or _")
    hosts = [clean_url(f"https://{h.strip()}/")[1].removeprefix("www.") for h in b.hosts]
    if b.enabled and not hosts: raise HTTPException(400, "Enter the partner's own sites first")
    r = kv_lock(db, NS, pid, {}); key = secrets.token_hex(32) if b.rotateKey else None
    r.value = {**(r.value or {}), "name": clean(b.name), "enabled": b.enabled, "hosts": hosts, "affParam": b.affParam, "affTag": b.affTag, **({"key": encrypt(key)} if key else {})}
    audit(db, a.handle, "compare.partner", f"{pid} {'on' if b.enabled else 'off'}{' new key' if key else ''}"); db.commit()
    return {**_partner(pid, r.value), **({"key": key} if key else {})}

@router.get("/admin/compare/products")
def admin_products(q: str = Query("", max_length=80), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    P = PartnerProduct; s = select(P).order_by(P.at.desc(), P.id).limit(100)
    if q.strip(): s = s.where(or_(P.title.ilike(_like(q), escape="\\"), P.brand.ilike(_like(q), escape="\\"), P.id == "pp_" + q.strip()))
    return [{"id": p.id, "title": p.title, "brand": p.brand, "category": p.category, "from": p.source, "hidden": p.hidden, "at": p.at} for p in db.scalars(s)]

@router.get("/admin/compare/offers")
def admin_offers(product: str = Query(max_length=40), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return [{"partner": o.partner_id, "priceMinor": o.price, "url": o.url, "inStock": o.in_stock, "sponsored": o.sponsored, "hidden": o.hidden, "asOf": o.as_of} for o in db.scalars(select(PartnerOffer).where(PartnerOffer.product_id == product).order_by(PartnerOffer.price))]

class HideIn(BaseModel): hidden: bool; reason: str = Field(min_length=5, max_length=300)

@router.put("/admin/compare/products/{pid}/hidden")
def hide_product(pid: str, b: HideIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    p = db.get(PartnerProduct, pid)
    if not p: raise HTTPException(404, "Not found")
    p.hidden = b.hidden; audit(db, a.handle, "compare.product", f"{pid} {'hidden' if b.hidden else 'shown'}: {b.reason}"[:300]); db.commit(); return {"id": pid, "hidden": p.hidden}

@router.put("/admin/compare/offers/{pid}/{partner}/hidden")
def hide_offer(pid: str, partner: str, b: HideIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    o = db.get(PartnerOffer, (pid, partner))
    if not o: raise HTTPException(404, "Not found")
    o.hidden = b.hidden; audit(db, a.handle, "compare.offer", f"{pid} {partner} {'hidden' if b.hidden else 'shown'}: {b.reason}"[:300]); db.commit(); return {"id": pid, "partner": partner, "hidden": o.hidden}
