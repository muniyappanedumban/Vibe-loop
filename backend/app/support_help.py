"""HGV2-06 (vlq #156) · Help and instructions targeted by platform, mode, language, zone and app version, with scheduling,
preview and fallback to the national page; admin-configured support contacts per platform (owner spec §2: "Admin CMS
publishes versioned instructions … by platform, mode, language, state/district/zone and app version. Preview and schedule;
fallback to national instructions … Admin-configured verified Hush support email, Glow support email, professional
support and grievance contact; do not invent addresses. Hide unconfigured channels").

Content stays in the existing CMS (pages, kinds faq / guide / page, versioned in page_versions). This adds targeting rules
per page (KV help/rules:<slug>) — a page without rules is national and shown to everyone.
  rules = {platforms: [android|ios|web], modes: [general|professional|company], langs: [ta, hi, …], states: [TN, …],
           districts: [...], minAppVersion, maxAppVersion, startAt, endAt, fallback: <national slug>}
A targeted page that matches REPLACES its fallback in the list; one that doesn't match (or is outside its schedule)
is hidden and its fallback shows instead.

  GET /support/help?module&platform&mode&lang&state&district&appVersion        list for this context
  GET /support/help/{slug}?…same                                                the page, or its fallback (fallbackFrom)
  GET /support/contacts?module=hush|glow                                        only channels the admin configured
  GET/PUT /admin/help/{slug}/rules        content perm, audited
  GET /admin/help/preview?…               what that context would see, drafts included and marked
  GET/PUT /admin/support/contacts         content perm, audited"""
import re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit
from .perms import perm

router = APIRouter()
STAFF = perm("content")
from . import help_center as _HC  # noqa: E402  EM-06/08 (mounted first so /support/help/search|popular|home beat /support/help/{slug})
router.include_router(_HC.router)
from . import assistant as _AS  # noqa: E402  EM-09 Saathi support assistant
router.include_router(_AS.router)
HELP_KINDS = ("faq", "guide", "page")
VER = r"^\d{1,4}(\.\d{1,4}){0,3}$"
NEVER = "LoopVib support will never ask for your OTP, password or PIN."


class Rules(BaseModel):
    platforms: list[Literal["android", "ios", "web"]] = Field(default_factory=list)
    modes: list[Literal["general", "professional", "company"]] = Field(default_factory=list)
    langs: list[str] = Field(default_factory=list, max_length=20); states: list[str] = Field(default_factory=list, max_length=40)
    districts: list[str] = Field(default_factory=list, max_length=200)
    minAppVersion: str | None = Field(default=None, pattern=VER); maxAppVersion: str | None = Field(default=None, pattern=VER)
    startAt: int | None = Field(default=None, ge=0); endAt: int | None = Field(default=None, ge=0)
    fallback: str | None = Field(default=None, pattern=r"^[a-z0-9][a-z0-9-]{1,58}[a-z0-9]$")

class Ctx(BaseModel):
    module: Literal["glow", "hush"] | None = None; platform: str | None = None; mode: str | None = None; lang: str | None = None
    state: str | None = None; district: str | None = None; appVersion: str | None = None

def _ver(v: str) -> tuple: return tuple(int(x) for x in v.split("."))

def rules_of(db: Session, slug: str) -> dict:
    r = db.get(M.KV, ("help", f"rules:{slug}")); return (r.value if r else None) or {}

def matches(r: dict, c: Ctx, now: int) -> bool:
    if r.get("startAt") and now < r["startAt"]: return False
    if r.get("endAt") and now >= r["endAt"]: return False
    for key, val in (("platforms", c.platform), ("modes", c.mode), ("langs", c.lang), ("states", c.state), ("districts", c.district)):
        lst = r.get(key) or []
        if lst and (not val or val.lower() not in {x.lower() for x in lst}): return False  # targeted: unknown context doesn't match
    if (r.get("minAppVersion") or r.get("maxAppVersion")):
        if not c.appVersion or not re.match(VER, c.appVersion): return False
        v = _ver(c.appVersion)
        if r.get("minAppVersion") and v < _ver(r["minAppVersion"]): return False
        if r.get("maxAppVersion") and v > _ver(r["maxAppVersion"]): return False
    return True

