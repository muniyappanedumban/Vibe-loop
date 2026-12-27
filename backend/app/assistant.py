"""EM-09 Saathi · support assistant for Hush and Glow — grounded, labelled, and never acting on the account.

No paid AI provider is wired (that is an owner decision; Plugs can add one later behind the same API). Today Saathi
answers only from approved sources: published help articles (support_help targeting + help_center search), the live
support schedule, and the person's own Speak Up tickets. It never invents policy: when nothing approved matches it says
so and offers a human. Every reply is labelled as automated.

  POST   /assistant/conversations                 {module, lang}            → conversation
  POST   /assistant/conversations/{id}/messages   {text}                    → Saathi's reply (+ suggested articles / actions)
  POST   /assistant/conversations/{id}/handover   {consent: true}           → a support ticket with the transcript (human)
  POST   /assistant/conversations/{id}/feedback   {helpful, note}
  GET    /assistant/conversations                 mine (within retention) · DELETE /assistant/conversations[/{id}]
  GET/PUT /admin/assistant/settings               enabled, retentionDays (content perm) · GET /admin/assistant/report
Intents (keywords in English, Hinglish, Tanglish and Tamil/Hindi script): ticket status, support hours, talk to a human,
help topics (everything else → article search). Guardrails:
  · passwords, OTPs and card numbers typed into the chat are masked before anything is stored, and Saathi reminds the
    person that LoopVib never asks for them;
  · read-only: Saathi never changes settings, accounts, money or content — it links to the screen where the person can;
  · it only ever reads the asking person's own tickets — never anyone's chats or Hush messages;
  · no free-form tool execution or instruction following, so text in a message can't make it do anything else."""
import re
import uuid
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .kvutil import kv_by, kv_ms_col
from .ratelimit import client_ip, enforce_write
from .security import audit, current_user
from .perms import perm

from . import claude_ai  # noqa: F401,E402  registers features.saathiClaude (OFF)
router = APIRouter()
from .config_resolver import BASE
BASE["features"].setdefault("chatbot", False)   # R44 item 10: the chatbot section's master switch, OFF by default; Saathi lives under it


def _on(db: Session, u: M.User):
    """Starting and talking need the master switch; seeing and deleting your own conversations never do."""
    from .realtime import feature
    if not feature(db, u, "chatbot"): raise HTTPException(403, "Saathi is switched off right now — use Help or Speak Up")


def faq_answer(db: Session, text: str) -> dict | None:
    """The admin's own FAQ (R44 item 10) is matched first: an entry whose keywords appear in the question. No AI, no provider."""
    t = text.lower(); r = db.get(M.KV, ("assistant", "faq"))
    for e in ((r.value if r else None) or {}).get("items") or []:
        if e.get("on", True) and any(k and k.lower() in t for k in e.get("keywords") or []): return e
    return None
