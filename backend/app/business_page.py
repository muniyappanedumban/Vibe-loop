"""R153 business profile: the page customers see, on the business account people already have (advertisers + routes_org).
Switch features.businessPage (OFF). A business may have a page without GST, Udyam, CIN or FSSAI: it then says "not verified",
shows no contact details, and takes no enquiries, jobs or updates (those rules are older and stay).

  GET  /org/page            my business's page as I edit it, with my role            any member
  PUT  /org/page            {live, handle, about, logo, cover, hours, showPhone, showAddress}   owner/admin (the last two: owner only)
  GET  /companies/{id|@id}  the public page (routes_hiring.company_page) carries it under "page"
  PUT  /companies/{id}/follow {on}      people see the number of followers, never who
  POST /admin/orgs/{id}/page/remove {reason}      staff take the page down; the business is told why, and may appeal in Speak Up
State: KV biz_prof (key = business, value.owner = who loses it when their account is deleted), KV biz_handle (its @ID: v2common.handle_problem refuses it
to people), KV biz_taken (what staff took down, for an appeal), edges kind "bizfollow", media_uses place "biz_prof". No migration."""
import re
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M, models_ads as A
from .security import current_user, audit
from .ratelimit import write_limit
from .kvutil import kv_put
from .perms import perm

router = APIRouter()
NS, HANDLES, TAKEN, FOLLOW, MAX_FOLLOWS, DAY = "biz_prof", "biz_handle", "biz_taken", "bizfollow", 500, 86_400_000
CLOSED = ("suspended", "rejected")      # staff said no to this business
HANDLE_EVERY = 30 * DAY
TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
IST = timezone(timedelta(hours=5, minutes=30))


def on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return bool(feature(db, u, "businessPage"))

def _need_on(db, u):
    if not on(db, u): raise HTTPException(403, "Business pages are turned off")

def page(db: Session, oid: str) -> dict:
    r = db.get(M.KV, (NS, oid), populate_existing=True); return dict(r.value or {}) if r else {}

def resolve(db: Session, ref: str, u: M.User) -> str:
    """'@shopkart' → the business's id. The page itself is the truth: the @ID's row alone names nobody."""
    if not ref.startswith("@"): return ref
    if not on(db, u): return ""
    from .v2common import bare_handle
    h = bare_handle(ref); r = db.get(M.KV, (HANDLES, h)); oid = (r.value or {}).get("biz") if r else None
    return oid if oid and page(db, oid).get("handle") == h else ""

# LoopVib Business step 1 (owner 14 Dec): what kind of business it is, the buttons under its name, and the days it stays shut.
# The kind of business is the one the business account already has (routes_advertisers.CATEGORIES): one list, one place it is kept.
BUTTONS = ("message", "call", "directions")

def closed_today(closed: list | None, now: datetime | None = None) -> bool:
    return (now or datetime.now(IST)).strftime("%Y-%m-%d") in (closed or [])

def open_now(hours: list | None, now: datetime | None = None, closed: list | None = None) -> bool | None:
    """Monday first, India time. A day that closes earlier than it opens runs past midnight. A day the business marked shut is shut."""
    if not hours or not any(hours): return None
    now = now or datetime.now(IST)
    if closed_today(closed, now): return False
    t = now.strftime("%H:%M"); d = now.weekday(); today, before = hours[d], hours[d - 1]
    if today and (today["open"] <= t < today["close"] if today["open"] < today["close"] else t >= today["open"]): return True
    return bool(before and before["close"] < before["open"] and t < before["close"])

def visible(db: Session, adv: A.Advertiser | None, u: M.User) -> dict | None:
    """The page, if this person may see it."""
    if not adv or adv.status in CLOSED or not on(db, u): return None
    p = page(db, adv.id)
    if not p.get("live"): return None
    from .glow_business import allows      # R169 5.2: the business's own "Public Visibility" (only while glowBusiness is on)
    if adv.owner_id != u.id and not allows(db, adv.id, "publicVisibility"): return None
    from .leaving import blocked_between
    if adv.owner_id != u.id and blocked_between(db, u.id, adv.owner_id): return None      # also when the owner is suspended or leaving
    return p

