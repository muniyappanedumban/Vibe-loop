"""Local Business Buzz (Social roadmap SOC-125): verified organisations post short updates — news, an offer or an event —
and people see the ones from businesses in their area. Area = the company's state from its verified GSTIN (the directory
rule in routes_directory.org_state); a company without a GSTIN shows only on its own page. No migration: kv ns "biz_update",
key "<orgId>:<updateId>". Switch user-app setting features.businessBuzz (off by default).

  POST   /org/updates            {kind: news|offer|event, text, validUntil?, imageUrl?, link?}   owner/admin of a verified org
  DELETE /org/updates/{id}
  GET    /org/updates            this organisation's updates (incl. expired)
  GET    /companies/{oid}/updates   live updates of one verified company
  GET    /local/business-updates?state=   live updates near you (default: your profile state)
Rules: up to 5 posts per organisation per day; offers/events must end within 90 days; links must be https; expired,
suspended-business and blocked-owner updates are hidden; updates older than 90 days are pruned.
"""
import re, secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .perms import perm
from .security import current_user, audit

router = APIRouter()
from .config_resolver import BASE
BASE["features"].setdefault("businessBuzz", False)   # off until staff switch it on
NS = "biz_update"
DAY = 86_400_000
KEEP = 90 * DAY
HTTPS = r"^https://[^\s<>\"']{4,300}$"


def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "businessBuzz"): raise HTTPException(403, "Local business updates are turned off")

def _live(v: dict) -> bool:
    now = M.now_ms(); return v.get("at", 0) > now - KEEP and (not v.get("validUntil") or v["validUntil"] > now)

def _org_live(db: Session, oid: str):
    from . import models_ads as A
    from .routes_org import _org
    adv = db.get(A.Advertiser, oid)
    if not adv or adv.status == "suspended": return None, None
    org = _org(db, oid)
    return (adv, org) if org["verification"].get("status") == "verified" else (None, None)

def _json(db: Session, v: dict, adv=None) -> dict:
    out = {k: v.get(k) for k in ("id", "kind", "text", "validUntil", "imageUrl", "link", "at")}
    if adv: out["company"] = {"id": adv.id, "name": adv.business_name, "category": adv.category}
    return out

def prune(db: Session) -> int:
    old = [r for r in db.scalars(select(M.KV).where(M.KV.ns == NS)) if (r.value or {}).get("at", 0) < M.now_ms() - KEEP]
    for r in old: db.delete(r)
    return len(old)


class UpdateIn(BaseModel):
    kind: Literal["news", "offer", "event"] = "news"; text: str = Field(min_length=5, max_length=500)
    validUntil: int | None = None; imageUrl: str | None = Field(default=None, max_length=400); link: str | None = Field(default=None, max_length=300)

@router.post("/org/updates")
def post_update(b: UpdateIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .job_board import _clean
    from .routes_org import my_org, _need
    from .routes_trust import assert_not_restricted
    assert_not_restricted(u); _clean(b.text)
    adv, org, role = my_org(db, u, write=True); _need(role)      # two at once, one after the other: the limit a day holds
    if org["verification"].get("status") != "verified": raise HTTPException(403, "Verify your organisation to post local updates")
    now = M.now_ms()
    if b.kind in ("offer", "event"):
        if not b.validUntil or not now < b.validUntil <= now + 90 * DAY: raise HTTPException(400, "Offers and events need an end date within 90 days")
    elif b.validUntil and not now < b.validUntil <= now + 90 * DAY: raise HTTPException(400, "End date must be within 90 days")
    if b.link and not re.match(HTTPS, b.link): raise HTTPException(400, "Links must start with https://")
    if b.imageUrl:
        if not re.match(r"^/media/[\w.-]+$", b.imageUrl): raise HTTPException(400, "Image must be an upload")
        from .routes_media import mark_public
        mf = db.get(M.MediaFile, b.imageUrl.split("/")[-1].split(".")[0])
        if not mf or mf.owner_id != u.id or mf.kind != "image": raise HTTPException(400, "Use an image you uploaded")
        mark_public(db, b.imageUrl, u)
    mine = [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like(f"{adv.id}:%")))]
    if sum(1 for v in mine if v.get("at", 0) > now - DAY) >= (n := __import__("app.business_plans", fromlist=["limit"]).limit(db, adv, "business_updates", 5)): raise HTTPException(429, f"Up to {n} updates a day")
    uid = "bu_" + secrets.token_hex(5)
    v = {"id": uid, "orgId": adv.id, "by": u.id, "kind": b.kind, "text": " ".join(b.text.split()), "validUntil": b.validUntil,
         "imageUrl": b.imageUrl, "link": b.link, "at": now}
    db.add(M.KV(ns=NS, key=f"{adv.id}:{uid}", value=v))
    audit(db, u.handle, "org.update_post", f"{adv.id} {uid} {b.kind}"); db.commit()
    return _json(db, v, adv)

@router.get("/org/updates")
def my_updates(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_org import my_org
    adv, _, _ = my_org(db, u)
    rows = sorted((r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like(f"{adv.id}:%")))), key=lambda v: -v["at"])
    return {"items": [{**_json(db, v), "live": _live(v)} for v in rows]}

@router.delete("/org/updates/{uid}")
def delete_update(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_org import my_org, _need
    adv, _, role = my_org(db, u); _need(role)
    r = db.get(M.KV, (NS, f"{adv.id}:{uid}"))
    if not r: raise HTTPException(404, "No such update")
    db.delete(r); audit(db, u.handle, "org.update_delete", f"{adv.id} {uid}"); db.commit()
    return {"deleted": True}

@router.get("/companies/{oid}/updates")
def company_updates(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    adv, _ = _org_live(db, oid)
    if not adv: raise HTTPException(404, "Company not found")
    rows = [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like(f"{oid}:%"))) if _live(r.value or {})]
    return {"items": [_json(db, v, adv) for v in sorted(rows, key=lambda v: -v["at"])]}

@router.get("/local/business-updates")
def local_updates(state: str | None = None, following: bool = False, limit: int = Query(30, ge=1, le=100), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .routes_hiring import state_code
    from .routes_directory import org_state
    from .routes_feed import blocked_ids
    st = state_code(state) if state else (u.state or "").upper()
    from .business_page import followed, on as pages_on
    mine = followed(db, u) if following and pages_on(db, u) else None      # R153: the businesses I follow, wherever they are
    if mine is None and not st: return {"needsRegion": True, "state": None, "items": []}
    blocked = blocked_ids(db, u); cache: dict = {}; out = []
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS)):
        v = r.value or {}
        if not _live(v): continue
        oid = v.get("orgId")
        if mine is not None and oid not in mine: continue
        if oid not in cache:
            adv, org = _org_live(db, oid)
            cache[oid] = adv if adv and adv.owner_id not in blocked and (mine is not None or org_state(org.get("legal")) == st) else None
        if cache[oid]: out.append(_json(db, v, cache[oid]))
    out.sort(key=lambda x: -x["at"])
    return {"needsRegion": False, "state": st, "items": out[:limit]}

@router.post("/admin/business-updates/{bid}/remove")
def staff_remove(bid: str, a: M.User = Depends(perm("content")), db: Session = Depends(get_db)):
    """Reported as biz_update:<id>."""
    r = db.get(M.KV, (NS, bid))
    if not r: raise HTTPException(404, "No such update")
    db.add(M.Notice(user_id=r.value["by"], kind="system", title="A business update was removed", body="It broke our rules: " + r.value["text"][:120]))
    db.delete(r); audit(db, a.handle, "business_update.remove", bid); db.commit(); return {"ok": True}
