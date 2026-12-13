"""RJI AI help and support (owner 12 Dec: "customer support voice call reply … without human help"). features.rjiSupport OFF; catalogue "support"
is in the lifetime-free core.

What it does, honestly: RJI answers from the Help Centre articles the person's context sees (support_help.resolve: module, platform, language,
State), ranked by public_help_ask.rank (rules; a model, when on, only rephrases in the person's language). When nothing fits it DRAFTS a support
ticket (support_desk.create, the real ticket) so a person on the staff can answer; the admin can turn that off and show the contact lines instead
(support_help.contacts). A voice question is a clip → speech.clip_to_text → the same answer → rji_voice.speech_for, in the language heard.
There is no "AI phone line": VibeLoop has no telephony; support calls happen inside the app (voice turns), said in capabilities.
  POST /rji/support/ask {question, lang?, module?, voice?}        · POST /rji/support/voice {url, module?}
  POST /rji/support/ticket {module, category, subject, details}  (gate "support"; the same ticket a person files)
  GET  /rji/support/capabilities · admin GET/PUT /admin/rji/support {autoTicket, greeting, escalateWords}"""
import re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .kvutil import kv_lock
from .perms import perm
from .ratelimit import client_ip, write_limit
from .rji_lang import LANGS, base, detect, label
from .security import audit, current_user

router = APIRouter(tags=["rji"])
NS = "rji"
DEFAULTS = {"autoTicket": True, "greeting": {"en": "Hi, RJI AI here. I answer from VibeLoop's help pages; if I cannot, I open a ticket for our team.",
                                                              "hi": "नमस्ते, मैं RJI AI हूँ। मैं VibeLoop के सहायता पृष्ठों से जवाब देता हूँ; न मिले तो हमारी टीम के लिए टिकट खोलता हूँ।",
                                                              "hi-Latn": "Namaste, RJI AI yahan. Main VibeLoop ke help pages se jawab deta hoon; na mile to team ke liye ticket kholta hoon."},
            "escalateWords": ["refund", "money", "paisa", "पैसे", "hacked", "hack", "police", "court", "suicide", "harass", "abuse", "child", "bachcha", "बच्चा"]}
CATS = ("account", "login", "payment", "ads_billing", "technical", "privacy_help", "feature_request", "feedback")

def config(db: Session) -> dict:
    row = db.get(M.KV, {"ns": NS, "key": "support"}); v = dict(row.value or {}) if row else {}
    return {**DEFAULTS, **v, "greeting": {**DEFAULTS["greeting"], **(v.get("greeting") or {})}}

def _category(q: str) -> str:
    t = q.lower()
    for cat, words in (("login", ("login", "otp", "password", "sign in", "signin")), ("payment", ("payment", "refund", "paid", "upi", "paise", "पैसे", "subscription", "plan")),
                       ("ads_billing", ("ad ", "ads", "campaign", "advert")), ("privacy_help", ("privacy", "data", "delete my", "block", "report")), ("account", ("account", "handle", "name", "verify"))):
        if any(w in t for w in words): return cat
    return "technical"

def answer_for(db: Session, u: M.User, q: str, lang: str, module: str | None) -> dict:
    """The best help page for the question in the person's context; `escalate` when the words call for a person first."""
    from .help_center import _articles, _ctx
    from .public_help_ask import answer
    cfg = config(db); ctx = _ctx(module, "app", None, base(lang), getattr(u, "state", None), None, None)
    out = answer(q, _articles(db, ctx)); out["lang"] = lang; out["label"] = label(lang)
    out.setdefault("sources", ([out["source"]] if out.get("source") else []) + list(out.get("more") or []))   # the same shape as Ask VibeLoop on the website (vibeloop9, decision 9)
    out["escalate"] = any(w in q.lower() for w in cfg["escalateWords"])
    if out.get("answer") and lang not in ("en",):
        from . import rji_models
        from .rji_ai import gate
        try:
            g = gate(db, u, "support", count=False, switches=False)
            r = rji_models.generate(db, u, g["tier"], [{"from": "system", "text": f"Rephrase this VibeLoop help text in {'Hinglish (Hindi in Latin letters)' if lang == 'hi-Latn' else LANGS[base(lang)][0]}, same meaning, no additions."}, {"from": "user", "text": out["answer"]}])
            if r: out["answer"], out["translated"] = r["text"], r["source"]
        except Exception: pass
    return out