def public_json(db: Session, adv: A.Advertiser, p: dict, u: M.User, verified: bool) -> dict:
    n = db.scalar(select(func.count()).select_from(M.Edge).where(M.Edge.kind == FOLLOW, M.Edge.target == adv.id)) or 0
    out = {"handle": "@" + p["handle"], "about": p.get("about") or "", "logo": p.get("logo"), "cover": p.get("cover"), "hours": p.get("hours"), "openNow": open_now(p.get("hours"), closed=p.get("closed")),
           "category": adv.category or "other", "closedToday": closed_today(p.get("closed")), "closed": [d for d in p.get("closed") or [] if d >= datetime.now(IST).strftime("%Y-%m-%d")][:10],
           "followers": n, "following": db.get(M.Edge, (u.id, FOLLOW, adv.id)) is not None}
    # Nobody types a phone number or an address here, it could be a stranger's: the number is the owner's own, proved by code, the address the one staff checked.
    owner = db.get(M.User, adv.owner_id)
    from .routes_org import _org
    from .glow_business import community_of
    out["community"] = community_of(db, adv, u)      # R169: the business's Town, while its Glow setting allows it
    out = {**out, "phone": owner.phone if verified and p.get("showPhone") and owner and owner.phone_verified else None,
           "address": _org(db, adv.id)["legal"].get("address") if verified and p.get("showAddress") else None}
    want = p.get("buttons") or {}      # a button shows only when there is something real behind it: Call needs the shown number, Directions the shown address
    out["buttons"] = [k for k in BUTTONS if want.get(k) and (k == "message" or (k == "call" and out["phone"]) or (k == "directions" and out["address"]))]
    return out


class Hours(BaseModel): open: str = Field(pattern=TIME.pattern); close: str = Field(pattern=TIME.pattern)
class PageIn(BaseModel):
    live: bool = True; handle: str = Field(min_length=3, max_length=21); about: str = Field(default="", max_length=600)
    logo: str | None = Field(default=None, max_length=400); cover: str | None = Field(default=None, max_length=400)
    hours: list[Hours | None] | None = Field(default=None, min_length=7, max_length=7)
    showPhone: bool = False; showAddress: bool = False
    # none = keep what is saved, so an older app that doesn't send these never wipes them
    category: str | None = Field(default=None, max_length=40)
    buttons: dict[str, bool] | None = None
    closed: list[str] | None = Field(default=None, max_length=60)

def _mine(db: Session, adv: A.Advertiser, role: str, org: dict) -> dict:
    p = page(db, adv.id)
    return {"orgId": adv.id, "name": adv.business_name, "myRole": role, "verified": org["verification"].get("status") == "verified", "suspended": adv.status == "suspended",
            "page": {k: p.get(k) for k in ("live", "handle", "about", "logo", "cover", "hours", "showPhone", "showAddress", "removed", "buttons", "closed")} | {"category": adv.category or "other"} if p else None,
            "category": adv.category or "other", "categories": list(__import__("app.routes_advertisers", fromlist=["CATEGORIES"]).CATEGORIES),
            "handleFrom": p.get("handleAt", 0) + HANDLE_EVERY if p.get("handleAt") else None}

