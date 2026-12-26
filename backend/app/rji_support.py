"""RAJI help and support (owner 12 Dec: "customer support voice call reply … without human help"). features.rjiSupport OFF; catalogue "support"
is in the Free plan's core.

What it does, honestly: RAJI answers from the Help Centre articles the person's context sees (support_help.resolve: module, platform, language,
State), ranked by public_help_ask.rank (rules; a model, when on, only rephrases in the person's language). When nothing fits it DRAFTS a support
ticket (support_desk.create, the real ticket) so a person on the staff can answer; the admin can turn that off and show the contact lines instead
(support_help.contacts). A voice question is a clip → speech.clip_to_text → the same answer → rji_voice.speech_for, in the language heard.
There is no "AI phone line": LoopVib has no telephony; support calls happen inside the app (voice turns), said in capabilities.
  POST /rji/support/ask {question, lang?, module?, voice?}        · POST /rji/support/voice {url, module?}
  POST /rji/support/ticket {module, category, subject, details}  (gate "support"; the same ticket a person files)
  GET  /rji/support/capabilities · admin GET/PUT /admin/rji/support {autoTicket, greeting, escalateWords}"""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .kvutil import kv_lock
from .perms import perm
from .ratelimit import write_limit
from .rji_lang import LANGS, base, detect, label
from .security import audit, current_user