def resolve(db: Session, c: Ctx, drafts: bool = False) -> list[dict]:
    from .routes_pages import page_json
    q = select(M.Page).where(M.Page.kind.in_(HELP_KINDS)).order_by(M.Page.order, M.Page.updated_at.desc()).limit(300)
    if not drafts: q = q.where(M.Page.published.is_(True))
    if c.module: q = q.where(M.Page.module.in_((c.module, "both")))
    pages = list(db.scalars(q)); now = M.now_ms()
    from .learn_centre import gated
    off = gated(db, None) if not drafts else set()             # R62: a category whose switch is off hides its articles
    if off:
        cat = {r.key[5:]: (r.value or {}).get("category") for r in db.scalars(select(M.KV).where(M.KV.ns == "help", M.KV.key.like("meta:%")))}
        pages = [p for p in pages if cat.get(p.slug) not in off]
    from .kv_once import ahead
    shown, replaced = [], set(); ahead(db, "help", [f"rules:{p.slug}" for p in pages])      # one question for all their rules
    for p in pages:
        r = rules_of(db, p.slug)
        if not r: shown.append((p, r)); continue
        if matches(r, c, now):
            shown.append((p, r))
            if r.get("fallback"): replaced.add(r["fallback"])
    out = []
    for p, r in shown:
        if p.slug in replaced: continue
        d = page_json(p); d["targeted"] = bool(r)
        if drafts: d["draft"] = not p.published
        out.append(d)
    return out

def _extras(db: Session, slug: str) -> dict:
    """EM-08: related articles, related actions, counts — shown with the article."""
    m = _HC.article_meta(db, slug); c = _HC.counts(db, slug)
    rel = [{"slug": p.slug, "title": p.title} for p in db.scalars(select(M.Page).where(M.Page.slug.in_(m.get("related") or [""]), M.Page.published.is_(True)))]
    return {"category": m.get("category"), "related": rel, "actions": m.get("actions") or [], "media": m.get("media") or [], "views": c.get("views", 0),
            "helpful": c.get("helpful", 0), "unhelpful": c.get("unhelpful", 0)}

def _ctx(module: str | None, platform: str | None, mode: str | None, lang: str | None, state: str | None, district: str | None, appVersion: str | None) -> Ctx:
    return Ctx(module=module, platform=platform, mode=mode, lang=lang, state=(state or None) and state.upper(), district=district, appVersion=appVersion)

Q = dict(module=Query(None, pattern="^(glow|hush)$"), platform=Query(None, max_length=10), mode=Query(None, max_length=14), lang=Query(None, max_length=8),
         state=Query(None, max_length=4), district=Query(None, max_length=60), appVersion=Query(None, max_length=20))

@router.get("/support/help")
def help_list(module: str | None = Q["module"], platform: str | None = Q["platform"], mode: str | None = Q["mode"], lang: str | None = Q["lang"],
              state: str | None = Q["state"], district: str | None = Q["district"], appVersion: str | None = Q["appVersion"], db: Session = Depends(get_db)):
    return {"items": resolve(db, _ctx(module, platform, mode, lang, state, district, appVersion)), "notice": NEVER}

@router.get("/support/help/{slug}")
def help_one(slug: str, module: str | None = Q["module"], platform: str | None = Q["platform"], mode: str | None = Q["mode"], lang: str | None = Q["lang"],
             state: str | None = Q["state"], district: str | None = Q["district"], appVersion: str | None = Q["appVersion"], db: Session = Depends(get_db)):
    from .routes_pages import page_json
    c = _ctx(module, platform, mode, lang, state, district, appVersion); now = M.now_ms()
    p = db.get(M.Page, slug)
    if not p or not p.published or p.kind not in HELP_KINDS or (c.module and p.module not in (c.module, "both")): raise HTTPException(404, "Not found")
    from .learn_centre import gated
    if (_HC.article_meta(db, slug) or {}).get("category") in gated(db, None): raise HTTPException(404, "Not found")   # R62: its section is off
    r = rules_of(db, slug)
    if not r or matches(r, c, now):
        _HC.count_view(db, slug); db.commit()
        return {**page_json(p), **_extras(db, slug)}
    fb = db.get(M.Page, r.get("fallback") or "")
    if fb and fb.published and fb.kind in HELP_KINDS and not rules_of(db, fb.slug): return {**page_json(fb), "fallbackFrom": slug}
    raise HTTPException(404, "Not available here")