@router.get("/org/page")
def my_page(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need_on(db, u)
    from .routes_org import my_org
    adv, org, role = my_org(db, u); return _mine(db, adv, role, org)

def _picture(db: Session, url: str | None, had: str | None, u: M.User) -> str | None:
    if not url or url == had: return url or None
    from .routes_uploads import media_for
    from .routes_media import mark_public
    mf = media_for(db, url)
    if not mf or mf.owner_id != u.id or mf.kind != "image" or not re.match(r"^/media/[\w.-]+$", url): raise HTTPException(400, "Use a picture you uploaded")
    mark_public(db, url, u); return url

@router.put("/org/page")
def put_page(b: PageIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    if b.live: _need_on(db, u)      # taking one's own page off always works
    from .routes_org import my_org, _need
    from .v2common import bare_handle, handle_problem
    from .system_voice import impersonates
    adv, org, role = my_org(db, u, write=True); _need(role)      # the workspace lock: two admins never write over each other
    if adv.status in CLOSED and b.live: raise HTTPException(403, "Our team closed this business, so its page can't be shown")
    p = page(db, adv.id)
    if not p: _need_on(db, u)
    now = M.now_ms(); h = bare_handle(b.handle); about = b.about.strip()
    if (p.get("removed") or {}).get("hold"): raise HTTPException(403, "Staff took this page down. Ask about it in Speak Up.")
    if (x := impersonates(about, adv.business_name, h)): raise HTTPException(400, f"Your page can't speak as {x}")
    hours = [x.model_dump() if x else None for x in b.hours] if b.hours else None
    if hours and any(x and x["open"] == x["close"] for x in hours): raise HTTPException(400, "Opening and closing time can't be the same. For the whole day use 00:00 to 23:59")
    if h != p.get("handle"):
        if p.get("handleAt", 0) > now - HANDLE_EVERY: raise HTTPException(409, "A business can change its @ID once in 30 days")
        if err := handle_problem(db, h, db.get(M.User, adv.owner_id)): raise HTTPException(*err)      # holds the @ID until we commit: nobody else gets it meanwhile
        db.add(M.KV(ns=HANDLES, key=h, value={"biz": adv.id, "owner": adv.owner_id}))
        if old := p.get("handle"):
            if r := db.get(M.KV, (HANDLES, old)): db.delete(r)
            db.add(M.HandleChange(user_id=adv.owner_id, old="@" + old, new="@" + h))      # the old one is held for 30 days, as for people
            p["handleAt"] = now
    if b.buttons is not None and set(b.buttons) - set(BUTTONS): raise HTTPException(400, "Unknown button")
    if b.closed is not None:
        for d in b.closed:
            try: datetime.strptime(d, "%Y-%m-%d")
            except ValueError: raise HTTPException(400, "A closed day is written as 2026-12-25")
    if b.category is not None:
        from .routes_advertisers import CATEGORIES
        if b.category not in CATEGORIES: raise HTTPException(400, "Pick one of the listed kinds of business")
        adv.category = b.category
    extra = {"buttons": {k: bool(b.buttons.get(k)) for k in BUTTONS} if b.buttons is not None else p.get("buttons"),
             "closed": sorted(set(b.closed)) if b.closed is not None else p.get("closed")}
    new = {**p, **extra, "owner": adv.owner_id, "live": b.live, "handle": h, "about": about, "hours": hours, **{k: getattr(b, k) if role == "owner" else p.get(k, False) for k in ("showPhone", "showAddress")},
           "logo": _picture(db, b.logo, p.get("logo"), u), "cover": _picture(db, b.cover, p.get("cover"), u), "at": now}
    _pictures(db, adv.id, adv.owner_id, new); kv_put(db, NS, adv.id, new); audit(db, u.handle, "org.page", f"{adv.id} @{h} live={b.live}"); db.commit()
    return _mine(db, adv, role, org)


def _pictures(db: Session, oid: str, owner: str, p: dict) -> set[str]:
    """The page is a place its pictures are used, so a deleted post with the same picture doesn't close them here."""
    from .media_scope import _mid, _set_uses, recompute, EVERYONE
    files = {m for m in (_mid(p.get("logo")), _mid(p.get("cover"))) if m}
    touched = _set_uses(db, "biz_prof", oid, owner, files, EVERYONE if files else None); db.flush(); recompute(db, touched); return touched


class FollowIn(BaseModel): on: bool
@router.put("/companies/{oid}/follow")
def follow(oid: str, b: FollowIn, u: M.User = Depends(write_limit("edge")), db: Session = Depends(get_db)):
    oid = resolve(db, oid, u); e = db.get(M.Edge, (u.id, FOLLOW, oid))
    if not b.on:
        if e: db.delete(e); db.commit()
        return {"following": False}      # leaving always works, whatever became of the page
    _need_on(db, u); adv = db.get(A.Advertiser, oid)
    if not visible(db, adv, u): raise HTTPException(404, "Company not found")
    if adv.owner_id == u.id: raise HTTPException(400, "This is your own business")
    if not e:
        if (db.scalar(select(func.count()).select_from(M.Edge).where(M.Edge.user_id == u.id, M.Edge.kind == FOLLOW)) or 0) >= MAX_FOLLOWS: raise HTTPException(409, f"You can follow up to {MAX_FOLLOWS} businesses")
        from sqlalchemy.dialects.postgresql import insert
        db.execute(insert(M.Edge).values(user_id=u.id, kind=FOLLOW, target=oid, at=M.now_ms()).on_conflict_do_nothing()); db.commit()
    return {"following": True}

def followed(db: Session, u: M.User) -> set[str]: return set(db.scalars(select(M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind == FOLLOW)))


# ---------- staff ----------
def _shown(db: Session, oid: str, mid: str) -> bool:
    """Does an update or an ad of this business still show the picture?"""
    from sqlalchemy import String, cast
    like = f"%/media/{mid}.%"
    if (w := db.get(M.KV, ("biz_web", oid))) and any(f"/media/{mid}." in str((x or {}).get("image") or "") for x in (w.value.get("live"), (w.value.get("next") or {}).get("page"))): return True      # its website page (biz_webpage.py)
    return bool(db.scalar(select(M.KV.key).where(M.KV.ns == "biz_update", M.KV.value["orgId"].as_string() == oid, M.KV.value["imageUrl"].as_string().like(like)).limit(1))
                or db.scalar(select(A.Campaign.id).where(A.Campaign.advertiser_id == oid, cast(A.Campaign.creative, String).like(like)).limit(1)))

def take_down(db: Session, oid: str, reason: str, by: str) -> str | None:
    """Texts and pictures leave the page, the @ID stays with the business, and it can't go live again until staff say so. Staff keep a copy for an appeal;
    its pictures are closed unless they are used somewhere else."""
    from .routes_org import lock
    adv = db.get(A.Advertiser, oid)
    if adv: lock(db, oid)
    p = page(db, oid)
    if not adv or not p: return None
    if not (p.get("removed") or {}).get("hold"):      # taken down twice: the first copy stays
        kv_put(db, TAKEN, oid, {"owner": adv.owner_id, "at": M.now_ms(), **{k: p.get(k) for k in ("about", "logo", "cover", "handle")}})
    from .media_scope import _used_elsewhere
    for mid in _pictures(db, oid, adv.owner_id, {}):
        f = db.get(M.MediaFile, mid)
        if f and not db.scalar(select(M.MediaUse.media_id).where(M.MediaUse.media_id == mid).limit(1)) and not _used_elsewhere(db, mid) and not _shown(db, oid, mid): f.public = False
    kv_put(db, NS, oid, {k: p.get(k) for k in ("owner", "handle", "handleAt")} | {"live": False, "removed": {"hold": True, "reason": reason, "by": by, "at": M.now_ms()}})
    db.add(M.Notice(user_id=adv.owner_id, kind="business", title="Your business page was taken down", body=reason, route="BusinessHome"))
    return f"business page {oid}"

class RemoveIn(BaseModel): reason: str = Field(min_length=3, max_length=300); hold: bool = True      # hold False: the business may put it up again
@router.post("/admin/orgs/{oid}/page/remove")
def admin_remove(oid: str, b: RemoveIn, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    from .routes_org import _org
    adv = db.get(A.Advertiser, oid)
    if adv and (adv.owner_id == a.id or a.id in _org(db, oid)["members"]): raise HTTPException(403, "Somebody else has to decide about your own business")
    if b.hold: done = take_down(db, oid, b.reason, a.handle)
    else:
        from .routes_org import lock
        if adv: lock(db, oid)
        p = page(db, oid); done = bool(p.pop("removed", None)) if p else None
        if done and (t := db.get(M.KV, (TAKEN, oid))): db.delete(t)
        if done: kv_put(db, NS, oid, p); db.add(M.Notice(user_id=adv.owner_id, kind="business", title="Your business page can go up again", body=b.reason, route="BusinessHome"))
    if not done: raise HTTPException(404, "No page to change")
    audit(db, a.handle, "admin.org_page", f"{oid} hold={b.hold} · {b.reason[:120]}"); db.commit()
    return {"orgId": oid, "removed": b.hold}

def taken(db: Session, oid: str) -> dict | None:
    r = db.get(M.KV, (TAKEN, oid)); return dict(r.value) if r and page(db, oid).get("removed") else None

def taken_file(db: Session, oid: str, name: str) -> bool:
    t = taken(db, oid) or {}; return any((t.get(k) or "").split("?")[0] == f"/media/{name}" for k in ("logo", "cover"))

def forget(db: Session, uid: str):
    """Their business's followers: the page and its @ID go by value.owner (erase_extra.BY_OWNER)."""
    for oid in db.scalars(select(A.Advertiser.id).where(A.Advertiser.owner_id == uid)).all():
        db.execute(M.Edge.__table__.delete().where(M.Edge.kind == FOLLOW, M.Edge.target == oid)); _pictures(db, oid, uid, {})

def _info(db, oid):
    adv = db.get(A.Advertiser, oid or ""); return {"label": f"Business page {adv.business_name}: {page(db, oid).get('about') or ''}"[:700], "userId": adv.owner_id} if adv else None
def _team(db, oid) -> set[str]:
    """Staff who own this business or work in it never decide about its page."""
    from .routes_org import _org
    adv = db.get(A.Advertiser, oid or ""); return {adv.owner_id, *_org(db, oid)["members"]} if adv else set()
from .routes_speakup import register_target  # noqa: E402
register_target("biz_prof", others_only=True, keep=True, insiders=_team, info=_info, visible=lambda db, u, oid: bool(visible(db, db.get(A.Advertiser, oid or ""), u)),
                remove=lambda db, oid: take_down(db, oid, "It was reported, and it broke our rules.", "staff"))
