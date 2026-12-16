"""Gap L199 sticker store (11 Dec, owner via vibeloop1: option a). features.stickerStore, OFF by default.

Packs are new LoopVib art the admin uploads; nothing built in is ever sold (the free stickers stay free). There are no packs until the
admin uploads art, and none is invented here.
Admin (perm config), every action audited:
  GET    /admin/sticker-packs                 every pack: draft and live
  PUT    /admin/sticker-packs/{pid} {title, art: [/media/ image urls], priceCode}   a DRAFT: images the drafter uploaded, scanned clean
  POST   /admin/sticker-packs/{pid}/publish   live; a DIFFERENT staff member than the drafter (two people, as prices)
                                              and an approved rights record (Admin > Rights: type sticker, reference = the pack id). Without
                                              one that is valid today the pack is neither published, listed nor sold; owners keep theirs
  POST   /admin/sticker-packs/{pid}/off       taken off sale; people who own it keep it
Users:
  GET    /sticker-packs                       live packs, each with its price from the price book, or "not available" while the price
                                              item is missing or inactive (the admin sets prices through the price book's two-person publish)
  GET    /me/sticker-packs                    the packs I own
Ownership is written ONLY by grant() (called from the price book's verified-webhook path; never from the client) and is erased with the
person. KV: "stickerpack" <pid> {draft, live, history}; "stickerown" "<uid>:<pid>" {orderId, at}."""
import re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .feature_registry import META
from .db import get_db
from . import models as M, rights
from .security import audit, current_user
from .perms import perm

BASE["features"].setdefault("stickerStore", False)
META["stickerStore"] = ("glow", "vibeloop6", "money", [])
router = APIRouter()
NS, OWN, MAX_ART, KEEP = "stickerpack", "stickerown", 40, 10
PID = r"^[a-z0-9_]{2,30}$"


class PackIn(BaseModel):
    title: str = Field(min_length=1, max_length=40)
    art: list[str] = Field(min_length=1, max_length=MAX_ART)
    priceCode: str = Field(pattern=r"^stickers\.[a-z0-9_]{1,40}$")      # a price-book item in the "stickers" section


def _on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return bool(u) and bool(feature(db, u, "stickerStore"))


def _row(db: Session, pid: str) -> M.KV:
    if not re.match(PID, pid): raise HTTPException(404, "No such pack")
    r = db.get(M.KV, (NS, pid))
    if not r: r = M.KV(ns=NS, key=pid, value={"draft": None, "live": None, "history": []}); db.add(r)
    return r


def owns(db: Session, uid: str, pid: str) -> bool:
    return db.get(M.KV, (OWN, f"{uid}:{pid}")) is not None


def grant(db: Session, uid: str, pid: str, order_id: str) -> None:
    """Called only from the price book's verified-webhook path (price_book.on_paid). Idempotent."""
    from .kvutil import insert_once          # two webhooks at once: the second is a quiet no-op, never a 500
    insert_once(db, M.KV, ns=OWN, key=f"{uid}:{pid}", value={"orderId": order_id, "at": M.now_ms()})


def published_art(db: Session) -> set[str]:
    """Media ids of art in LIVE sticker packs and LIVE VibeMarks: kept when the staff member who drafted it is erased (people paid for
    packs; marks are the app's own). Drafts aren't in here: they go with the staff member."""
    ids: set[str] = set()
    for ns, keys in (("stickerpack", ("art",)), ("vibemark", ("light", "dark", "active", "disabled"))):
        for r in db.scalars(select(M.KV).where(M.KV.ns == ns)):
            lv = (r.value or {}).get("live") or {}
            for k in keys:
                for url in (lv.get(k) if isinstance(lv.get(k), list) else [lv.get(k)]):
                    if isinstance(url, str) and url.startswith("/media/"): ids.add(url.rsplit("/", 1)[-1].split(".", 1)[0])
    return ids


def for_sale(db: Session, u: M.User, pid: str, code: str) -> bool:
    """Quote-time check (price_book.quote): the store is on, the pack is live, on sale, priced with this code, and not owned yet."""
    r = db.get(M.KV, (NS, pid)); lv = (r.value or {}).get("live") if r else None
    return bool(_on(db, u) and lv and not lv.get("off") and rights.usable(db, "sticker", pid) and lv.get("priceCode") == code and not owns(db, u.id, pid))


