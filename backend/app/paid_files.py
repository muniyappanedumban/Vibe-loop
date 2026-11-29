"""The file of a paid Stash item opens for its creator and for people who own the item now, and for nobody else.

Nothing is marked: the file is paid while an item with a price points at it (or did when it was sold: `sold`), so there is no backfill to miss
and two items that share a file each count. A file that is free in one item and paid in another is paid.
A buyer's link names the buyer and the item and is checked again on every read, so a refund or chargeback closes it at once (a bucket link
already handed out lives LINK_BUCKET_SEC more). Links made before this rule don't open a paid file."""
import hashlib, hmac, time
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config import JWT_SECRET
from .media_access import DENY, Access, Link, rule

LINK_SEC, LINK_BUCKET_SEC = 3600, 60
NS = "paidFile"          # key "<media id>:<product id>": sold while it was this item's file, kept when the item changes or becomes free

def mid_of(url: str | None) -> str | None:
    return url.split("/")[-1].split("?")[0].split(".")[0] if url and url.startswith("/media/") else None

def _sold(db: Session, mid: str) -> list[str]:
    return [k.split(":", 1)[1] for k in db.scalars(select(M.KV.key).where(M.KV.ns == NS, M.KV.key.like(f"{mid}:%")))]

def items(db: Session, m: M.MediaFile) -> list[str]:
    """Ids of the paid items this file belongs to (an item's file is always its creator's own upload, hence the owner)."""
    live = db.execute(select(M.Product.id, M.Product.media_url).where(M.Product.creator_id == m.owner_id, M.Product.price > 0, M.Product.media_url.like(f"/media/{m.id}.%"))).all()
    return list(dict.fromkeys([i for i, u in live if mid_of(u) == m.id] + _sold(db, m.id)))

def is_paid(db: Session, mid: str | None) -> bool:
    m = db.get(M.MediaFile, mid) if mid else None
    return bool(m and items(db, m))

def keep(db: Session, p: M.Product):
    """Before an item's file or price changes: if anyone ever paid for it, its old file stays closed and stays theirs."""
    mid = mid_of(p.media_url)
    if not mid or p.price <= 0: return
    if db.scalar(select(M.Order.id).where(M.Order.kind == "product", M.Order.ref_id == p.id, M.Order.paid_at.is_not(None)).limit(1)) is None: return
    db.merge(M.KV(ns=NS, key=f"{mid}:{p.id}", value={"at": M.now_ms()}))

def check_file(db: Session, url: str | None, price: int):
    """A file everyone can already open can't be sold; the creator uploads it again."""
    m = db.get(M.MediaFile, mid_of(url) or "")
    if m and price > 0 and m.public: raise HTTPException(400, "This file is already public. Upload it again to sell it")

def _sig(name: str, item: str, to: str, exp: int) -> str:
    return hmac.new(JWT_SECRET.encode(), f"paid:{name}:{item}:{to}:{exp}".encode(), hashlib.sha256).hexdigest()[:32]

def link(p: M.Product, u: M.User, url: str | None = None) -> str | None:
    url = url or p.media_url
    if not url or not url.startswith("/media/"): return url
    name = url.split("/")[-1]; exp = int(time.time()) + LINK_SEC
    return f"/media/{name}?exp={exp}&sig={_sig(name, p.id, u.id, exp)}&item={p.id}&to={u.id}"

def may_open(db: Session, u: M.User | None, m: M.MediaFile, item: str) -> bool:
    """The creator, staff who run the store, or someone who PAID and still owns it. A free claim never opens a paid file."""
    if not u or u.suspended or (u.settings or {}).get("deletedAt"): return False
    from .perms import user_perms
    if u.id == m.owner_id or "finance.read" in user_perms(db, u): return True
    return db.scalar(select(M.Order.id).where(M.Order.user_id == u.id, M.Order.kind == "product", M.Order.ref_id == item, M.Order.status == "paid").limit(1)) is not None

@rule("paid file")
def _paid(db: Session, m: M.MediaFile, name: str, viewer, ln: Link) -> Access | None:
    its = items(db, m)
    if not its: return None
    yes = Access(True, private=True, ttl=LINK_BUCKET_SEC, store=False)
    if viewer is not None and any(may_open(db, viewer, m, i) for i in its): return yes
    if not (ln.item in its and ln.to and ln.exp and ln.sig and ln.exp >= time.time()) or ln.exp > time.time() + LINK_SEC + 60: return DENY
    if not hmac.compare_digest(ln.sig.encode("utf-8", "replace"), _sig(name, ln.item, ln.to, ln.exp).encode()): return DENY
    return yes if may_open(db, db.get(M.User, ln.to), m, ln.item) else DENY
