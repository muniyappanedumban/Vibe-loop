"""Owner's text of 15 Dec, sections 45, 48, 52, 55, 59, 61, 64, 67: goal, small print, words per language, phone or tablet, app version, plan and
account type, rule templates, the report by place and device as a file, and one summary. Extends promo_plus; nothing here shows a promotion by itself."""
import csv, io, re
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import select, func, text
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .perms import perm
from .security import audit

router = APIRouter()
MKT = perm("marketing")
GOALS = ("installs", "awareness", "visits", "signups", "features", "views", "launch", "city", "comeback", "event", "news")
DEVICES = ("phone", "tablet", "desktop"); ACCOUNTS = ("general", "professional", "organisation")
VERSION = r"^\d{1,3}(\.\d{1,3}){0,2}$"
MAX_TEMPLATES = 50; DAY = 86_400_000


class Words(BaseModel):
    """One language's own words. It is used only when its own switch is on: each version is checked by itself."""
    title: str = Field(min_length=1, max_length=120); text: str = Field(default="", max_length=1000); ctaLabel: str = Field(default="", max_length=30)
    note: str = Field(default="", max_length=200); subs: str = Field(default="", max_length=6000); on: bool = False

class SegDevice(BaseModel):
    devices: list[str] = Field(default_factory=list, max_length=3); minVersion: str = Field(default="", max_length=12); maxVersion: str = Field(default="", max_length=12)
    plans: list[str] = Field(default_factory=list, max_length=20); accounts: list[str] = Field(default_factory=list, max_length=3)


def validate(b) -> None:
    seg, st = b.segment, b.style
    if any(d not in DEVICES for d in seg.devices): raise HTTPException(400, "devices: phone, tablet, desktop")
    if any(a not in ACCOUNTS for a in seg.accounts): raise HTTPException(400, "accounts: general, professional, organisation")
    if any(v and not re.match(VERSION, v) for v in (seg.minVersion, seg.maxVersion)): raise HTTPException(400, "App version looks like 1.4 or 1.4.2")
    from .feature_registry import version_lt
    if seg.minVersion and seg.maxVersion and version_lt(seg.maxVersion, seg.minVersion): raise HTTPException(400, "The last app version is before the first")
    from .config_resolver import ALL_LANGS
    if any(k not in ALL_LANGS for k in st.words): raise HTTPException(400, "Pick a language from the list")
    from .system_voice import impersonates
    if b.klass not in ("essential", "official", "internal"):
        for w in st.words.values():
            if (x := impersonates(w.title, w.text, w.ctaLabel)): raise HTTPException(400, f"A partner or sponsored promotion can't read like a LoopVib notice (found “{x}”)")

def rules(seg: dict) -> bool:
    return any(seg.get(k) for k in ("devices", "minVersion", "maxVersion", "plans", "accounts"))

def audience_ok(db: Session, seg: dict, u: M.User, device: str, version: str) -> bool:
    """What the phone did not say never matches."""
    if seg.get("devices") and device not in seg["devices"]: return False
    lo, hi = seg.get("minVersion"), seg.get("maxVersion")
    if lo or hi:
        from .feature_registry import version_lt
        if not re.match(VERSION, version or "") or (lo and version_lt(version, lo)) or (hi and version_lt(hi, version)): return False
    if seg.get("plans"):
        from .config_resolver import plan_of
        if (plan_of(db, u) or "free") not in seg["plans"]: return False
    if seg.get("accounts"):
        from .routes_account_mode import account_mode
        if account_mode(db, u) not in seg["accounts"]: return False
    return True

def words(p, lang: str) -> dict:
    """The words for this person's language, when that version is on; else the promotion's own. Small print comes with them."""
    st = p.style or {}; w = (st.get("words") or {}).get(lang) or {}
    if w.get("on") is not True: return {"title": p.title, "text": p.text, "cta": p.cta, "note": st.get("note") or ""}
    return {"title": w["title"], "text": w.get("text") or "", "cta": {**p.cta, "label": w.get("ctaLabel") or p.cta["label"]} if p.cta else None, "note": w.get("note") or st.get("note") or ""}


# ---------------- rule templates ----------------
class TemplateIn(BaseModel):
    name: str = Field(min_length=1, max_length=60); segment: dict = Field(default_factory=dict); zone: dict = Field(default_factory=dict); perUserDaily: int = Field(default=3, ge=1, le=20)

def templates(db: Session) -> dict:
    r = db.get(M.KV, ("promotions", "ruleTemplates")); v = r.value if r else None
    return v if isinstance(v, dict) else {}