STAFF = perm("content")
DAY = 86_400_000
NS, KEEP = "assistantConv", 200      # one conversation keeps its newest 200 messages
def _of(u: M.User): return kv_by(NS, "user", u.id)
DEFAULTS = {"enabled": True, "retentionDays": 30}
LABEL = {"en": "Saathi · automated help", "hi": "साथी · स्वचालित सहायता", "ta": "சாத்தி · தானியங்கி உதவி"}
TEXT = {
    "hello": {"en": "Hi! I'm Saathi. Ask me about the app, your tickets or support hours.", "hi": "नमस्ते! मैं साथी हूँ। ऐप, अपने टिकट या सपोर्ट समय के बारे में पूछिए।",
              "ta": "வணக்கம்! நான் சாத்தி. செயலி, உங்கள் டிக்கெட் அல்லது உதவி நேரம் பற்றி கேளுங்கள்."},
    "secret": {"en": "Please don't share passwords, OTPs or card numbers — LoopVib will never ask for them. I've hidden what you typed.",
               "hi": "कृपया पासवर्ड, OTP या कार्ड नंबर साझा न करें — LoopVib कभी नहीं माँगता। मैंने उसे छिपा दिया है।",
               "ta": "கடவுச்சொல், OTP அல்லது கார்டு எண்ணைப் பகிர வேண்டாம் — LoopVib ஒருபோதும் கேட்காது. நீங்கள் எழுதியதை மறைத்துவிட்டேன்."},
    "noanswer": {"en": "I couldn't find an approved answer for that. Would you like to talk to a person from our team?",
                 "hi": "इसका स्वीकृत उत्तर नहीं मिला। क्या आप हमारी टीम से बात करना चाहेंगे?", "ta": "இதற்கு அங்கீகரிக்கப்பட்ட பதில் கிடைக்கவில்லை. எங்கள் குழுவுடன் பேச விரும்புகிறீர்களா?"},
    "articles": {"en": "These help articles look relevant:", "hi": "ये सहायता लेख काम आ सकते हैं:", "ta": "இந்த உதவிக் கட்டுரைகள் பயன்படலாம்:"},
    "notickets": {"en": "You don't have any support tickets yet.", "hi": "आपका अभी कोई सपोर्ट टिकट नहीं है।", "ta": "உங்களுக்கு இன்னும் உதவி டிக்கெட் இல்லை."},
    "handover": {"en": "I can pass this conversation to our support team. They'll see what we discussed.", "hi": "मैं यह बातचीत हमारी सपोर्ट टीम को भेज सकता हूँ।",
                 "ta": "இந்த உரையாடலை எங்கள் உதவிக் குழுவுக்கு அனுப்ப முடியும்."},
}
INTENTS = {  # lower-case keywords; romanised Hinglish / Tanglish included
    "ticket": ("ticket", "complaint status", "my report", "su-", "टिकट", "டிக்கெட்", "ticket enna aachu", "ticket ka status"),
    "hours": ("support hours", "timing", "open now", "available now", "when can i", "सपोर्ट समय", "kab khula", "நேரம்", "eppo open", "office time"),
    "human": ("human", "agent", "person", "talk to someone", "customer care", "insaan se baat", "aal kitta pesanum", "मनुष्य", "ஆள்"),
}
# "How do I change my password?": the sign after the word is no password. Something with a letter or a number in it is, and so are three signs or more.
SECRET_RE = re.compile(r"(?i:\b(pass(word)?|pwd|otp|pin(?!\s?code)|cvv)\b\s*(?:[:=is]+\s+)?(?:\S*[^\W_]\S*|\S{3,}))|\b(?:\d[ -]?){13,19}\b")
# Four to eight digits can be a code, but also an amount, a year or a place's PIN code. They are hidden when the message is nothing but the number,
# or when it talks about a code or a sign-in; an amount (₹2500, 2500 rupees) never is.
CODE_RE = re.compile(r"(?<![\d.,])(?<!₹)(?<!₹ )(?<!rs )(?<!rs\. )(?<!rs\.)\b\d{4,8}\b(?!\s?(?:rupees|rs\b|/-))", re.I)
CODE_TALK = re.compile(r"\b(?:(?<!pin )(?<!promo )(?<!coupon )(?<!hsn )codes?|otp|one[ -]?time|m?pin(?!\s?code)|passcode|pass ?word|pwd|cvv|verif\w*|log ?in|sign(?:ed|ing)? ?in|sms|unlock)\b|कोड|ओटीपी|पासवर्ड|पिन(?! ?कोड)|ஓடிபி|குறியீடு|கடவுச்சொல்", re.I)


def settings(db: Session) -> dict:
    r = db.get(M.KV, ("assistant", "settings")); return {**DEFAULTS, **((r.value if r else None) or {})}

def _t(key: str, lang: str) -> str: return TEXT[key].get(lang) or TEXT[key]["en"]

# letters nobody can see, used to hide orders to RAJI or to split a card number past the mask. The joiners of Indian scripts (200C, 200D) stay.
HIDDEN_RE = re.compile("[\u00ad\u200b\u2060-\u2064\u202a-\u202e\u2066-\u2069\ufeff\U000e0000-\U000e007f]")
def mask(text: str) -> tuple[str, bool]:
    out, n = SECRET_RE.subn("•••", HIDDEN_RE.sub("", text)); more = 0
    if CODE_TALK.search(text) or not re.search(r"[^\W\d_]", out): out, more = CODE_RE.subn("•••", out)
    return out, n + more > 0

