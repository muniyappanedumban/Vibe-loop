"""Turn it round (features.spinView, OFF; owner yes 26 Dec 2026): a store takes 8 to 36 photos while going round a thing, the buyer turns it with a finger. No 3D file and no paid service: plain photos, one after another.
Extends the shop: the product, its store and the rules of who may sell stay where they are (shop_view, shop_base); here are only the photos of the turn.
  GET /shop/products/{pid}/spin · GET|PUT|DELETE /shop/stores/{sid}/products/{pid}/spin {pictures}
  Staff: GET /admin/spins?state= · POST /admin/spins/{pid} {ok, note} · App settings: most photos, most megabytes of one store, which stores, whether staff look first
KV spinview {pid} {store, by, pictures, bytes, state: wait|open|off, note, at}."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, near_base as N, shop_admin as SA, shop_base as B
from .db import get_db
from .kvutil import kv_lock, kv_ms
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

KEY, NS, LEAST, TOP = "spinView", "spinview", 8, 36
router = APIRouter(tags=["spin-view"])
SA.PARTS.setdefault(KEY, ("Turn it round", "A store shows a product from all sides: 8 to 36 photos, and the buyer turns it with a finger.", "Who sells"))


def _choice(db: Session, name: str, usual):
    from .user_app import setting
    v = setting(db, f"defaults.engines.{name}"); return usual if v is None else v

def _file(db: Session, url: str) -> M.MediaFile | None: return db.get(M.MediaFile, url.split("/")[-1].split("?")[0].split(".")[0])
def _shown(db: Session, v: dict) -> list[str]:
    """The photos that may be seen now; one the safety check took away is left out, and too few of them are no turn."""
    from .town_common import visible_file
    l = [p for p in v.get("pictures") or [] if visible_file(db, p)]; return l if len(l) >= LEAST else []

def _seller(db: Session, u: M.User, sid: str, pid: str):
    from .routes_shop_store import _own
    s = B.store_of(db, u, sid, "products"); _own(db, s, pid, False)
    if not B.on(db, u, KEY, s): raise HTTPException(404, "Not available")
    return s

def _most(db: Session, u: M.User) -> int: return N.count(db, u, "limits.spinPhotos", 24, LEAST, TOP)
def _used(db: Session, sid: str, but: str) -> int: return sum(int(r.value.get("bytes") or 0) for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["store"].as_string() == sid)) if r.key != but)
def _mine(db: Session, u: M.User, s, pid: str) -> dict:
    v = N.get(db, NS, pid); return {"pictures": v.get("pictures") or [], "state": v.get("state") or "none", "note": v.get("note"), "most": _most(db, u), "least": LEAST, "may": _choice(db, "spinSellers", "all") != "business" or bool(s.advertiser_id),
                                    "left": max(0, N.count(db, u, "limits.spinStoreMB", 300, 5, 20_000) - _used(db, s.id, pid) // 1_000_000)}


@router.get("/shop/products/{pid}/spin")
def turn(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .shop_view import one
    x = one(db, u, pid[:40])
    if not x: raise HTTPException(404, "Not available")
    v = N.get(db, NS, x[0].product_id) if B.on(db, u, KEY, x[2]) else {}; return {"pictures": _shown(db, v) if v.get("state") == "open" else []}


class SpinIn(BaseModel): pictures: list[str] = Field(min_length=LEAST, max_length=TOP)

@router.get("/shop/stores/{sid}/products/{pid}/spin")
def store_look(sid: str, pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _mine(db, u, _seller(db, u, sid, pid), pid)

@router.put("/shop/stores/{sid}/products/{pid}/spin")
def store_set(sid: str, pid: str, b: SpinIn, u: M.User = Depends(write_limit("shop_many")), db: Session = Depends(get_db)):
    s = _seller(db, u, sid, pid); had = N.get(db, NS, pid).get("pictures") or []
    if not _mine(db, u, s, pid)["may"]: raise HTTPException(403, "Only stores with a checked business can do this now")
    if len(b.pictures) > _most(db, u): raise HTTPException(400, f"At most {_most(db, u)} photos")
    if len(set(b.pictures)) < len(b.pictures): raise HTTPException(400, "A photo is there twice")
    B.files(db, u, b.pictures, TOP, had); files = [_file(db, p) for p in b.pictures]
    if any(f is None or f.kind != "image" for f in files): raise HTTPException(400, "Only photos can go in")
    size = sum(f.size or 0 for f in files)
    if size + _used(db, sid, pid) > N.count(db, u, "limits.spinStoreMB", 300, 5, 20_000) * 1_000_000: raise HTTPException(409, "The photos of your store take too much room. Take fewer, or remove a turn of another product")
    r = kv_lock(db, NS, pid, {}); was = r.value or {}; same = b.pictures == had and was.get("state") in ("open", "off")      # what staff said stays with the same photos
    state = was["state"] if same else "wait" if _choice(db, "spinReview", True) is True or was.get("state") == "off" else "open"      # after a no somebody always looks again
    r.value = {"store": sid, "by": u.id, "pictures": b.pictures, "bytes": size, "state": state, "note": was.get("note") if same else None, "at": M.now_ms()}; db.commit(); return _mine(db, u, s, pid)

@router.delete("/shop/stores/{sid}/products/{pid}/spin")
def store_drop(sid: str, pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_shop_store import _own
    _own(db, B.store_of(db, u, sid, "products"), pid, False); r = db.get(M.KV, (NS, pid))      # taking it away works also while the part is off
    if r: db.delete(r); db.commit()
    return {"ok": True}


@router.get("/admin/spins")
def desk(state: Literal["wait", "open", "off"] = "wait", q: str = Query("", max_length=40), a=Depends(perm("moderation.read")), db: Session = Depends(get_db)):
    from . import models_shop as S
    rows = db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["state"].as_string() == state).order_by(kv_ms("at").desc()).limit(200)).all(); out = []
    for r in rows:
        p, s = db.get(M.Product, r.key), db.get(S.ShopStore, r.value["store"])
        if q and q.lower() not in f"{p.title if p else ''} {s.name if s else ''}".lower(): continue
        out.append({"id": r.key, "product": p.title if p else None, "store": s.name if s else None, "pictures": _shown(db, r.value), "n": len(r.value["pictures"]), "bytes": r.value["bytes"], "note": r.value.get("note"), "at": r.value["at"]})
    return {"items": out[:60]}

class SayIn(BaseModel): ok: bool; note: str = Field("", max_length=200)

@router.post("/admin/spins/{pid}")
def decide(pid: str, b: SayIn, a=Depends(perm("moderation.write")), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, pid))
    if not r: raise HTTPException(404, "Not found")
    if not b.ok and len(b.note.strip()) < 5: raise HTTPException(400, "Write why: the store reads it")
    v = r.value = {**r.value, "state": "open" if b.ok else "off", "note": None if b.ok else b.note.strip()}; audit(db, a.handle, "spin.show" if b.ok else "spin.hide", f"{pid}: {b.note.strip()}"[:300]); db.commit()
    p = db.get(M.Product, pid); N.tell(v["by"], "People can turn it now" if b.ok else "These photos are not shown", f"{p.title if p else 'Your product'}{'' if b.ok else ': ' + v['note']}", "SpinMake", {"id": v["store"], "product": pid}); return {"ok": True}
