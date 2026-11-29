"""The file of a paid Stash item opens for its creator and for people who own the item now, and for nobody else.

Nothing is marked: the file is paid while an item with a price points at it (or did when it was sold: `sold`), so there is no backfill to miss
and two items that share a file each count. A file that is free in one item and paid in another is paid.
A buyer's link names the buyer and the item and is checked again on every read, so a refund or chargeback closes it at once (a bucket link
already handed out lives LINK_BUCKET_SEC more). Links made before this rule don't open a paid file."""
import hashlib, hmac, time
from urllib.parse import quote
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .config import JWT_SECRET
from .media_access import DENY, Access, Link, rule

LINK_SEC, LINK_BUCKET_SEC = 3600, 60
SWAPS = "paidSwap"       # key = product id: every file it had before, and until when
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

def lock_item(db: Session, pid: str) -> M.Product | None:
    """Edits of an item and new orders for it take turns. The lock ends with the commit that saves the order (create_order commits BEFORE it calls
    the gateway: needs pay-order-safety), so a slow gateway holds nobody. Lock order everywhere: item → the buyer's pay lock → the NEW order; a payment being
    marked goes existing order → item, and nothing that holds an item's lock waits for an existing order."""
    return db.get(M.Product, pid, with_for_update=True, populate_existing=True)

def history(db: Session, pid: str) -> list:
    """[[when it was taken out, the file]], oldest first. One row per item, found by its key."""
    r = db.get(M.KV, (SWAPS, pid), populate_existing=True); return list(r.value.get("outs", [])) if r else []

def order_time(db: Session, o: M.Order):
    """With the item's lock held, before the order is committed: its time comes after every swap already made, whatever the clock says. No waiting."""
    o.at = max(o.at or M.now_ms(), 1 + max([x[0] for x in history(db, o.ref_id)], default=0))

def ordered(db: Session, p: M.Product) -> bool:
    """Did anyone ever start to buy it? A payment can arrive long after, also for an order that looked failed."""
    return db.scalar(select(M.Order.id).where(M.Order.kind == "product", M.Order.ref_id == p.id).limit(1)) is not None

def before_change(db: Session, p: M.Product, url: str | None, price: int):
    """Before an item's file or price changes. A paid item's old file stays closed for good and stays its buyers'."""
    mid = mid_of(p.media_url)
    if not mid or p.price <= 0: return
    if url != p.media_url:
        db.merge(M.KV(ns=NS, key=f"{mid}:{p.id}", value={}))
        outs = history(db, p.id)
        # after every order that exists, whatever the clocks say: orders and swaps of one item take turns (lock_item)
        t = max(M.now_ms(), 1 + max([o[0] for o in outs], default=0), 1 + (db.scalar(select(func.max(M.Order.at)).where(M.Order.kind == "product", M.Order.ref_id == p.id)) or 0))
        db.merge(M.KV(ns=SWAPS, key=p.id, value={"outs": [*outs, [t, p.media_url]]}))
    elif price <= 0 and ordered(db, p): raise HTTPException(400, "People have ordered this file. To give the item away, upload the file again")

def bought(db: Session, p: M.Product, u: M.User | None) -> str | None:
    """The file this person paid for: the one the item had when they ordered, whatever it was swapped for before or after the payment arrived.
    Read from when each file was taken out, so nothing has to be written when an order is made. A file can come and go more than once."""
    if not u: return None
    at = db.scalar(select(M.Order.at).where(M.Order.user_id == u.id, M.Order.kind == "product", M.Order.ref_id == p.id, M.Order.status == "paid").order_by(M.Order.at).limit(1))
    if at is None: return None
    outs = [o for o in history(db, p.id) if o[0] > at]
    return min(outs)[1] if outs else p.media_url

def check_file(db: Session, url: str | None, price: int):
    """A file everyone can already open can't be sold; the creator uploads it again."""
    m = db.get(M.MediaFile, mid_of(url) or "")
    if not m or price <= 0: return
    if m.public: raise HTTPException(400, "This file is already public. Upload it again to sell it")
    from .media_publish import private_use      # the one list of private uses (vibeloop6)
    if private_use(db, m): raise HTTPException(400, "This file was sent to someone or given with a report, and selling it would close it there. Upload it again to sell it")