@router.get("/admin/promotions/rule-templates")
def list_templates(a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    return {"items": [{"name": k, **v} for k, v in sorted(templates(db).items())]}

@router.put("/admin/promotions/rule-templates")
def save_template(b: TemplateIn, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    """A copy of the rules. Using one fills a form; it never changes a promotion that was saved before."""
    from .promotions import Seg, Zone
    from pydantic import ValidationError
    try: seg, zone = Seg(**b.segment).model_dump(exclude_defaults=True), Zone(**b.zone).model_dump(exclude_defaults=True)
    except ValidationError: raise HTTPException(400, "These rules can't be read. Save the promotion first, then keep its rules")
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext('promo.templates'))")); all_ = templates(db); name = " ".join(b.name.split())
    if not name: raise HTTPException(400, "Give the template a name")
    if name not in all_ and len(all_) >= MAX_TEMPLATES: raise HTTPException(409, f"Up to {MAX_TEMPLATES} templates")
    db.merge(M.KV(ns="promotions", key="ruleTemplates", value={**all_, name: {"segment": seg, "zone": zone, "perUserDaily": b.perUserDaily}}))
    audit(db, a.handle, "promotion.template", name); db.commit(); return list_templates(a, db)

@router.delete("/admin/promotions/rule-templates/{name}")
def drop_template(name: str, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext('promo.templates'))")); all_ = templates(db)
    if name not in all_: raise HTTPException(404, "No such template")
    db.merge(M.KV(ns="promotions", key="ruleTemplates", value={k: v for k, v in all_.items() if k != name}))
    audit(db, a.handle, "promotion.template.remove", name); db.commit(); return list_templates(a, db)


# ---------------- reports ----------------
def split(db: Session, where: tuple, col) -> list[dict]:
    """Counted from recorded views. "" = recorded before places were kept, or the phone did not say."""
    from .promotions import PromotionEvent as E
    c = func.coalesce(col, "")
    return [{"name": k, "views": v, "people": n} for k, v, n in db.execute(select(c, func.count(), func.count(func.distinct(E.user_id))).where(*where).group_by(c).order_by(func.count().desc()).limit(50))]

@router.get("/admin/promotions/summary")
def summary(days: int = 30, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    """Our own promotions only; paid business ads have their own report. Measured views and taps: nothing is estimated."""
    from .promotions import Promotion as P, PromotionEvent as E, OWN_CLASSES, effective
    if not 1 <= days <= 90: raise HTTPException(400, "days: 1 to 90")
    now = M.now_ms(); rows = list(db.scalars(select(P).where(P.klass.in_(OWN_CLASSES)))); state: dict[str, int] = {}
    for p in rows: k = effective(p, now); state[k] = state.get(k, 0) + 1
    by = {p.id: p for p in rows}; kinds = {"card": "serve", "inapp": "render"}; tot: dict = {"format": {}, "product": {}, "goal": {}, "cost": {}}; views = clicks = done = hidden = 0
    for pid, t, n in db.execute(select(E.promotion_id, E.type, func.count()).where(E.at >= now - days * DAY, E.promotion_id.in_(select(P.id).where(P.klass.in_(OWN_CLASSES)))).group_by(E.promotion_id, E.type)):
        p = by.get(pid)
        if not p: continue
        if t == "click": clicks += n
        elif t == "complete": done += n
        elif t == "hide": hidden += n
        if t != kinds.get(p.channel): continue
        views += n; st = p.style or {}
        for k, v in (("format", p.format), ("product", st.get("product") or ""), ("goal", st.get("goal") or ""), ("cost", (st.get("billing") or {}).get("mode") or "free")): tot[k][v] = tot[k].get(v, 0) + n
    return {"days": days, "byStatus": state, "views": views, "clicks": clicks, "completed": done, "notInterested": hidden,
            **{f"by{k.title()}": [{"name": x, "views": n} for x, n in sorted(v.items(), key=lambda i: -i[1])] for k, v in tot.items()}}

@router.get("/admin/promotions/{pid}/seen.csv")
def seen_csv(pid: str, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    """The same counts as the page, as a file. Counts only: no name is in it."""
    from .promo_plus import seen
    from .routes_ad_billing import csv_safe
    d = seen(pid, 0, 1, a, db); f = io.StringIO(); w = csv.writer(f); w.writerow(["Part", "Name", "Views", "People"])
    w.writerow(["All", "", d["views"], d["people"]])
    w.writerow(["Swiped", "", d["swipes"], d["swiped"]]); w.writerow(["Installed after a tap", "", "", d["installedAfter"]])
    w.writerow(["Stayed after a tap", "", "", d["visited"]]); w.writerow(["Business account within 7 days of a tap", "", "", d["businessAfter"]]); w.writerow(["Website views", "", d["siteViews"], ""]); w.writerow(["Website taps", "", d["siteTaps"], ""]); w.writerow(["Website sign-ups after a tap", "", d["siteSignups"], ""])
    for part, key in (("Place", "byPlace"), ("Device", "byPlatform"), ("Zone", "byZone"), ("State", "byState"), ("District", "byDistrict")):
        for x in d[key]: w.writerow([part, csv_safe(x["name"] or "Not known"), x["views"], x["people"]])
    for x in d["perDay"]: w.writerow(["Day", x["day"], x["views"], x["people"]])
    return Response("﻿" + f.getvalue(), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="promotion-{re.sub(r"[^A-Za-z0-9_-]", "", pid)}.csv"'})
