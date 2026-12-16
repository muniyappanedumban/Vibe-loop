"""Stock of the shop. One row per store, product and size; no row = the store doesn't count it. Two people and one last piece: one UPDATE with the question inside it decides, and the table's own rule
(on_hand >= held >= 0) is the second lock. Every change is a line with a key: the same key again changes nothing."""
import hashlib
from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from . import models as M, models_shop as S
from .kvutil import insert_once

K, ST = S.ShopHold, S.ShopStock
KINDS = {"in": 1, "back": 1, "out": -1, "damaged": -1, "moved": -1}      # fixed: the count itself

def key_of(uid: str, key: str) -> str: return hashlib.sha256(f"{uid}:{key}".encode()).hexdigest()[:40]

def rows(db: Session, pairs) -> dict[tuple[str, str], S.ShopStock]:
    """(product, size) -> its row. A product belongs to one store."""
    ids = {p for p, _ in pairs}; return {(r.product_id, r.variant_id): r for r in db.scalars(select(ST).where(ST.product_id.in_(ids)))} if ids else {}
def free_of(r: S.ShopStock | None) -> int | None: return None if r is None else r.on_hand - r.held

def low(db: Session, r: S.ShopStock, before: int) -> None:
    """Told once, when it passes the store's own mark."""
    now = r.on_hand - r.held
    if r.low_at is None or not now <= r.low_at < before: return
    from .shop_base import people_of, tell
    p, s = db.get(M.Product, r.product_id), db.get(S.ShopStore, r.store_id)
    for uid in people_of(db, s, "stock", "products"): tell(db, uid, "Almost sold out", f"{p.title}: {now} left", "ShopStoreStock", s.id)
    from .shop_orders import event
    event(db, s, "shop.stock.low", {"productId": p.id, "variantId": r.variant_id or None, "left": now})

def hold(db: Session, u: M.User, key: str, lines: list[tuple[str, str, int]], minutes: int) -> int:
    """Keeps (product, size, pieces) for this person until the time that comes back, or 409 with the product. Same key again: the old hold goes first. Sorted, so two carts never wait for each other."""
    free(db, key); want: dict[str, int] = {}; have = rows(db, [(p, v) for p, v, _ in lines]); until = M.now_ms() + minutes * 60_000
    for p, v, q in lines:
        if r := have.get((p, v or "")): want[r.id] = want.get(r.id, 0) + q
    by_id = {r.id: r for r in have.values()}
    for sid, q in sorted(want.items()):
        if not db.execute(update(ST).where(ST.id == sid, ST.on_hand - ST.held >= q).values(held=ST.held + q)).rowcount:
            raise HTTPException(409, {"code": "sold_out", "message": "Somebody was faster: there aren't enough left", "productId": by_id[sid].product_id})
        if old := db.scalar(select(K).where(K.key == key, K.stock_id == sid).with_for_update()): old.qty, old.until, old.state, old.user_id = q, until, "held", u.id
        else: db.add(K(key=key, stock_id=sid, user_id=u.id, qty=q, until=until))
    db.flush(); return until

def _held(db: Session, key: str): return list(db.scalars(select(K).where(K.key == key, K.state == "held").order_by(K.stock_id).with_for_update().execution_options(populate_existing=True)))

def free(db: Session, key: str) -> int:
    hs = _held(db, key)
    for h in hs: db.execute(update(ST).where(ST.id == h.stock_id).values(held=ST.held - h.qty)); h.state = "freed"
    db.flush(); return len(hs)

def use(db: Session, key: str, ref: str) -> None:
    """Held becomes sold. ref = the order, so that give_back finds exactly these lines."""
    for h in _held(db, key):
        r = db.scalar(select(ST).where(ST.id == h.stock_id).with_for_update().execution_options(populate_existing=True)); before = r.on_hand - r.held + h.qty      # before this order
        r.on_hand -= h.qty; r.held -= h.qty; h.state = "used"; db.add(S.ShopStockMove(stock_id=r.id, key=f"sold:{ref}:{r.id}", kind="sold", qty=-h.qty, ref=ref)); db.flush(); low(db, r, before)

