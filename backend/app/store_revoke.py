"""Finance staff take back or give back somebody's access to a file in the creator store, after misuse such as passing the file on (R114 port of paid_files.py, 7a0fdc288, without its tables).
Never the creator: what was paid for isn't taken back by the seller, and a refund is a separate decision. The buyer is told why. features.storeRevoke, OFF: 404 for taking back; what was taken
back stays so, and can be given back, also when the switch goes OFF. KV store_revoked/<product>:<person> = {by, reason, at}."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE, resolve
from .db import get_db
from .feature_registry import META
from .kvutil import kv_put
from .perms import perm
from .security import audit

router = APIRouter(tags=["store"])
BASE["features"].setdefault("storeRevoke", False); META["storeRevoke"] = ("money", "vibeloop2", "normal", ["store"])
NS = "store_revoked"

def revoked(db: Session, uid: str, pid: str) -> bool: return db.get(M.KV, (NS, f"{pid}:{uid}")) is not None

class RevokeIn(BaseModel): productId: str = Field(max_length=39); userId: str = Field(max_length=40); revoked: bool; reason: str = Field(min_length=5, max_length=300)

@router.put("/admin/store/access")
def put_access(b: RevokeIn, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    from .routes_store import owns
    if b.revoked and resolve(db, None)["features"].get("storeRevoke") is not True: raise HTTPException(404, "Not found")
    p, who = db.get(M.Product, b.productId), db.get(M.User, b.userId)
    if not p or not who or (who.settings or {}).get("deletedAt"): raise HTTPException(404, "Not found")
    if a.id in (p.creator_id, who.id): raise HTTPException(403, "Somebody else has to decide this")
    if who.id == p.creator_id: raise HTTPException(400, "The creator always keeps access")
    was = revoked(db, who.id, p.id)
    if b.revoked and not was:
        if not owns(db, who, p): raise HTTPException(409, "This person doesn't have this item")
        kv_put(db, NS, f"{p.id}:{who.id}", {"by": a.handle, "reason": b.reason.strip(), "at": M.now_ms()})
    if not b.revoked and was: db.delete(db.get(M.KV, (NS, f"{p.id}:{who.id}")))
    if b.revoked != was:
        db.add(M.Notice(user_id=who.id, kind="system", title="Access removed" if b.revoked else "Access given back", body=f"“{p.title}”: {b.reason.strip()}"))
        audit(db, a.handle, "store.access", f"{p.id} {who.id} revoked={b.revoked}")
    db.commit(); return {"productId": p.id, "userId": who.id, "revoked": b.revoked}