class AskIn(BaseModel):
    question: str = Field(min_length=2, max_length=500); lang: str | None = Field(default=None, max_length=10)
    module: Literal["glow", "hush"] | None = None; voice: bool = False

def _ask(db: Session, u: M.User, q: str, lang_asked: str | None, module: str | None, voice: bool, heard: str | None = None) -> dict:
    from .rji_ai import gate, settings_of
    from .rji_voice import speech_for
    g = gate(db, u, "support", risk="low"); s = settings_of(db, u); cfg = config(db)
    lang = lang_asked if lang_asked in LANGS or lang_asked == "hi-Latn" else (heard if heard in LANGS else (detect(q, base(s.get("lang"))) if s.get("autoDetect", True) else base(s.get("lang"))))
    out = answer_for(db, u, q, lang, module); out["tier"] = g["tier"]; out["greeting"] = cfg["greeting"].get(lang) or cfg["greeting"]["en"]
    if out["answer"] is None or out["escalate"]:
        out["next"] = {"ticket": bool(cfg["autoTicket"]), "category": _category(q), "subject": q[:120]}
        out["say"] = ("This needs a person from our team. I have prepared a ticket; send it and they answer in the app." if out["escalate"] else
                      "I did not find this in the help pages. I can open a support ticket for our team." if cfg["autoTicket"] else "I did not find this in the help pages. Here are the contact lines.")
        if not cfg["autoTicket"]:
            from .support_help import contacts
            out["contacts"] = contacts(db, getattr(u, "state", None))
    else: out["say"] = out["answer"]
    if voice and s["switches"].get("voiceReplies", True): out["speak"] = speech_for(db, u, out["say"][:1500], lang, float(s.get("speechRate") or 1.0))
    return out