def give_back(db: Session, ref: str, store_id: str) -> None:
    """An order part ended without a sale: what it took comes back, once."""
    for m in db.scalars(select(S.ShopStockMove).join(ST, ST.id == S.ShopStockMove.stock_id).where(S.ShopStockMove.key.like(f"sold:{ref}:%"), ST.store_id == store_id).order_by(ST.id)).all():
        if insert_once(db, S.ShopStockMove, id=M.nid("ssm"), stock_id=m.stock_id, key=f"back:{m.id}", kind="back", qty=-m.qty, ref=ref, by_id="", note="", at=M.now_ms()): db.execute(update(ST).where(ST.id == m.stock_id).values(on_hand=ST.on_hand - m.qty))
    db.flush()

def sold_elsewhere(db: Session, s: S.ShopStore, ref: str, want: list[tuple[str, int]]) -> list[str]:
    """Sold in another of our apps (own_apps): (the store's own code, pieces) taken from the same shelf, once per ref. Codes nobody uses are left out. What isn't on the shelf can't be taken: their names come back, so the store looks."""
    need: dict[str, int] = {}; short = []
    for sku, q in want:
        if sku: need[sku] = need.get(sku, 0) + q
    I, V = S.ShopItem, S.ShopVariant; at = {(p, ""): k for p, k in db.execute(select(I.product_id, I.sku).where(I.store_id == s.id, I.sku.in_(need)))} | {(p, v): k for p, v, k in db.execute(select(V.product_id, V.id, V.sku).join(I, I.product_id == V.product_id).where(I.store_id == s.id, V.sku.in_(need)))}
    if not at: return []
    for r in db.scalars(select(ST).where(ST.store_id == s.id, ST.product_id.in_({p for p, _ in at})).order_by(ST.id).with_for_update().execution_options(populate_existing=True)).all():
        q = need.get(at.get((r.product_id, r.variant_id)) or "", 0); n = min(q, r.on_hand - r.held); before = r.on_hand - r.held
        if not q or not insert_once(db, S.ShopStockMove, id=M.nid("ssm"), stock_id=r.id, key=f"sold:{ref}:{r.id}", kind="sold", qty=-n, ref=ref, by_id="", note="", at=M.now_ms()): continue
        r.on_hand -= n; db.flush(); low(db, r, before)
        if n < q: short.append(db.get(M.Product, r.product_id).title)
    return short

def add(db: Session, s: S.ShopStore, product: str, variant: str, qty: int, kind: str, key: str, by: str, note: str = "") -> S.ShopStock:
    """The store's own change. fixed: qty is the number counted on the shelf; below what buyers are paying for right now it can't go."""
    if kind not in KINDS and kind != "fixed": raise HTTPException(422, "Unknown kind of change")
    if not 0 <= qty <= 1_000_000 or (kind != "fixed" and not qty): raise HTTPException(422, "How many?")
    insert_once(db, ST, id=M.nid("ssk"), store_id=s.id, product_id=product, variant_id=variant, on_hand=0, held=0, damaged=0)
    r = db.scalar(select(ST).where(ST.store_id == s.id, ST.product_id == product, ST.variant_id == variant).with_for_update().execution_options(populate_existing=True))
    diff = qty - r.on_hand if kind == "fixed" else KINDS[kind] * qty; before = r.on_hand - r.held
    if not insert_once(db, S.ShopStockMove, id=M.nid("ssm"), stock_id=r.id, key=f"{s.id}:{key}"[:120], kind=kind, qty=diff, ref="", by_id=by, note=note[:200], at=M.now_ms()): return r      # the same key again
    if r.on_hand + diff < r.held: raise HTTPException(409, f"{r.held} are being bought right now. The count can't go below that")
    r.on_hand += diff; r.damaged += qty if kind == "damaged" else 0; db.flush(); low(db, r, before); return r

def sweep(db: Session) -> int:
    """Holds whose time is over: the pieces can be bought again."""
    n = 0
    for key in list(db.scalars(select(K.key).where(K.state == "held", K.until < M.now_ms()).distinct().limit(500))): n += free(db, key); db.commit()
    return n