def _price(db: Session, code: str) -> dict | None:
    from .price_book import PriceItem
    i = db.get(PriceItem, code)
    return {"code": i.code, "price": i.price} if i and i.active and i.price > 0 else None      # no price set: not for sale


@router.get("/sticker-packs")
def packs(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u): raise HTTPException(404, "Not available")
    out = []; free = rights.usable_ids(db, "sticker") if rights.settings(db)["enforce"] else None      # rights: asked once, not per pack
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS).order_by(M.KV.key)):
        lv = (r.value or {}).get("live")
        if not lv or lv.get("off") or free is not None and r.key not in free: continue
        p = _price(db, lv["priceCode"]); mine = owns(db, u.id, r.key)
        out.append({"id": r.key, "title": lv["title"], "art": lv["art"], "owned": mine, "price": p["price"] if p else None, "priceCode": p["code"] if p else None,
                    "available": mine or p is not None})
    return {"items": out}


@router.get("/me/sticker-packs")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u): raise HTTPException(404, "Not available")
    ids = [r.key.split(":", 1)[1] for r in db.scalars(select(M.KV).where(M.KV.ns == OWN, M.KV.key.startswith(u.id + ":", autoescape=True)))]
    out = []
    for pid in ids:
        r = db.get(M.KV, (NS, pid)); lv = (r.value or {}).get("live") if r else None
        if lv: out.append({"id": pid, "title": lv["title"], "art": lv["art"]})       # owners keep a pack even after it's off sale
    return {"items": out}


@router.get("/admin/sticker-packs")
def admin_list(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    return {"items": [{"id": r.key, **(r.value or {})} for r in db.scalars(select(M.KV).where(M.KV.ns == NS).order_by(M.KV.key))]}


@router.put("/admin/sticker-packs/{pid}")
def draft(pid: str, b: PackIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    from .motion_cfg import clean_image
    for url in b.art:
        if clean_image(db, url).owner_id != a.id: raise HTTPException(400, "Use images you uploaded yourself")   # validated image, scanned clean
    r = _row(db, pid)
    r.value = {**r.value, "draft": {"title": b.title.strip(), "art": list(dict.fromkeys(b.art)), "priceCode": b.priceCode, "by": a.id, "at": M.now_ms()}}
    audit(db, a.handle, "stickerpack.draft", pid); db.commit(); return r.value


@router.post("/admin/sticker-packs/{pid}/publish")
def publish(pid: str, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    from .motion_cfg import clean_image
    from .media_publish import publish as go_public
    r = _row(db, pid); d = r.value.get("draft")
    if not d: raise HTTPException(400, "Nothing drafted")
    if d.get("by") == a.id: raise HTTPException(403, "Another staff member must publish what you drafted")
    if not rights.usable(db, "sticker", pid): raise HTTPException(409, f"First add the rights of this pack in Rights and have them approved (type sticker, reference {pid})")
    for url in d["art"]: mf = clean_image(db, url); go_public(db, mf, mf.owner_id)     # the one door that makes a file public, as its uploader
    hist = ([r.value["live"]] if r.value.get("live") else []) + list(r.value.get("history") or [])
    ver = 1 + max([h.get("version", 0) for h in hist] + [0])
    r.value = {"draft": None, "live": {"title": d["title"], "art": d["art"], "priceCode": d["priceCode"], "draftedBy": d["by"], "version": ver,
                                        "publishedBy": a.id, "publishedAt": M.now_ms()}, "history": hist[:KEEP]}
    audit(db, a.handle, "stickerpack.publish", f"{pid} v{ver}"); db.commit(); return r.value


@router.post("/admin/sticker-packs/{pid}/off")
def off(pid: str, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    r = _row(db, pid); lv = r.value.get("live")
    if not lv: raise HTTPException(404, "Not live")
    r.value = {**r.value, "live": {**lv, "off": True}}; audit(db, a.handle, "stickerpack.off", pid); db.commit(); return r.value