@router.post("/rji/support/ask")
def ask(b: AskIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    return _ask(db, u, b.question.strip(), b.lang, b.module, b.voice)

class VoiceIn(BaseModel): url: str = Field(max_length=300); module: Literal["glow", "hush"] | None = None

@router.post("/rji/support/voice")
def voice(b: VoiceIn, u: M.User = Depends(write_limit("rji_voice")), db: Session = Depends(get_db)):
    from .rji_ai import settings_of
    from .rji_voice import config as vcfg
    from .speech import clip_to_text
    s = settings_of(db, u)
    if not s["switches"].get("microphone", True): raise HTTPException(403, "Microphone access is off in your RJI AI settings")
    text, heard = clip_to_text(db, u, b.url, "auto", vcfg(db)["maxClipSec"])
    if not text: return {"heard": "", "answer": None, "say": "I did not catch that. Please try again or type."}
    return {"heard": text[:500], **_ask(db, u, text, None, b.module, True, heard)}

class TicketIn(BaseModel):
    module: Literal["glow", "hush"] = "glow"; category: Literal[CATS] = "technical"  # type: ignore[valid-type]
    subject: str = Field(min_length=4, max_length=120); details: str = Field(min_length=10, max_length=2000)

@router.post("/rji/support/ticket")
def ticket(b: TicketIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .rji_ai import gate
    from .support_desk import NewIn, create
    if not config(db)["autoTicket"]: raise HTTPException(403, "Tickets through RJI AI are off; use the contact lines")
    gate(db, u, "support", risk="low")
    t = create(NewIn(module=b.module, category=b.category, subject=b.subject, details=f"[asked RJI AI first] {b.details}"), req, u, db)
    audit(db, u.handle, "rji.support.ticket", t.get("ticket") or t.get("id") or ""); db.commit(); return t

@router.get("/rji/support/account")
def account(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Self-service: the person's OWN account at a glance, for "what's my plan / did my payment go through / any open tickets".
    Reads only this user's rows and names each source it read, so nothing is hidden or invented. No one else's data, ever."""
    from sqlalchemy import select as _sel
    from .rji_ai import gate
    from . import rji_plans
    from .rji_lang import inr
    g = gate(db, u, "support", risk="low", count=False, switches=False)
    from .rji_ai import settings_of
    if settings_of(db, u)["switches"].get("accountChecks", True) is False: raise HTTPException(403, "Account checks are off in your RJI AI settings")
    sources = []
    acc = {"handle": u.handle, "name": u.name, "status": "suspended" if getattr(u, "suspended", False) else "active", "joinedAt": u.created_at}
    sources.append("your account")
    plan = rji_plans.sub_json(db, u); sources.append("your RJI subscription")
    orders = []
    for o in db.scalars(_sel(M.Order).where(M.Order.user_id == u.id).order_by(M.Order.at.desc()).limit(5)):
        orders.append({"id": o.id, "kind": o.kind, "amountText": inr(int(o.amount or 0)), "status": o.status, "at": o.at, "paidAt": o.paid_at, "note": o.note or ""})
    if orders: sources.append("your orders")
    tickets, openN = [], 0
    from .support_desk import SUPPORT_CATS, OPEN_STATES
    for t in db.scalars(_sel(M.Ticket).where(M.Ticket.reporter_id == u.id, M.Ticket.category.in_(SUPPORT_CATS)).order_by(M.Ticket.at.desc()).limit(5)):
        if t.status in OPEN_STATES: openN += 1
        tickets.append({"code": t.code, "category": t.category, "status": t.status, "at": t.at})
    if tickets: sources.append("your support tickets")
    return {"tier": g["tier"], "account": acc, "plan": plan, "orders": orders, "tickets": tickets, "openTickets": openN,
            "sources": sources, "note": "This is only your own account. RJI cannot show anyone else's details. Payments and account deletion still need your own confirmation."}

@router.get("/rji/support/capabilities")
def capabilities(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .rji_ai import gate
    g = gate(db, u, "support", count=False, switches=False); cfg = config(db)
    return {"tier": g["tier"], "autoTicket": cfg["autoTicket"], "languages": sorted(LANGS), "greeting": cfg["greeting"],
            "limits": ["Answers come from VibeLoop's help pages in your language; RJI does not invent policy.", "No phone line: support by voice happens inside the app.",
                       "Money, safety and legal questions go to a person on the team (a ticket), not to the AI."]}

class CfgIn(BaseModel):
    autoTicket: bool | None = None
    greeting: dict[str, str] | None = None; escalateWords: list[str] | None = Field(default=None, max_length=100)

@router.get("/admin/rji/support")
def admin_get(db: Session = Depends(get_db), _=Depends(perm("config"))): return {**config(db), "categories": CATS, "note": "RJI answers from help pages; what it cannot answer becomes a real ticket (or the contact lines when autoTicket is off)."}

@router.put("/admin/rji/support")
def admin_put(b: CfgIn, db: Session = Depends(get_db), staff=Depends(perm("config"))):
    row = kv_lock(db, NS, "support", {}); v = dict(row.value or {})
    if b.autoTicket is not None: v["autoTicket"] = b.autoTicket
    if b.greeting is not None: v["greeting"] = {k[:8]: x.strip()[:300] for k, x in b.greeting.items() if x.strip()}
    if b.escalateWords is not None: v["escalateWords"] = [w.strip().lower()[:40] for w in b.escalateWords if w.strip()][:100]
    row.value = v; audit(db, staff.handle, "rji.support.config", ",".join(k for k in ("autoTicket", "greeting", "escalateWords") if getattr(b, k) is not None)); db.commit(); return admin_get(db)