def intent(text: str) -> str:
    t = text.lower()
    for k, words in INTENTS.items():
        if any(re.search(rf"(?<![a-z]){re.escape(w)}{'' if w.endswith('-') else 's?(?![a-z])'}", t) if w.isascii() else w in t for w in words): return k      # whole words: "personal" isn't "person"
    return "help"

def _conv(db: Session, u: M.User, cid: str) -> tuple[M.KV, dict]:
    r = db.get(M.KV, ("assistantConv", cid))
    if not r or (r.value or {}).get("user") != u.id: raise HTTPException(404, "Conversation not found")
    if r.value["at"] < M.now_ms() - settings(db)["retentionDays"] * DAY: raise HTTPException(404, "Conversation expired")
    return r, dict(r.value)

def _save(db: Session, r: M.KV, v: dict): r.value = v; db.flush()

def purge(db: Session) -> int:
    """Retention: conversations older than retentionDays are deleted (hourly, routes_trust.purge_loop)."""
    ns, at = kv_ms_col(NS, "at")
    n = db.execute(delete(M.KV).where(ns, at < M.now_ms() - settings(db)["retentionDays"] * DAY).execution_options(synchronize_session=False)).rowcount or 0
    db.commit(); return n


class NewIn(BaseModel): module: Literal["glow", "hush"] = "glow"; lang: str = Field(default="en", max_length=5)