router = APIRouter(tags=["rji"])
NS = "rji"
REPLY = ("off", "closed", "always")      # RAJI writes the first line on a new ticket: never, only while support is closed, or always (owner 14 Dec)
NOT_AUTO = ("payment", "ads_billing", "refund_help", "subscription")    # money is answered by a person
DEFAULTS = {"autoTicket": True, "autoReply": "off", "greeting": {"en": "Hi, RAJI here. I answer from LoopVib's help pages; if I cannot, I open a ticket for our team.",
                                                              "hi": "नमस्ते, मैं RAJI हूँ। मैं LoopVib के सहायता पृष्ठों से जवाब देता हूँ; न मिले तो हमारी टीम के लिए टिकट खोलता हूँ।",
                                                              "hi-Latn": "Namaste, RAJI yahan. Main LoopVib ke help pages se jawab deta hoon; na mile to team ke liye ticket kholta hoon."},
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

def part_pages(db: Session, u: M.User) -> list[dict]:
    """One help card for every part that is on for this person: the plain name and line from data/switch_lines.json (what it does, never how).
    Parts that are off for them are never named."""
    import json, pathlib
    from .feature_center import _own_switches
    lines = json.loads((pathlib.Path(__file__).parent / "data" / "switch_lines.json").read_text("utf-8")); on = _own_switches(db, u)[0]
    out = [{"slug": f"part:{k}", "title": v["name"].split(": ", 1)[-1], "summary": v["line"], "kind": "part"} for k, v in lines.items() if isinstance(v, dict) and v.get("line") and on.get(k) is True]
    if on.get("moduleRules") is True:      # the admin's rules of each module and section (module_rules), so RAJI can quote them
        from .module_rules import items
        out += [{"slug": f"rules:{k}", "title": (v.get("name") or {}).get("en") or k, "summary": (v.get("rules") or {}).get("en", ""), "kind": "rules"} for k, v in items(db).items() if (v.get("rules") or {}).get("en")]
    return out

def how_to_video(db: Session, u: M.User, module: str | None, q: str = "", lang: str = "en") -> dict | None:
    """The uploaded how-to video for the part asked about (Tours page, vibeloop4): the module in context, else one named in the question.
    None when tours are off for this person, that part's tour is off, or no video was uploaded."""
    from . import app_tours as T
    m = module if module in T.MODULES else next((k for k in T.MODULES if k in q.lower() or T.DEFAULT[k]["name"].lower() in q.lower()), None)
    if not m or not T._on(db, u): return None
    s = T.settings(db)[m]
    v = s["video"].get(base(lang)) or s["video"].get("en") if s["on"] else None
    return {"module": m, "name": T.DEFAULT[m]["name"], "video": v} if v else None

MAKE_WORDS = ("make me", "make a", "design", "create a", "invitation", "visiting card", "resume", "poster", "menu", "certificate")
def design_ideas(db: Session, u: M.User, q: str) -> list[dict]:
    """"Make me a wedding invite": up to three ready-made designs that fit, only when the Design maker and its library are on for this person
    and only designs (and kinds) the admin shows. RAJI never passes a switch; the person opens one and fills in their own words."""
    ql = q.lower()
    if not any(w in ql for w in MAKE_WORDS): return []
    from . import design_library as L, maker as K
    from .realtime import feature
    if not (K.tool_on(db, u, "design") and feature(db, u, "designLibrary")): return []
    off, so = L.hidden(db), L.sets_off(db); shown = [t for t in L.ALL if t["id"] not in off and t["set"] not in so]
    stop = set(MAKE_WORDS) | {"me", "a", "an", "the", "for", "my", "please", "make", "create", "one"}
    words = [w for w in ql.replace(",", " ").split() if w not in stop and len(w) > 2][:6]
    kind = next((k for k, st in L.SETS.items() if k in ql or st.get("name", "").lower() in ql), "")
    best = sorted(shown, key=lambda t: (-(t["set"] == kind) * 3 - sum(w in f"{t['name'].lower()} {t['tags']}" for w in words)))
    return [{"id": t["id"], "set": t["set"], "name": t["name"]} for t in best[:3] if (t["set"] == kind or any(w in f"{t['name'].lower()} {t['tags']}" for w in words))]

def spelled(db: Session, u: M.User, q: str, pages: list[dict]) -> str | None:
    """The question with misspelt words swapped for the closest word the help pages use (features.helpSpelling, OFF); None when nothing changes."""
    from difflib import get_close_matches
    from .public_help_ask import words
    from .realtime import feature
    if not feature(db, u, "helpSpelling"): return None
    known = set(words(" ".join(f"{p.get('title','')} {p.get('body','') or p.get('text','')}" for p in pages)))
    fixed = [w if w in known or len(w) < 3 else (get_close_matches(w, known, 1, 0.75) or [w])[0] for w in words(q)]
    return " ".join(fixed) if fixed != words(q) else None


def answer_for(db: Session, u: M.User, q: str, lang: str, module: str | None, rephrase: bool = True) -> dict:
    """The best help page for the question in the person's context; `escalate` when the words call for a person first."""
    from .help_center import _articles, _ctx
    from .public_help_ask import answer
    cfg = config(db); ctx = _ctx(module, "app", None, base(lang), getattr(u, "state", None), None, None)
    from .rji_languages import answers_in
    lang = answers_in(db, lang); pages = _articles(db, ctx); out = answer(q, pages)
    if not out.get("answer") and (pp := part_pages(db, u)): out = answer(q, pp)     # 24/7 help on every part: its own plain line, when no help page fits
    if not out.get("answer") and (fix := spelled(db, u, q, pages)): out = {**answer(fix, pages), "didYouMean": fix}     # "hw to chnage pasword" → "how to change password"
    out["lang"] = lang; out["label"] = label(lang)
    out.setdefault("sources", ([out["source"]] if out.get("source") else []) + list(out.get("more") or []))   # the same shape as Ask LoopVib on the website (vibeloop9, decision 9)
    when = {p["slug"]: (p.get("version"), p.get("updatedAt")) for p in pages}      # a source says which version of the page it was, and from when (RAJI command 28)
    out["sources"] = [{**x, "version": when[x["slug"]][0], "updatedAt": when[x["slug"]][1]} if x.get("slug") in when else x for x in out["sources"]]
    if (hv := how_to_video(db, u, module, q, lang)): out["howTo"] = hv
    if (di := design_ideas(db, u, q)): out["designs"] = di      # "make me a …": the designs to start from     # nothing when no video was uploaded
    out["escalate"] = any(w in q.lower() for w in cfg["escalateWords"])
    if rephrase and out.get("answer") and lang not in ("en",):
        from . import rji_models
        from .rji_ai import gate
        try:
            g = gate(db, u, "support", count=False, switches=False)
            r = rji_models.generate(db, u, g["tier"], [{"from": "system", "text": f"Rephrase this LoopVib help text in {'Hinglish (Hindi in Latin letters)' if lang == 'hi-Latn' else LANGS[base(lang)][0]}, same meaning, no additions."}, {"from": "user", "text": out["answer"]}])
            if r: out["answer"], out["translated"] = r["text"], r["source"]
        except Exception: pass
    return out

def first_reply(db: Session, u: M.User, category: str, module: str, department: str | None, text: str) -> str | None:
    """RAJI's one automatic line on a new ticket, or None. Only words from our published help pages, no model, and it says a person still reads the ticket.
    Never for money, for words that need a person first, or for a ticket that already went through RAJI."""
    from .help_center import availability
    from .realtime import feature
    when = config(db)["autoReply"]
    if when not in ("closed", "always") or category in NOT_AUTO or text.startswith("[asked RAJI first]") or feature(db, u, "rji") is not True or feature(db, u, "rjiSupport") is not True: return None
    if when == "closed" and availability(db, department)["status"] in ("available", "limited"): return None
    lang = detect(text, "en"); out = answer_for(db, u, text[:500], lang, module, rephrase=False)
    if out["escalate"] or not out.get("answer"): return None
    src = out["source"]["title"] if out.get("source") else None
    return f"RAJI here, with an automatic answer from our help pages{f' ({src})' if src else ''}:\n\n{out['answer'][:1200]}\n\nIf this does not solve it, do nothing: a person from our team will still read your ticket."

class AskIn(BaseModel):
    question: str = Field(min_length=2, max_length=500); lang: str | None = Field(default=None, max_length=10)
    module: Literal["glow", "hush"] | None = None; voice: bool = False

def _ask(db: Session, u: M.User, q: str, lang_asked: str | None, module: str | None, voice: bool, heard: str | None = None) -> dict:
    from .realtime import feature
    from .rji_ai import gate, on_for, settings_of
    from .rji_voice import speech_for
    from . import raji_care
    how = raji_care.level(q)
    if how == "care" and on_for(db, u) and feature(db, u, "rjiSupport") is True:      # before the plan, the day's limit and the help pages
        lg = raji_care.lang_of(db, q, lang_asked); said, tap = raji_care.words(db, q, lang_asked); cfg = config(db)
        return {"answer": said, "say": said, "lang": lg, "label": label(lg), "sources": [], "escalate": True, "tier": "free", "care": True, "actions": tap, "greeting": cfg["greeting"].get(lg) or cfg["greeting"]["en"], "next": {"ticket": bool(cfg["autoTicket"]), "category": _category(q), "subject": q[:120]},
                **({"speak": speech_for(db, u, said[:1500], lg, 1.0)} if voice else {})}
    g = gate(db, u, "support", risk="low"); s = settings_of(db, u); cfg = config(db)
    lang = lang_asked if lang_asked in LANGS or lang_asked == "hi-Latn" else (heard if heard in LANGS else (detect(q, base(s.get("lang"))) if s.get("autoDetect", True) else base(s.get("lang"))))
    from .raji_paywords import answer as no_closed_prices
    out = no_closed_prices(db, u, answer_for(db, u, q, lang, module)); out["tier"] = g["tier"]; out["greeting"] = cfg["greeting"].get(lang) or cfg["greeting"]["en"]
    if out["answer"] is None or out["escalate"]:
        out["next"] = {"ticket": bool(cfg["autoTicket"]), "category": _category(q), "subject": q[:120]}
        out["say"] = ("This needs a person from our team. I have prepared a ticket; send it and they answer in the app." if out["escalate"] else
                      "I did not find this in the help pages. I can open a support ticket for our team." if cfg["autoTicket"] else "I did not find this in the help pages. Here are the contact lines.")
        if not cfg["autoTicket"]:
            from .support_help import public_contacts
            out["contacts"] = public_contacts(None, getattr(u, "state", None), db)["channels"]      # the checked ones only, like the Help page
    else: out["say"] = out["answer"]
    if how: said, tap = raji_care.words(db, q, lang); out.update(care=True, actions=tap, say=f"{said}\n\n{out['say']}", answer=f"{said}\n\n{out['answer']}" if out["answer"] else None)
    if voice and s["switches"].get("voiceReplies", True): out["speak"] = speech_for(db, u, out["say"][:1500], lang, float(s.get("speechRate") or 1.0))
    db.commit()      # the use that gate() counted: without this a number a day never ran out
    return out

@router.post("/rji/support/ask")
def ask(b: AskIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .raji_care import limit
    limit(db, u, req, b.question)
    return _ask(db, u, b.question.strip(), b.lang, b.module, b.voice)

class VoiceIn(BaseModel): url: str = Field(max_length=300); module: Literal["glow", "hush"] | None = None

@router.post("/rji/support/voice")
def voice(b: VoiceIn, u: M.User = Depends(write_limit("rji_voice")), db: Session = Depends(get_db)):
    from .rji_ai import settings_of
    from .rji_voice import config as vcfg
    from .ai_stop import switch_off
    from .speech import clip_to_text
    s = settings_of(db, u)
    if not s["switches"].get("microphone", True): raise switch_off("microphone", "Microphone access is off in your RAJI settings")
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
    if not config(db)["autoTicket"]: raise HTTPException(403, "Tickets through RAJI are off; use the contact lines")
    gate(db, u, "support", risk="low", count=False)      # reaching a person never costs one of RAJI's answers, and a used-up day doesn't stop it
    t = create(NewIn(module=b.module, category=b.category, subject=b.subject, details=f"[asked RAJI first] {b.details}"[:2000]), req, u, db)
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
    from .ai_stop import switch_off
    from .rji_ai import settings_of
    if settings_of(db, u)["switches"].get("accountChecks", True) is False: raise switch_off("accountChecks", "Account checks are off in your RAJI settings")
    sources = []
    acc = {"handle": u.handle, "name": u.name, "status": "suspended" if getattr(u, "suspended", False) else "active", "joinedAt": u.created_at}
    sources.append("your account")
    plan = rji_plans.sub_json(db, u); sources.append("your RAJI subscription")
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
            "sources": sources, "note": "This is only your own account. RAJI cannot show anyone else's details. Payments and account deletion still need your own confirmation."}

@router.get("/rji/support/capabilities")
def capabilities(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .rji_ai import gate
    g = gate(db, u, "support", count=False, switches=False); cfg = config(db)
    return {"tier": g["tier"], "autoTicket": cfg["autoTicket"], "languages": sorted(LANGS), "greeting": cfg["greeting"],
            "limits": ["Answers come from LoopVib's help pages in your language; RAJI does not invent policy.", "No phone line: support by voice happens inside the app.",
                       "Money, safety and legal questions go to a person on the team (a ticket), not to the AI."]}

class CfgIn(BaseModel):
    autoTicket: bool | None = None; autoReply: Literal["off", "closed", "always"] | None = None
    greeting: dict[str, str] | None = None; escalateWords: list[str] | None = Field(default=None, max_length=100)

@router.get("/admin/rji/support")
def admin_get(db: Session = Depends(get_db), _=Depends(perm("config"))): return {**config(db), "categories": CATS, "note": "RAJI answers from help pages; what it cannot answer becomes a real ticket (or the contact lines when autoTicket is off)."}

@router.put("/admin/rji/support")
def admin_put(b: CfgIn, db: Session = Depends(get_db), staff=Depends(perm("config"))):
    row = kv_lock(db, NS, "support", {}); v = dict(row.value or {})
    if b.autoTicket is not None: v["autoTicket"] = b.autoTicket
    if b.autoReply is not None: v["autoReply"] = b.autoReply
    if b.greeting is not None: v["greeting"] = {k[:8]: x.strip()[:300] for k, x in b.greeting.items() if x.strip()}
    if b.escalateWords is not None: v["escalateWords"] = [w.strip().lower()[:40] for w in b.escalateWords if w.strip()][:100]
    row.value = v; audit(db, staff.handle, "rji.support.config", ",".join(k for k in ("autoTicket", "autoReply", "greeting", "escalateWords") if getattr(b, k) is not None)); db.commit(); return admin_get(db)


# ---------------- RAJI help for a company (LoopVib for Enterprise, features.entRji, OFF) ----------------
# Answers come from two places only: the company's OWN figures, read through the same role and scope rules as its panel (enterprise.ctx_of,
# branch_where, my_brands), and the published Enterprise help pages (enterprise_help). No model is called, so nothing is made up and nothing
# is spent. The company comes from the signed-in person's membership, never from the request. OFF = 404.
ENT_FACTS = (  # (topic, permission as in enterprise.allowed, words that ask for it)
    ("branches", "campaigns.read", ("branch", "branches", "outlet", "outlets", "store", "stores", "shop", "shops")),
    ("brands", "brands.read", ("brand", "brands")),
    ("people", "manage", ("people", "member", "members", "staff", "seat", "seats", "team", "invite", "invites")),
    ("limits", "billing.read", ("limit", "limits", "spend", "spending", "budget cap")),
    ("status", "", ("frozen", "freeze", "closed", "status", "active")),
    ("role", "", ("my role", "my access", "can i", "what can i", "allowed", "my scope")),
)
ENT_ASKS = ("how many", "how much", "count", "number of", "total", "kitne", "kitna", "kitni", "ethana", "evvalavu", "what is our", "what are our", "is our", "are we", "list", "show")

def _ent(u: M.User, db: Session):
    from .enterprise import ctx_of
    from .realtime import feature
    if feature(db, u, "rji") is not True: raise HTTPException(404, "Not found")
    return ctx_of(db, u, "entRji")

def _ent_topic(q: str) -> str | None:
    import re
    low = " " + re.sub(r"[^\w ]+", " ", q.lower()) + " "
    if any(f" {w} " in low for w in ENT_FACTS[5][2]): return "role"
    if not any(a in low for a in ENT_ASKS): return None             # "how do I add a branch" is a help question, not a figure
    for topic, _, words in ENT_FACTS:
        if any(f" {w} " in low for w in words): return topic
    return None

def _ent_fact(x, topic: str) -> str:
    from sqlalchemy import func, select
    from .enterprise import EntBranch, allowed, branch_where, my_brands
    part = " in the part of the company you look after" if x.scope else ""
    if topic == "role":
        s = x.scope; seen = "the whole company" if not s else ", ".join(f"{len(v)} {n}" for n, v in (("brands", s.brand_ids), ("branches", s.branch_ids), ("zones", s.zones)) if v) or "nothing yet (ask the company owner to choose your part)"
        return f"Your role is {x.role.replace('_', ' ')}. You see {seen}."
    need = next(n for t, n, _ in ENT_FACTS if t == topic)
    if need and not allowed(x, need) or topic == "limits" and x.scope: raise PermissionError      # the limits are the whole company's: not for someone who looks after one part
    if topic == "status": return {"on": "Your company is active.", "frozen": "Your company is frozen. Ask LoopVib support."}.get(x.co.status, "Your company is closed.")
    if topic == "branches":
        rows = x.db.execute(select(EntBranch.status, func.count()).where(*branch_where(x)).group_by(EntBranch.status)).all(); n = dict(rows)
        return f"{sum(n.values())} branches{part}: {n.get('open', 0)} open, {n.get('closed', 0)} closed."
    if topic == "brands":
        b = my_brands(x); return f"{len(b)} brands{part}" + (": " + ", ".join(i.name for i in b[:20]) + ("…" if len(b) > 20 else "") if b else "") + "."
    if topic == "people":
        from .routes_org import _org, _view
        v = _view(x.db, x.adv, _org(x.db, x.id), x.role); return f"{len(v['members'])} people, {v['seatsUsed']} of {v['seats']} seats used, {len(v['invites'])} invites waiting."
    lim = x.co.limits or {}                                          # limits: money is stored in whole paise
    return (f"Limits: {lim.get('brands', 0)} brands, {lim.get('branches', 0)} branches, {lim.get('people', 0)} people. "
            f"Monthly spending limit: ₹{int(lim.get('monthlySpend') or 0) // 100:,}" + (". Nothing can be spent until LoopVib finance sets it." if not lim.get("monthlySpend") else "."))

def _ent_pages(db: Session, u: M.User) -> list[dict]:
    from .enterprise import on
    if not on(db, u, "entHelp"): return []
    from .enterprise_help import ent_help
    return ent_help(u, db)["items"]

@router.get("/ent/rji")
def ent_rji(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .enterprise import allowed
    x = _ent(u, db)
    return {"on": True, "helpPages": len(_ent_pages(db, u)), "topics": [t for t, n, _ in ENT_FACTS if (not n or allowed(x, n)) and not (t == "limits" and x.scope)], "automated": True,
            "note": "Answers come from your company's own figures and the Enterprise help pages. Nothing is guessed."}

class EntAskIn(BaseModel): question: str = Field(min_length=2, max_length=500)

@router.post("/ent/rji/ask")
def ent_rji_ask(b: EntAskIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    from .public_help_ask import answer
    from . import raji_care
    x = _ent(u, db); q = b.question.strip(); topic = _ent_topic(q)
    if (how := raji_care.level(q)): said, tap = raji_care.words(db, q, None); care = {"kind": "help", "answer": said, "sources": [], "actions": tap, "care": True, "automated": True}
    if how == "care": return care
    if how: topic = None
    if topic:
        try: return {"kind": "data", "topic": topic, "answer": _ent_fact(x, topic), "sources": [], "automated": True}
        except PermissionError: return {"kind": "refused", "topic": topic, "answer": f"Your role ({x.role.replace('_', ' ')}) can't see that. Ask the company owner.", "sources": [], "automated": True}
    out = answer(q, _ent_pages(db, u))
    if how: return {**care, "answer": raji_care.put_first(db, q, None, out.get("answer")), "sources": out.get("sources") or []}
    if not out.get("answer"): return {"kind": "none", "answer": None, "sources": [], "contact": True, "automated": True, "say": "I have no help page on that yet. Ask your LoopVib support contact."}
    return {"kind": "help", **out}