def _sig(name: str, key: str, exp: int) -> str:
    return hmac.new(JWT_SECRET.encode(), f"paid:{name}:{key}:{exp}".encode(), hashlib.sha256).hexdigest()[:32]

def link_for(url: str, item: str, uid: str, staff: bool = False, kind: str = "") -> str:
    """Who and what is sealed: an address that is shared shows neither the buyer nor the item."""
    from .crypto_store import encrypt
    name = url.split("/")[-1]; exp = int(time.time()) + LINK_SEC; key = encrypt(f"{kind or ('staff' if staff else 'buyer')}:{uid}:{item}")
    return f"/media/{name}?exp={exp}&sig={_sig(name, key, exp)}&key={quote(key, safe='')}"

def attached(t: M.Ticket, m: M.MediaFile) -> bool:
    """Is this file an attachment of the report? Only the attachment fields count, by exact id, and only the reporter's own upload: never a word
    in the details, a note or a rating, and never a list that staff typed (a legal order)."""
    if m.owner_id != t.reporter_id: return False
    urls = list(t.evidence or [])
    for h in t.history or []:
        if isinstance(h, dict) and h.get("from") == "user": urls += h.get("attachments") or []     # a reply on a support request
    from .media_publish import _is_file      # one reading of "is this address that file" (vibeloop6)
    return any(_is_file(u, m.id) for u in urls)

def link(p: M.Product, u: M.User) -> str: return link_for(p.media_url, p.id, u.id)

def may_open(db: Session, u: M.User | None, m: M.MediaFile, item: str) -> bool:
    """The creator, or someone who PAID and still owns it. A free claim never opens a paid file. Staff: only through staff_link, audited."""
    if not u or u.suspended or (u.settings or {}).get("deletedAt"): return False
    if u.id == m.owner_id: return True
    return db.scalar(select(M.Order.id).where(M.Order.user_id == u.id, M.Order.kind == "product", M.Order.ref_id == item, M.Order.status == "paid").limit(1)) is not None

@rule("paid file")
def _paid(db: Session, m: M.MediaFile, name: str, viewer, ln: Link) -> Access | None:
    its = items(db, m)
    if not its: return None
    yes = Access(True, private=True, ttl=LINK_BUCKET_SEC, store=False)
    from .routes_media import readable
    granted = m.view_once or db.scalar(select(M.MediaGrant.conv_id).where(M.MediaGrant.media_id == m.id).limit(1)) is not None
    if m.scan_status != "clean" and not granted and viewer is not None and viewer.id != m.owner_id:      # held for a safety check: its reviewer must be able to see it
        from .perms import user_perms
        if "moderation.read" in user_perms(db, viewer): return yes
    if granted and not m.view_once and readable(db, m, name, viewer, ln.exp, ln.sig): return Access(True, private=True, ttl=LINK_BUCKET_SEC)   # sent in a chat before it was sold (it can't be any more): its members keep what they were given
    if viewer is not None and any(may_open(db, viewer, m, i) for i in its): return yes
    if not (ln.key and ln.exp and ln.sig) or not time.time() <= ln.exp <= time.time() + LINK_SEC + 60: return DENY
    if not hmac.compare_digest(ln.sig.encode("utf-8", "replace"), _sig(name, ln.key, ln.exp).encode()): return DENY
    from .crypto_store import decrypt
    who, uid, item = (decrypt(ln.key) or "::").split(":", 2); u = db.get(M.User, uid)
    if who != "report" and item not in its: return DENY
    if who == "report":      # an attachment of one report, for its reviewer
        from .perms import user_perms
        t = db.get(M.Ticket, item)
        return yes if u and not u.suspended and "moderation.read" in user_perms(db, u) and t and attached(t, m) else DENY
    if who == "staff":
        from .perms import user_perms
        return yes if u and not u.suspended and "finance.read" in user_perms(db, u) else DENY
    return yes if may_open(db, u, m, item) else DENY