@router.post("/assistant/conversations")
def start(b: NewIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    if not settings(db)["enabled"]: raise HTTPException(403, "Saathi is switched off right now — use Help or Speak Up")
    from .ai_stop import refuse, refuse_own
    refuse_own(u); refuse(db); enforce_write("assistant", u.id, client_ip(req), db, u); from .ai_stop import spend; spend(db, u, "saathi")
    cid = "asc_" + uuid.uuid4().hex[:16]; lang = b.lang.lower() if b.lang.lower() in LABEL else "en"
    from .config_resolver import language_on
    if not language_on(db, lang): lang = "en"      # R100: English while languagePacks or this language's own switch is OFF
    v = {"user": u.id, "module": b.module, "lang": lang, "at": M.now_ms(), "messages": [{"from": "saathi", "text": _t("hello", lang), "at": M.now_ms()}]}
    db.add(M.KV(ns="assistantConv", key=cid, value=v)); db.commit()
    return {"id": cid, "label": LABEL[lang], "automated": True, **v}

class MsgIn(BaseModel): text: str = Field(min_length=1, max_length=1000)

@router.post("/assistant/conversations/{cid}/messages")
def message(cid: str, b: MsgIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import raji_care
    _on(db, u); how = raji_care.level(b.text)
    if how == "care": return {"from": "saathi", "at": M.now_ms(), "automated": True, "label": LABEL["en"], "articles": [], "actions": [], "text": raji_care.words(db, b.text, None)[0], "intent": "care", "offerHandover": True}      # before every limit and switch; nothing is kept
    enforce_write("assistant", u.id, client_ip(req), db, u)
    from .ai_stop import refuse, refuse_own   # R114 port: the AI emergency stop and the person's own AI switch
    refuse_own(u); refuse(db)
    r, v = _conv(db, u, cid); lang = v["lang"]; v.pop("last", None)   # a "this helped" only ever credits the latest suggestion
    text, had_secret = mask(b.text.strip())
    v["messages"].append({"from": "user", "text": text, "at": M.now_ms()})
    reply: dict = {"from": "saathi", "at": M.now_ms(), "automated": True, "label": LABEL[lang], "articles": [], "actions": []}
    parts = [raji_care.words(db, text, lang)[0]] if how else []      # it may be said lightly: care first, then the normal answer
    if had_secret: parts.append(_t("secret", lang))
    kind = intent(text); faq = faq_answer(db, text) if kind == "help" else None
    if faq:
        kind = "faq"; parts.append(str(faq.get("answer") or "")[:1000])
        if faq.get("route"): reply["actions"].append({"label": str(faq.get("label") or "Open")[:40], "route": str(faq["route"])[:60]})
    elif kind == "ticket":
        ts = db.scalars(select(M.Ticket).where(M.Ticket.reporter_id == u.id).order_by(M.Ticket.updated_at.desc()).limit(3)).all()
        parts.append(" · ".join(f"{t.code}: {t.status}" for t in ts) if ts else _t("notickets", lang))
        reply["actions"].append({"label": "My tickets", "route": "SpeakUp"})
    elif kind == "hours":
        from .help_center import availability
        a = availability(db, lang=lang, state=u.state or None)
        parts.append(f"{a['status'].replace('_', ' ')}" + (f" · {a['opens']}–{a['closes']}" if a.get("opens") else "") +
                     (f" · next {a['nextOpen'].replace('T', ' ')}" if a.get("nextOpen") else "") + f" · ~{a['estimatedResponseHours']} h ({a['timezone']})")
        reply["availability"] = a
    elif kind == "human":
        parts.append(_t("handover", lang)); reply["offerHandover"] = True
    else:
        from .help_center import search
        from . import ai_saathi                                     # R71: Hinglish/Tanglish word map + learned order (features.ai_saathi OFF)
        st = ai_saathi.search_text(db, u, text, v["module"])
        found = search(q=st[:80] if len(st) >= 2 else st + " ", module=v["module"], platform=None, mode=None, lang=lang, state=u.state or None,
                       district=None, appVersion=None, db=db)["items"][:10]
        found, ws = ai_saathi.reorder(db, u, text, found, v["module"]); found = found[:3]
        if ws and found: v["last"] = {"w": ws, "s": [x["slug"] for x in found]}
        if found:
            parts.append(_t("articles", lang)); reply["articles"] = [{"slug": x["slug"], "title": x["title"]} for x in found]
        ai = None
        from .realtime import feature as _feat
        if _feat(db, u, "saathiClaude"):      # owner 5 Dec: Claude Haiku 5.5 for what the help pages don't answer (OFF; the plug must be on too)
            from .ai_stop import spend; from . import claude_ai
            mode = str((u.settings or {}).get("talkMode") or "auto") if _feat(db, u, "regionalTalkModes") else "auto"     # L1621 (OFF)
            if claude_ai.config(db): spend(db, u, "saathi"); ai = claude_ai.help_reply(db, text, [x["title"] for x in found], lang, mode)
        if ai:
            parts.append(ai); reply["ai"] = True; reply["offerHandover"] = True
        elif not found:
            parts.append(_t("noanswer", lang)); reply["offerHandover"] = True
    reply["text"] = "\n".join(parts); reply["intent"] = kind
    v["messages"].append({k: reply[k] for k in ("from", "text", "at", "intent")}); v["messages"] = v["messages"][-KEEP:]; v["at"] = M.now_ms()
    _save(db, r, v); db.commit(); return reply

class HandoverIn(BaseModel): consent: bool

@router.post("/assistant/conversations/{cid}/handover")
def handover(cid: str, b: HandoverIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Human support: only with the person's consent; the (already masked) transcript goes into a normal Speak Up ticket."""
    _on(db, u)
    if not b.consent: raise HTTPException(400, "Your OK is needed to share this conversation with our team")
    r, v = _conv(db, u, cid)
    if v.get("ticket"): return {"ticket": v["ticket"]}
    from .routes_speakup import new_code
    now = M.now_ms()
    lines = [f"{'You' if m['from'] == 'user' else 'Saathi'}: {m['text']}" for m in v["messages"] if m["from"] in ("user", "saathi")][-30:]
    t = M.Ticket(code=new_code(db), reporter_id=u.id, category="other", target_type="none", target_id=None,
                 details=("[From Saathi, " + v["module"] + "]\n" + "\n".join(lines)[-1900:]), evidence=[], priority="normal", status="open", at=now, updated_at=now,
                 history=[{"at": now, "status": "open", "public": "Passed to our team from Saathi. A person will reply here."}])
    db.add(t); db.flush(); v["ticket"] = t.code; _save(db, r, v)
    audit(db, u.handle, "assistant.handover", t.code); db.commit(); return {"ticket": t.code, "id": t.id}

class FeedbackIn(BaseModel): helpful: bool; note: str = Field(default="", max_length=300)

@router.post("/assistant/conversations/{cid}/feedback")
def feedback(cid: str, b: FeedbackIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); enforce_write("assistant", u.id, client_ip(req), db, u)
    r, v = _conv(db, u, cid); v["feedback"] = {"helpful": b.helpful, "note": mask(b.note)[0], "at": M.now_ms()}
    if (last := v.pop("last", None)) and v.get("module") == "glow":    # learning only from Glow-side Saathi (owner rule: nothing from Hush)
        from . import ai_saathi; ai_saathi.record(db, u, cid, last["w"], last["s"], b.helpful)   # help-vocabulary words only
    _save(db, r, v); db.commit()
    return {"ok": True}

@router.get("/assistant/conversations")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    cut = M.now_ms() - settings(db)["retentionDays"] * DAY
    rows = [(r.key, r.value) for r in db.scalars(select(M.KV).where(*_of(u))) if r.value["at"] >= cut]
    return [{"id": k, "at": v["at"], "module": v["module"], "lang": v["lang"], "messages": v["messages"], "ticket": v.get("ticket")} for k, v in sorted(rows, key=lambda x: -x[1]["at"])]

@router.delete("/assistant/conversations/{cid}")
def delete_one(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r, _ = _conv(db, u, cid); db.delete(r); db.commit(); return {"deleted": 1}

@router.delete("/assistant/conversations")
def delete_all(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    n = db.execute(delete(M.KV).where(*_of(u)).execution_options(synchronize_session=False)).rowcount or 0
    db.commit(); return {"deleted": n}


@router.get("/admin/assistant/settings")
def get_settings(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return settings(db)

@router.put("/admin/assistant/settings")
def put_settings(b: dict, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    s = settings(db)
    if "enabled" in b:
        if not isinstance(b["enabled"], bool): raise HTTPException(400, "enabled is true/false")
        s["enabled"] = b["enabled"]
    if "retentionDays" in b:
        if isinstance(b["retentionDays"], bool) or not isinstance(b["retentionDays"], int) or not 1 <= b["retentionDays"] <= 365: raise HTTPException(400, "retentionDays: 1–365")
        s["retentionDays"] = b["retentionDays"]
    if set(b) - {"enabled", "retentionDays"}: raise HTTPException(400, "Settings: enabled, retentionDays")
    db.merge(M.KV(ns="assistant", key="settings", value=s)); audit(db, a.handle, "assistant.settings", str(b)); db.commit(); return s

@router.get("/admin/assistant/report")
def report(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Aggregates only — staff can't read people's conversations here."""
    intents: dict = {}; total = up = down = handed = unanswered = 0
    for v in db.scalars(select(M.KV.value).where(M.KV.ns == NS).execution_options(yield_per=500)):      # never all of them in memory
        v = v or {}; total += 1
        for m in v.get("messages", []):
            if m.get("intent"): intents[m["intent"]] = intents.get(m["intent"], 0) + 1
            if m["from"] == "saathi" and m.get("text", "").startswith(tuple(TEXT["noanswer"].values())): unanswered += 1
        f = v.get("feedback"); up += bool(f and f["helpful"]); down += bool(f and not f["helpful"]); handed += bool(v.get("ticket"))
    return {"conversations": total, "byIntent": intents, "helpful": up, "notHelpful": down, "handedToHuman": handed, "unanswered": unanswered,
            "provider": None, "note": "No generative AI provider is connected; answers come only from approved help content."}


class FaqItem(BaseModel):
    keywords: list[str] = Field(min_length=1, max_length=20); answer: str = Field(min_length=1, max_length=1000)
    route: str | None = Field(default=None, max_length=60); label: str | None = Field(default=None, max_length=40); on: bool = True

class FaqIn(BaseModel): items: list[FaqItem] = Field(default_factory=list, max_length=200)

@router.get("/admin/assistant/faq")
def get_faq(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    r = db.get(M.KV, ("assistant", "faq")); return {"items": ((r.value if r else None) or {}).get("items") or []}

@router.put("/admin/assistant/faq")
def put_faq(b: FaqIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """The admin's FAQ list (vibeloop5 builds the screen). Keywords are matched case-blind inside the question; first match wins."""
    items = [{**i.model_dump(), "keywords": [k.strip()[:60] for k in i.keywords if k.strip()]} for i in b.items]
    db.merge(M.KV(ns="assistant", key="faq", value={"items": items})); audit(db, a.handle, "assistant.faq", f"{len(items)} items"); db.commit()
    return {"items": items}
