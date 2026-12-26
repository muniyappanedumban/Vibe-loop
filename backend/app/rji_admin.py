"""RAJI for the admin (owner 12 Dec: "RAJI for admin business management … admin campaigns … leads … analysis and improvements … Take me there";
vibeloop1: "RAJI Admin Insights on self-hosted Ollama, read-only, every suggestion needs an admin click"). features.rjiAdmin OFF.

One desk, read-only except one DRAFT action:
  GET  /admin/rji/desk     sections (every RAJI engine: on/off + the admin page), queues waiting for a click (promotions in review, lawful
                           requests logged, RAJI integrations waiting for a provider, Studio jobs waiting for an engine, open Shield alerts,
                           support tickets that came through RAJI), numbers (Promotion Centre serves/seen/skipped today and this week, the
                           paid ads network's active campaigns and verified spend, lead responses, RAJI plans by tier) and rule-based
                           suggestions; `ahead` what RAJI sees coming (raji_ahead.py, None = off); `summary` from the self-hosted model when rji_models serverOn (labelled, never acts).
  POST /admin/rji/desk/promotion-draft   {idea, brandId, format, surfaces, states?, districts?, skippable, maxSec, startAt?, endAt?}
                           → RAJI drafts title and text (rji_content.draft) and creates a Promotion DRAFT through promotions.create: the same
                           review, approval and reach rules; nothing goes live from here. The admin's own "ads" are the Promotion Centre:
                           free (no advertiser money), to all or by State / district / PIN, once a day or up to EVENT_CAP, skippable or
                           full-screen non-skippable within the owner's caps, image / video / text / banner / card, counted by the server.
  No targeting by mobile number (vibeloop1 line); State and district come from the person's profile or PIN as the Promotion Centre already does.
  The other apps in the family keep their own pages (appfamily); this desk only links to them."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE, resolve
from .db import get_db
from .feature_registry import META
from .perms import perm
from .raji_ahead import ahead
from .security import audit

BASE["features"].setdefault("rjiAdmin", False); META["rjiAdmin"] = ("core", "vibeloop-rji", "normal", ["rji"])
router = APIRouter(tags=["rji"])
PAGES = {"rji": "rjiai", "rjiChat": "rjiai", "rjiVoice": "rjiai", "rjiAutomation": "rjiai", "rjiSocial": "promocentre", "rjiMessaging": "chat", "rjiPhone": "rjiai", "rjiAds": "adsdesk",
         "rjiVideo": "rjiai", "rjiStudio": "rjiai", "rjiScheduling": "rjiai", "rjiIntegrations": "rjiai", "rjiMemory": "rjiai", "rjiLearning": "rjiai", "rjiSupport": "supportdesk",
         "rjiShield": "safetydesk", "rjiLangDetect": "rjiai", "rjiAdmin": "rjiai", "lawfulRequestDesk": "lawful"}
TAKE = [("Promotion Centre (your posts, videos, stories and ads to everyone)", "promocentre"), ("Promos", "promos"), ("Ads Desk (paid network)", "adsdesk"), ("Leads", "leads"),
        ("Vibe Desk (support)", "supportdesk"), ("Safety alerts", "safetydesk"), ("Lawful requests", "lawful"), ("Money switches", "money"), ("Our other apps", "appfamily"),
        ("All switches", "switches"), ("Users", "users"), ("Public website", "publicwebsite"), ("RAJI", "rjiai")]

def _on(db: Session) -> None:
    from .realtime import feature
    if feature(db, None, "rjiAdmin") is not True: raise HTTPException(404, "RAJI for admin is off (switch rjiAdmin)")

def _count(db: Session, stmt) -> int: return int(db.scalar(stmt) or 0)

def numbers(db: Session) -> dict:
    from .activity import today
    from .promotions import Promotion, PromotionEvent, effective
    from .rji_plans import RjiSub
    now = M.now_ms(); day = today(now); week = [today(now - i * 86_400_000) for i in range(7)]
    promos = db.scalars(select(Promotion)).all(); live = [p for p in promos if effective(p, now) == "live"]
    ev = {t: n for t, n in db.execute(select(PromotionEvent.type, func.count()).where(PromotionEvent.day == day).group_by(PromotionEvent.type))}
    evw = {t: n for t, n in db.execute(select(PromotionEvent.type, func.count()).where(PromotionEvent.day.in_(week)).group_by(PromotionEvent.type))}
    reach_week = _count(db, select(func.count(func.distinct(PromotionEvent.user_id))).where(PromotionEvent.day.in_(week), PromotionEvent.type == "serve"))
    out = {"promotions": {"live": len(live), "inReview": sum(1 for p in promos if p.status == "in_review"), "nonSkippableLive": sum(1 for p in live if not p.skippable),
                         "today": {"served": ev.get("serve", 0), "seen": ev.get("view2s", 0) + ev.get("complete", 0), "skipped": ev.get("skip", 0), "tapped": ev.get("tap", 0) + ev.get("click", 0)},
                         "week": {"served": evw.get("serve", 0), "seen": evw.get("view2s", 0) + evw.get("complete", 0), "skipped": evw.get("skip", 0), "tapped": evw.get("tap", 0) + evw.get("click", 0), "peopleReached": reach_week}}}
    try:
        from .models_ads import Campaign
        out["paidAds"] = {"active": _count(db, select(func.count()).select_from(Campaign).where(Campaign.status == "active")),
                          "pendingReview": _count(db, select(func.count()).select_from(Campaign).where(Campaign.status == "pending")),
                          "spentPaise": int(db.scalar(select(func.coalesce(func.sum(Campaign.spent), 0))) or 0), "note": "Verified billable events only; deposits are not revenue."}
    except Exception: out["paidAds"] = None
    try:
        from .routes_leadforms import LeadResponse
        col = getattr(LeadResponse, "at", None) or getattr(LeadResponse, "submitted_at", None) or getattr(LeadResponse, "created_at")
        out["leads"] = {"week": _count(db, select(func.count()).select_from(LeadResponse).where(col > now - 7 * 86_400_000))}
    except Exception: out["leads"] = None
    by_tier = {t: n for t, n in db.execute(select(RjiSub.tier, func.count()).where(RjiSub.status == "active", RjiSub.ends_at > now).group_by(RjiSub.tier))}
    out["rjiPlans"] = by_tier
    return out

def queues(db: Session) -> list[dict]:
    from .promotions import Promotion
    from .safety_rules import NS_ALERT
    q = [{"what": "Promotions waiting for review", "n": _count(db, select(func.count()).select_from(Promotion).where(Promotion.status == "in_review")), "page": "promocentre"},
         {"what": "Lawful requests logged, not yet approved", "n": _count(db, select(func.count()).select_from(M.KV).where(M.KV.ns == "lawful", M.KV.value["status"].as_string() == "logged")), "page": "lawful"},
         {"what": "Studio clips waiting for an engine", "n": _count(db, select(func.count()).select_from(M.KV).where(M.KV.ns == "rji", M.KV.key.like("studio:%"), M.KV.value["status"].as_string() == "engine_waiting")), "page": "rjiai"},
         {"what": "Open RAJI Shield alerts", "n": _count(db, select(func.count()).select_from(M.KV).where(M.KV.ns == NS_ALERT, M.KV.value["type"].as_string() == "rji_scam", M.KV.value["status"].as_string() == "open")), "page": "safetydesk"},
         {"what": "Support tickets that came through RAJI, open", "n": _count(db, select(func.count()).select_from(M.Ticket).where(M.Ticket.details.like("[asked RAJI first]%"), M.Ticket.status.in_(("open", "assigned", "reviewing", "escalated", "reopened")))), "page": "supportdesk"}]
    from .vibemap import problems
    q += [{"what": f"VibeMap: {x['say']}", "n": 1, "page": "vibemap"} for x in problems(db)]
    try:
        from .rji_auto import ADMIN_DEFAULT, PROVIDERS
        row = db.get(M.KV, {"ns": "rji", "key": "integrations"}); adm = {**ADMIN_DEFAULT, **(dict(row.value or {}) if row else {})}
        waiting = {p for p in PROVIDERS if not (adm.get(p) or {}).get("available")}
        asked = sum(1 for r in db.scalars(select(M.KV).where(M.KV.ns == "rji", M.KV.key.like("integrations:%"))) for p, x in (r.value or {}).items() if p in waiting and isinstance(x, dict) and x.get("on"))
        q.append({"what": "People who switched on an integration that still waits for a provider the owner approves", "n": asked, "page": "rjiai"})
    except Exception: pass
    return q

def suggestions(n: dict, q: list[dict]) -> list[str]:
    s = []; p = n["promotions"]; w = p["week"]
    if w["served"] and w["seen"] / max(w["served"], 1) < 0.3: s.append("Fewer than 3 in 10 served promotions were seen for 2 s this week: try the image or card format on home instead of banner, or shorter text.")
    if w["served"] and w["skipped"] / max(w["served"], 1) > 0.5: s.append("More than half of served promotions were skipped: shorten the video, or make the first 2 seconds carry the message.")
    if p["nonSkippableLive"]: s.append(f"{p['nonSkippableLive']} non-skippable promotion(s) live: keep them within the owner's caps and give the reason people see.")
    if p["inReview"]: s.append(f"{p['inReview']} promotion(s) wait for a second person's review before anyone sees them.")
    if not p["live"]: s.append("No promotion is live. Draft one here: RAJI writes the text, you review it in the Promotion Centre.")
    for x in q:
        if x["n"] and x["what"].startswith("Lawful"): s.append("A lawful request is logged and needs a second security admin.")
    if n.get("paidAds") and n["paidAds"]["pendingReview"]: s.append(f"{n['paidAds']['pendingReview']} paid campaign(s) wait for review in the Ads Desk.")
    return s or ["Nothing stands out today. Numbers are measured server-side; RAJI suggests, you decide."]

def _summary(db: Session, n: dict, q: list[dict], s: list[str]) -> dict | None:
    from .rji_models import config, server_reply
    cfg = config(db)
    if not cfg["serverOn"]: return None
    db.commit()      # no database connection is held while the model writes
    text = server_reply(cfg, [{"from": "user", "text": "Summarise for the LoopVib admin in 4 short lines, Indian English, no advice beyond these facts and suggestions:\n"
                                                        f"numbers={n}\nqueues={[(x['what'], x['n']) for x in q]}\nsuggestions={s}"}])
    return {"text": text, "model": cfg["serverModel"], "note": "Written by the self-hosted model from the numbers above; it cannot act."} if text else None

@router.get("/admin/rji/desk")
def desk(summary: bool = True, db: Session = Depends(get_db), a: M.User = Depends(perm("config"))):
    """summary=false: everything at once, without the lines the model writes (seconds to a minute); the page asks for those after it is drawn."""
    _on(db)
    from .rji_ai import ENGINES
    n = numbers(db); q = queues(db); s = suggestions(n, q)
    live = resolve(db)["features"]      # what the switches say now, not the built-in defaults
    sections = [{"key": k, "name": v, "on": live.get(k) is True, "page": PAGES.get(k, "switches")} for k, v in [("rji", "RAJI (master)"), *ENGINES.items(), ("rjiAdmin", "RAJI for admin (this desk)"), ("lawfulRequestDesk", "Lawful-request desk")]]
    return {"sections": sections, "queues": q, "numbers": n, "suggestions": s, "summary": _summary(db, n, q, s) if summary else None, "ahead": ahead(db), "takeMeThere": [{"label": l, "page": p} for l, p in TAKE],
            "rules": ["Read-only: every change is a click on the page it links to.", "Admin promotions are free and counted by the server; no advertiser money is involved.",
                      "No targeting by mobile number; State and district come from the profile or PIN."]}

@router.get("/admin/rji/desk/summary")
def desk_summary(db: Session = Depends(get_db), a: M.User = Depends(perm("config"))):
    """The model's few lines about the desk's numbers. null when the model is off or gave no good answer."""
    _on(db); n = numbers(db); q = queues(db)
    return {"summary": _summary(db, n, q, suggestions(n, q))}

class DraftIn(BaseModel):
    idea: str = Field(min_length=8, max_length=500); brandId: str = Field(min_length=1, max_length=40)
    format: str = Field(default="card", pattern="^(image|video|banner|card|text|fullscreen)$"); surfaces: list[str] = Field(default_factory=lambda: ["home"], max_length=7)
    states: list[str] = Field(default_factory=list, max_length=60); districts: list[str] = Field(default_factory=list, max_length=200)
    mediaUrl: str | None = Field(default=None, max_length=300); mediaKind: str = Field(default="image", pattern="^(image|video)$")
    skippable: bool = True; maxSec: int = Field(default=0, ge=0, le=60); mandatoryReason: str = Field(default="", max_length=300)
    perUserDaily: int = Field(default=1, ge=1, le=20); startAt: int | None = None; endAt: int | None = None; lang: str | None = Field(default=None, max_length=10)

@router.post("/admin/rji/desk/promotion-draft")
def promotion_draft(b: DraftIn, db: Session = Depends(get_db), a: M.User = Depends(perm("marketing"))):
    """RAJI writes; the Promotion Centre's own create (validation, brand rights, review flow) stores a DRAFT. Nothing is live."""
    _on(db)
    from .promotions import PromotionIn, create, Media, Zone
    from .rji_content import draft
    from .rji_lang import detect
    from pydantic import ValidationError
    lang = b.lang or detect(b.idea, "en")
    title = draft(db, a, "business", "title", b.idea, lang)["text"][:120]
    text = draft(db, a, "business", "caption", b.idea, lang)["text"][:1000]
    try:
        zone = Zone(states=b.states, **({"districts": b.districts} if b.districts and "districts" in Zone.model_fields else {}))
        pin = PromotionIn(brandId=b.brandId, channel="card", klass="official", title=title or b.idea[:120], text=text, format=b.format, media=Media(url=b.mediaUrl, kind=b.mediaKind) if b.mediaUrl else None,
                          surfaces=b.surfaces, zone=zone, skippable=b.skippable, maxSec=b.maxSec, mandatoryReason=b.mandatoryReason, perUserDaily=b.perUserDaily, startAt=b.startAt, endAt=b.endAt)
    except ValidationError as e: raise HTTPException(422, f"Please check {', '.join(sorted({str(x['loc'][0]) for x in e.errors() if x['loc']})) or 'the draft'}")
    out = create(pin, a, db)
    audit(db, a.handle, "rji.admin.promotionDraft", f"{out.get('id')} {b.format} states={len(b.states)}"); db.commit()
    return {**out, "rji": {"title": title, "text": text, "lang": lang}, "next": "Review and submit it in the Promotion Centre; a second person approves before anyone sees it."}