@router.get("/admin/help/preview")
def preview(module: str | None = Q["module"], platform: str | None = Q["platform"], mode: str | None = Q["mode"], lang: str | None = Q["lang"],
            state: str | None = Q["state"], district: str | None = Q["district"], appVersion: str | None = Q["appVersion"], a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return {"items": resolve(db, _ctx(module, platform, mode, lang, state, district, appVersion), drafts=True)}

@router.get("/admin/help/{slug}/rules")
def get_rules(slug: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if not db.get(M.Page, slug): raise HTTPException(404, "Page not found")
    return {"slug": slug, "rules": rules_of(db, slug)}

@router.put("/admin/help/{slug}/rules")
def put_rules(slug: str, b: Rules, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    p = db.get(M.Page, slug)
    if not p or p.kind not in HELP_KINDS: raise HTTPException(404, "Help page not found")
    if b.startAt and b.endAt and b.endAt <= b.startAt: raise HTTPException(400, "endAt must be after startAt")
    if b.fallback:
        if b.fallback == slug: raise HTTPException(400, "A page can't fall back to itself")
        fb = db.get(M.Page, b.fallback)
        if not fb or fb.kind not in HELP_KINDS: raise HTTPException(400, "Fallback must be an existing help page")
        if rules_of(db, b.fallback): raise HTTPException(400, "The fallback must be a national page (no targeting rules)")
    v = {k: x for k, x in b.model_dump().items() if x not in (None, [])}
    v = {**v, **{k: [s.upper() for s in v[k]] for k in ("states",) if k in v}, **{k: [s.lower() for s in v[k]] for k in ("langs",) if k in v}}
    if v: db.merge(M.KV(ns="help", key=f"rules:{slug}", value=v))
    else:
        r = db.get(M.KV, ("help", f"rules:{slug}"))
        if r: db.delete(r)
    audit(db, a.handle, "help.rules", f"{slug} {v}"[:300]); db.commit(); return {"slug": slug, "rules": v}


CHANNELS = ("hush", "glow", "professional", "grievance",  # EM-06: typed channels, each one only shown once verified
            "general", "privacy", "business", "messaging_calls", "account_privacy", "content_creator", "moderation", "website")
class Channel(BaseModel):
    email: str | None = Field(default=None, max_length=120, pattern=r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$"); phone: str | None = Field(default=None, pattern=r"^\+?[0-9 ]{6,16}$")
    url: str | None = Field(default=None, max_length=300, pattern=r"^https://\S+$"); hours: str = Field(default="", max_length=80); verified: bool = False
class Contacts(BaseModel):
    hush: Channel | None = None; glow: Channel | None = None; professional: Channel | None = None; grievance: Channel | None = None
    general: Channel | None = None; privacy: Channel | None = None; business: Channel | None = None; messaging_calls: Channel | None = None
    account_privacy: Channel | None = None; content_creator: Channel | None = None; moderation: Channel | None = None; website: Channel | None = None

def contacts(db: Session, state: str | None = None) -> dict:
    """National contacts; with a state, that state's channels (EM-11-007) replace the national ones channel by channel."""
    r = db.get(M.KV, ("support", "contacts")); base = (r.value if r else None) or {}
    if not state: return base
    s = db.get(M.KV, ("support", f"contacts:{state.upper()[:4]}"))
    return {**base, **((s.value if s else None) or {})}

@router.get("/support/contacts")
def public_contacts(module: str | None = Query(None, pattern="^(glow|hush)$"), state: str | None = Query(None, pattern="^[A-Za-z]{2,4}$"), db: Session = Depends(get_db)):
    """Only channels an admin configured AND marked verified; nothing is invented. ?state=TN uses Tamil Nadu's own channels where set."""
    c = contacts(db, state); shared = [x for x in CHANNELS if x not in ("hush", "glow")]
    want = [module, *shared] if module else list(CHANNELS)
    out = {k: {f: v for f, v in c[k].items() if v and f != "verified"} for k in want if k in c and c[k].get("verified")}
    return {"channels": out, "inApp": {"ticket": True, "path": "/speakup"}, "notice": NEVER}

@router.get("/admin/support/contacts")
def admin_contacts(state: str | None = Query(None, pattern="^[A-Za-z]{2,4}$"), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if state:
        r = db.get(M.KV, ("support", f"contacts:{state.upper()}")); return {"contacts": (r.value if r else None) or {}, "state": state.upper(), "channels": list(CHANNELS)}
    return {"contacts": contacts(db), "channels": list(CHANNELS)}

@router.put("/admin/support/contacts")
def put_contacts(b: Contacts, state: str | None = Query(None, pattern="^[A-Za-z]{2,4}$"), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    v = {k: x for k, x in b.model_dump().items() if x}
    db.merge(M.KV(ns="support", key=f"contacts:{state.upper()}" if state else "contacts", value=v)); audit(db, a.handle, "support.contacts", ",".join(f"{k}:{'verified' if x.get('verified') else 'unverified'}" for k, x in v.items()))
    db.commit(); return {"contacts": v}
