"""R72 slice 3 (vibeloop7): colour versions of a Kiosk product (the app shows them as swatches). features.productVariants, OFF.

  GET /store/products/{pid}/variants                  [{id, name, hex, previewUrl}]; empty for every product made before (unchanged)
  PUT /store/products/{pid}/variants {variants: [...]} the seller sets up to 12 (name, #rrggbb, an optional preview picture of theirs)
Stored in KV ns "prodvar" (key = the product id; no migration, the Product table has no JSON field). They only show what the versions
look like: no price difference and no separate file or stock per version, and the chosen colour is not part of the order. Those touch
payment and delivery (verified on the server, physical goods have no delivery flow yet), so they are the owner's decision, not built here."""
import secrets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user
from .routes_money import gate

router = APIRouter()
NS = "prodvar"


def _on(db: Session, u: M.User):
    from .realtime import feature
    gate(db, u, "store")
    if not feature(db, u, "productVariants"): raise HTTPException(403, "Product colours are turned off")


class VariantIn(BaseModel):
    id: str | None = Field(default=None, pattern=r"^[\w-]{3,20}$"); name: str = Field(min_length=1, max_length=30)
    hex: str = Field(pattern=r"^#[0-9a-fA-F]{6}$"); previewUrl: str | None = Field(default=None, pattern=r"^/media/[\w.-]+$")
class VariantsIn(BaseModel): variants: list[VariantIn] = Field(max_length=12)


@router.get("/store/products/{pid}/variants")
def get_variants(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    p = db.get(M.Product, pid[:40])
    if not p or (not p.active and p.creator_id != u.id): raise HTTPException(404, "Product not found")
    r = db.get(M.KV, (NS, p.id)); return {"variants": list((r.value or {}).get("variants") or []) if r else []}


@router.put("/store/products/{pid}/variants")
def put_variants(pid: str, b: VariantsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    p = db.get(M.Product, pid[:40])
    if not p or p.creator_id != u.id: raise HTTPException(404, "Product not found")
    for v in b.variants:
        if v.previewUrl:
            mf = db.get(M.MediaFile, v.previewUrl.split("/")[-1].split(".")[0])
            if not mf or mf.owner_id != u.id: raise HTTPException(400, "Use a picture you uploaded")
    out = [{"id": v.id or secrets.token_hex(4), "name": v.name.strip(), "hex": v.hex.upper(), "previewUrl": v.previewUrl} for v in b.variants]
    r = db.get(M.KV, (NS, p.id))
    if not out:
        if r: db.delete(r)
    elif r: r.value = {"variants": out}
    else: db.add(M.KV(ns=NS, key=p.id, value={"variants": out}))
    db.commit(); return {"variants": out}
