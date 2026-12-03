"""HGV2-23 (vlq #174) · Paid files: preview vs download, access history, revoke, watermark label, rights declaration.

Builds on the store (routes_store, #259): `owns()` is still the only gate, and it now also says no when access was
revoked. Paid files are never public; buyers get short-lived signed links.

  previewUrl           an optional public sample (cover, first page) the creator uploads; anyone can see it
  GET  /store/products/{id}/access?mode=open|download   owners only; logged; returns the signed link + watermark label
  GET  /me/purchases/{id}/history                       your own opens/downloads of an item
  GET  /store/products/{id}/buyers                      creator: buyers, access counts, revoked or not (no other data)
  POST /store/products/{id}/revoke {userId, reason}     creator or finance staff; the buyer is told why; audited
  POST /store/products/{id}/restore {userId}            undo a revoke
Rights: a paid item can only be listed after the creator declares they own the rights to sell the file (time stored).
Watermark: every link carries `watermark` ("Licensed to @handle · <order>") for the app to overlay on previews and
pages. It deters casual sharing; it can't stop a determined copier, and the response says so."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, select, func, union
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from .ratelimit import write_limit
from .security import audit, current_user
from .perms import user_perms

router = APIRouter()


class ProductAccess(Base):
    __tablename__ = "product_access"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[str] = mapped_column(String(40), index=True); user_id: Mapped[str] = mapped_column(String(40), index=True)
    mode: Mapped[str] = mapped_column(String(8)); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)

class ProductRevocation(Base):
    __tablename__ = "product_revocations"
    product_id: Mapped[str] = mapped_column(String(40), primary_key=True); user_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    by: Mapped[str] = mapped_column(String(120)); reason: Mapped[str] = mapped_column(String(300)); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


def revoked(db: Session, uid: str, pid: str) -> bool: return db.get(ProductRevocation, (pid, uid)) is not None

def log(db: Session, pid: str, uid: str, mode: str): db.add(ProductAccess(product_id=pid, user_id=uid, mode=mode))

def watermark(db: Session, u: M.User, p: M.Product) -> str:
    oid = db.scalar(select(M.Order.id).where(M.Order.user_id == u.id, M.Order.kind == "product", M.Order.ref_id == p.id, M.Order.status == "paid").limit(1))
    return f"Licensed to {u.handle}" + (f" · {oid}" if oid else "")

def _product(db: Session, pid: str) -> M.Product:
    p = db.get(M.Product, pid)
    if not p: raise HTTPException(404, "Product not found")
    return p

def _staff(db: Session, a: M.User) -> bool: return a.role == "owner" or "finance.write" in user_perms(db, a)

def _can_manage(db: Session, a: M.User, p: M.Product):
    if a.id != p.creator_id and not _staff(db, a): raise HTTPException(403, "Only the creator or finance staff can do this")

def _bought(p: M.Product):
    """Who paid for it or took it for free. By creator first: that column has an index, ref_id has none."""
    return union(select(M.Order.user_id.label("uid")).where(M.Order.creator_id == p.creator_id, M.Order.kind == "product", M.Order.ref_id == p.id, M.Order.status == "paid"),
                 select(M.StoreClaim.user_id.label("uid")).where(M.StoreClaim.product_id == p.id)).subquery()

def _may_restore(db: Session, a: M.User, r: ProductRevocation) -> bool:
    """The creator undoes their own removals, also under an earlier handle; what staff removed, staff give back."""
    return _staff(db, a) or r.by == a.handle or db.scalar(select(M.HandleChange.id).where(M.HandleChange.user_id == a.id, M.HandleChange.old == r.by).limit(1)) is not None

@router.get("/me/purchases/{pid}/history")
def history(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return [{"mode": x.mode, "at": x.at} for x in db.scalars(select(ProductAccess).where(ProductAccess.product_id == pid, ProductAccess.user_id == u.id)
                                                            .order_by(ProductAccess.at.desc()).limit(200))]

@router.get("/store/products/{pid}/buyers")
def buyers(pid: str, after: str = Query("", max_length=40), limit: int = Query(50, ge=1, le=100), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A page in a fixed order; the next one starts after the last userId."""
    p = _product(db, pid); _can_manage(db, u, p); b = _bought(p)
    ids = list(db.scalars(select(b.c.uid).where(b.c.uid > after).order_by(b.c.uid).limit(limit)))
    paid = {o.user_id: o for o in db.scalars(select(M.Order).where(M.Order.creator_id == p.creator_id, M.Order.kind == "product", M.Order.ref_id == pid, M.Order.status == "paid", M.Order.user_id.in_(ids)))}
    counts = dict(db.execute(select(ProductAccess.user_id, func.count()).where(ProductAccess.product_id == pid, ProductAccess.user_id.in_(ids)).group_by(ProductAccess.user_id)).all())
    rev = {r.user_id: r for r in db.scalars(select(ProductRevocation).where(ProductRevocation.product_id == pid, ProductRevocation.user_id.in_(ids)))}
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_(ids)))}
    return [{"userId": i, "handle": users[i].handle if i in users else None, "orderId": paid[i].id if i in paid else None,
             "opens": counts.get(i, 0), "revoked": i in rev, "revokeReason": rev[i].reason if i in rev else None, "canRestore": i in rev and _may_restore(db, u, rev[i])} for i in ids]

class RevokeIn(BaseModel): userId: str = Field(max_length=40); reason: str = Field(min_length=5, max_length=300)

@router.post("/store/products/{pid}/revoke")
def revoke(pid: str, b: RevokeIn, u: M.User = Depends(write_limit("comment")), db: Session = Depends(get_db)):
    from .routes_meetings import check_words
    p = _product(db, pid); _can_manage(db, u, p); got = _bought(p)
    if b.userId == p.creator_id: raise HTTPException(400, "The creator always keeps access")
    if not db.scalar(select(got.c.uid).where(got.c.uid == b.userId)): raise HTTPException(404, "This person hasn't bought it")
    check_words(b.reason)      # the buyer reads it
    if u.id != p.creator_id:      # staff, while storeRevoke is ON: what was paid for needs a second person, here too
        from . import store_revoke as SR
        if SR.on(db):
            r = SR._apply(db, {"productId": pid, "userId": b.userId, "revoked": True, "reason": b.reason.strip(), "ask": True}, u); return r if not isinstance(r, dict) else {"ok": True}
    r = db.get(ProductRevocation, (pid, b.userId))
    if not r:
        db.add(ProductRevocation(product_id=pid, user_id=b.userId, by=u.handle, reason=b.reason.strip()))
        db.add(M.Notice(user_id=b.userId, kind="system", title="Access removed", body=f"You can no longer open “{p.title}”. Reason: {b.reason.strip()}", route="Purchases"))
    elif u.id != p.creator_id: r.by, r.reason = u.handle, b.reason.strip()      # staff take over a creator's removal: the creator can't undo it then
    audit(db, u.handle, "store.revoke", f"{pid} {b.userId} {b.reason}"[:300]); db.commit(); return {"ok": True}

class RestoreIn(BaseModel): userId: str = Field(max_length=40)

@router.post("/store/products/{pid}/restore")
def restore(pid: str, b: RestoreIn, u: M.User = Depends(write_limit("comment")), db: Session = Depends(get_db)):
    p = _product(db, pid); _can_manage(db, u, p)
    r = db.get(ProductRevocation, (pid, b.userId))
    if r and not _may_restore(db, u, r): raise HTTPException(403, "VibeLoop staff removed this access")
    if r: db.delete(r)
    audit(db, u.handle, "store.restore", f"{pid} {b.userId}"); db.commit(); return {"ok": True}
