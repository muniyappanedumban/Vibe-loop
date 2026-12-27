"""RAJI automations (R192 phase 3, owner GO 12 Dec): rules, the approval inbox, automatic replies to chats and comments, scheduled tasks,
and the integration centre. Everything OFF: features.rji + rjiMessaging / rjiSocial / rjiAutomation / rjiScheduling / rjiIntegrations.

RULES   KV ("rji", "rules:<uid>") {items: [{id, kind: dm|comment, mode: suggest|approve|auto, when: always|away|keywords, keywords, hours {from,to,days},
        text (a template; "" = ask the model, fall back to the plain template), on, at}]}. Count limited by the "automations" entitlement.
INBOX   KV ("rji", "inbox:<uid>") {items: [{id, kind, convId|postId|commentId, from, heard, draft, lang, mode, at, status: waiting|sent|dropped}]}:
        what RAJI would say, waiting for the person's tap (suggest/approve). Sending goes through the ordinary send path (routes_chat.add_message /
        a Comment row), as the person, labelled: meta {"auto": "rji"} on a chat message; the text itself starts with the AI disclosure the first time
        RAJI speaks in a conversation (owner rule: RAJI always says it is an AI assistant to somebody else).
HOOKS   after_message(db, c, m, sender) from routes_chat (1:1 chats, after the business reply hook); after_comment(db, p, cm, by) from the comment route.
        Never raise: a chat or comment is never stopped by RAJI. mode auto needs approval setting "auto" too; "approve"/"suggest" queue a draft.
TASKS   KV ("rji", "tasks:<uid>") {items: [{id, owner, trigger: at|daily|weekly, dueAt (ms), tz: Asia/Kolkata, action: remind|summary, payload, approval,
        status: waiting|done|failed|paused, tries, result, error, at}]}: the brief's task fields. run_due(db) from the "rji" background loop (every 60 s) makes
        a Notice for remind/summary and re-plans a daily/weekly task; a failed one is retried 3 times then marked failed. Restart-safe: nothing is in memory.
        Reminders from chat with a time ("at 3 pm", "kal subah 9 baje", "every Monday"; raji_said reads it in 13 languages) become tasks too (rji_chat.add_reminder calls
        plan_reminder). A reminder and its task belong together: taking one away takes the other, and a reminder whose task is over is done (rji_chat._live).
        Lock order everywhere: the reminders row, then the tasks row.
INTEGRATIONS  KV ("rji", "integrations:<uid>"): per provider {status: connected|off|unavailable, at}. vibeloop_dm and vibeloop_comments are real
        (this server). email, sms are "unavailable" until the admin marks a provider configured in ("rji", "integrations") and that
        is OFF with no keys: no claim of a working integration is made (owner rule 17). Admin GET/PUT /admin/rji/integrations."""
import copy, datetime as dt, logging, re, threading
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, raji_said
from .db import get_db, SessionLocal
from .kvutil import kv_lock, kv_put
from .perms import perm
from .config_resolver import BASE
from .feature_registry import META
from .rji_lang import base, detect, disclosure
from .security import audit, current_user

log = logging.getLogger("vibeloop.rji")
router = APIRouter(tags=["rji-auto"])
NS = "rji"; IST = dt.timezone(dt.timedelta(hours=5, minutes=30), "IST")
MAX_INBOX, MAX_TASKS, RETRIES = 100, 200, 3
PROVIDERS = {"vibeloop_dm": "LoopVib messages", "vibeloop_comments": "LoopVib comments", "email": "Email", "sms": "SMS"}
PLAIN = {"en": "Thanks for your message. {name} will get back to you soon.", "hi": "आपके संदेश के लिए धन्यवाद। {name} जल्द ही आपसे संपर्क करेंगे।", "hi-Latn": "Aapke message ke liye dhanyavaad. {name} jaldi aapse baat karenge.",
         "ta": "உங்கள் செய்திக்கு நன்றி. {name} விரைவில் உங்களைத் தொடர்புகொள்வார்.", "te": "మీ సందేశానికి ధన్యవాదాలు. {name} త్వరలో మీతో మాట్లాడతారు.", "kn": "ನಿಮ್ಮ ಸಂದೇಶಕ್ಕೆ ಧನ್ಯವಾದಗಳು. {name} ಶೀಘ್ರದಲ್ಲೇ ಉತ್ತರಿಸುತ್ತಾರೆ.",
         "ml": "നിങ്ങളുടെ സന്ദേശത്തിന് നന്ദി. {name} ഉടൻ മറുപടി നൽകും.", "mr": "तुमच्या संदेशासाठी धन्यवाद. {name} लवकरच उत्तर देतील.", "bn": "আপনার বার্তার জন্য ধন্যবাদ। {name} শিগগিরই উত্তর দেবেন।",
         "gu": "તમારા સંદેશ માટે આભાર. {name} ટૂંક સમયમાં જવાબ આપશે.", "pa": "ਤੁਹਾਡੇ ਸੁਨੇਹੇ ਲਈ ਧੰਨਵਾਦ। {name} ਜਲਦੀ ਜਵਾਬ ਦੇਣਗੇ।", "or": "ଆପଣଙ୍କ ବାର୍ତ୍ତା ପାଇଁ ଧନ୍ୟବାଦ। {name} ଶୀଘ୍ର ଉତ୍ତର ଦେବେ।"}


def _doc(db: Session, key: str) -> dict:
    r = db.get(M.KV, (NS, key)); return dict((r.value if r else None) or {})

def _items(db: Session, key: str) -> list: return list(_doc(db, key).get("items") or [])
def _autochat(db: Session, uid: str) -> set: return set(_doc(db, f"autochat:{uid}").get("convIds") or [])

def may_self_send(db: Session, owner: M.User, approval: str | None, conv_id: str | None) -> bool:
    """May a reply go out without the person's tap? Two locks, and a chat pick only ever NARROWS (vibeloop8 read, 12 Dec):
    the admin's "autoSend" value for the person's plan (off = never · basic = only in chats the person picked · advanced = as the person set), and
    the person's own approval mode (auto = everywhere · chat = only in chats they picked · approve/suggest = never). A comment has no chat: conv_id None."""
    from .rji_ai import entitlements, value_for
    tier, allowed = value_for(db, owner, "autoSend")
    if allowed != "off" and entitlements(db)["autoSend"][tier] == "basic": allowed = "basic"      # a number for one person says how often, never where
    if allowed == "off" or approval not in ("auto", "chat"): return False
    picked = bool(conv_id) and conv_id in _autochat(db, owner.id)
    if allowed == "basic" or approval == "chat": return picked
    return True

def _held(db: Session, key: str) -> tuple:
    """(locked row, a deep copy of its items): items changed in place would equal the loaded value and never be written; a copy is seen as new."""
    row = kv_lock(db, NS, key, {"items": []}); return row, copy.deepcopy(list((row.value or {}).get("items") or []))

# ---------------------------------------------------------------- rules
class RuleIn(BaseModel):
    id: str | None = Field(default=None, max_length=40); kind: Literal["dm", "comment", "lead", "ticket"] = "dm"; mode: Literal["suggest", "approve", "auto"] = "approve"
    when: Literal["always", "away", "keywords"] = "always"; keywords: list[str] = Field(default_factory=list, max_length=20)
    hours: dict | None = None; text: str = Field(default="", max_length=600); on: bool = True
    then: Literal["reply", "remind", "notify"] = "reply"; inMin: int = Field(default=60, ge=5, le=10080)
    toChat: bool = False      # comment rules only, features.rajiCommentToChat: the answer also goes to the commenter's chat with a link to the post (vibeloop10, 28 Dec)      # remind: a reminder to myself after inMin minutes; notify: one notice. Neither sends anything to anybody

def rules_of(db: Session, uid: str) -> list: return _items(db, f"rules:{uid}")

@router.get("/rji/rules")
def get_rules(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .rji_ai import gate
    g = gate(db, u, "automations", count=False, switches=False)
    return {"items": rules_of(db, u.id), "limit": g["value"], "runs": _items(db, f"runs:{u.id}")[::-1], "modes": ["suggest", "approve", "auto"], "note": "auto sends by itself only when your approval mode is also 'auto'; money, security and deletions always ask."}

@router.put("/rji/rules")
def put_rule(b: RuleIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .rji_ai import gate
    g = gate(db, u, "automations", count=False, switches=False)
    if b.when == "keywords" and not b.keywords: raise HTTPException(422, "Give at least one keyword")
    if b.kind == "lead" and b.then == "reply": raise HTTPException(422, "Replies to leads are set under Leads. A lead rule can remind you or tell you.")
    from .realtime import feature
    if b.kind == "ticket" and (b.then == "reply" or feature(db, u, "rajiTicketRules") is not True): raise HTTPException(422, "A refund-request rule can remind you or tell you." if b.then == "reply" else "Not available")
    if b.hours is not None and not (isinstance(b.hours, dict) and re.fullmatch(r"\d\d:\d\d", str(b.hours.get("from", ""))) and re.fullmatch(r"\d\d:\d\d", str(b.hours.get("to", "")))): raise HTTPException(422, "hours need from and to as HH:MM")
    row = kv_lock(db, NS, f"rules:{u.id}", {"items": []}); items = list((row.value or {}).get("items") or [])
    it = {**b.model_dump(), "id": b.id or M.nid("rule"), "at": M.now_ms(), "keywords": [k.strip().lower()[:40] for k in b.keywords if k.strip()][:20]}
    if b.id and any(x["id"] == b.id for x in items): items = [it if x["id"] == b.id else x for x in items]
    else:
        if isinstance(g["value"], int) and len(items) >= g["value"]: raise HTTPException(429, f"Your plan allows {g['value']} automation rules.")
        items.append(it)
    row.value = {"items": items}; audit(db, u.handle, "rji.rule", f"{it['id']} {it['kind']} {it['mode']}"); db.commit(); return it

@router.delete("/rji/rules/{rid}")
def delete_rule(rid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .rji_ai import on_for
    if not on_for(db, u): raise HTTPException(404, "Not available")
    row = kv_lock(db, NS, f"rules:{u.id}", {"items": []}); row.value = {"items": [x for x in ((row.value or {}).get("items") or []) if x["id"] != rid]}; db.commit(); return {"items": row.value["items"]}


# ---------------------------------------------------------------- deciding and drafting
@router.get("/rji/autochat")
def get_autochat(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The 1:1 chats the person picked. A pick alone sends nothing: it counts when their approval mode is "chat" (only these chats), or when the
    admin allows self-sending for their plan only in picked chats (entitlement autoSend = basic)."""
    from .rji_ai import on_for
    if not on_for(db, u): raise HTTPException(404, "Not available")
    return {"convIds": sorted(_autochat(db, u.id)), "chats": _picked(db, u), "note": "Picking a chat does not send by itself. RAJI sends in these chats only when your approval mode is 'Only chats I pick' (or Auto) and a rule is in Auto mode. Replies are labelled from RAJI."}

def _picked(db: Session, u: M.User) -> list[dict]:
    """The picked chats by the other person's name: nobody can read an id. A hidden or locked chat doesn't tell its name (RAJI never works there)."""
    out = []
    for cid in sorted(_autochat(db, u.id)):
        c = db.get(M.Conv, cid); them = next((m for m in (c.members or []) if m != u.id), None) if c and u.id in (c.members or []) else None; p = db.get(M.User, them) if them else None
        hidden = bool(p) and _private_chat(db, u.id, cid); out.append({"id": cid, "name": p.name if p and not hidden else None, "state": "gone" if not p else "hidden" if hidden else "open"})
    return out

class AutoChatIn(BaseModel): on: bool = True

@router.put("/rji/autochat/{conv_id}")
def put_autochat(conv_id: str, b: AutoChatIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .rji_ai import gate, on_for
    if b.on:
        gate(db, u, "autoReply", count=False)      # the feature must be on for this person; raises 404 otherwise
        c = db.get(M.Conv, conv_id)
        if not c or u.id not in (c.members or []): raise HTTPException(404, "Chat not found")
        if c.group or len(c.members or []) != 2: raise HTTPException(409, "Auto-send applies to 1:1 chats only")
    elif not on_for(db, u): raise HTTPException(404, "Not available")      # stopping always works: also with the switch off, a plan that ended or a chat that is gone
    row = kv_lock(db, NS, f"autochat:{u.id}", {"convIds": []})
    ids = set((row.value or {}).get("convIds") or [])
    ids.add(conv_id) if b.on else ids.discard(conv_id)
    row.value = {"convIds": sorted(ids)}
    audit(db, u.handle, "rji.autochat", f"{conv_id} {'on' if b.on else 'off'}"); db.commit()
    return {"convId": conv_id, "on": b.on, "convIds": sorted(ids)}

def _in_hours(h: dict | None, now: int) -> bool:
    if not h: return False
    t = dt.datetime.fromtimestamp(now / 1000, IST); hm = t.strftime("%H:%M"); days = h.get("days") or [0, 1, 2, 3, 4, 5, 6]
    if t.weekday() not in days: return False
    return h["from"] <= hm < h["to"] if h["from"] < h["to"] else (hm >= h["from"] or hm < h["to"])

def _matching(rules: list, kind: str, text: str, now: int) -> dict | None:
    low = (text or "").lower()
    for r in rules:
        if not r.get("on") or r.get("kind") != kind: continue
        if r["when"] == "always" or (r["when"] == "away" and not _in_hours(r.get("hours"), now)) or (r["when"] == "keywords" and any(k in low for k in r.get("keywords") or [])): return r
    return None

BASE["features"].setdefault("rjiBusinessFacts", False)      # owner 12 Dec: replies may use the owner's own public business page and product list
META["rjiBusinessFacts"] = ("rji", "vibeloop10", "medium", ["rji"])

BASE["features"].setdefault("rajiTicketRules", False)      # a rule that reminds or tells a shop owner when a buyer asks for a refund (vibeloop10, 22 Dec)
META["rajiTicketRules"] = ("rji", "vibeloop10", "low", ["rji"])

BASE["features"].setdefault("rajiCommentToChat", False)      # a comment that matches a keyword rule also gets a private answer with a link to the post in the commenter's chat (vibeloop10, 28 Dec)
META["rajiCommentToChat"] = ("rji", "vibeloop10", "medium", ["rji", "rjiSocial"])

def _chat_after_comment(db: Session, owner: M.User, rule: dict, p: M.Post, cm: M.Comment | None, text: str, lang: str | None) -> str | None:
    """After RAJI answered under a comment: the same answer, with a link to the post, in the commenter's chat, the way the big apps do it.
    Only when the rule asks for it (toChat) and the owner has features.rajiCommentToChat; never to the owner's own comment, never over a block,
    never past the commenter's "nobody can message me", once per post and person. A failure is logged and changes nothing: the comment reply stands."""
    try:
        from .realtime import feature
        if not rule.get("toChat") or feature(db, owner, "rajiCommentToChat") is not True or not cm or not cm.by or cm.by == owner.id: return None
        t = db.get(M.User, cm.by)
        if not t or t.suspended or db.get(M.KV, (NS, f"chatted:{owner.id}:{p.id}:{t.id}")) is not None: return None
        from .routes_chat import add_message, one_to_one_ok, open_dm, publish_msg
        from .public_site import site_base
        one_to_one_ok(db, owner, t.id)
        conv = open_dm(db, owner, t)
        if _private_chat(db, owner.id, conv.id): return None
        with db.begin_nested(): m = add_message(db, conv, owner, "text", f"{text}\n{site_base()}/p/{p.id}", meta={"auto": "rji", "lang": lang, "post": p.id})
        kv_put(db, NS, f"chatted:{owner.id}:{p.id}:{t.id}", {"at": M.now_ms()}); db.commit(); publish_msg(db, conv, m); return m.id
    except Exception:
        log.exception("rji comment-to-chat failed"); return None

def on_ticket(db: Session, o: M.Order, code: str) -> None:
    """A buyer asked for a refund on a shop owner's order: the owner's matching rule reminds or tells them. Nothing is sent to the buyer. The caller commits."""
    try:
        from .realtime import feature
        owner = db.get(M.User, o.creator_id) if o.creator_id else None
        if not owner or feature(db, owner, "rajiTicketRules") is not True: return
        from .rji_ai import on_for
        if not on_for(db, owner): return
        if (rule := _matching(rules_of(db, owner.id), "ticket", "", M.now_ms())) and rule.get("then") in ("remind", "notify"):
            who = db.get(M.User, o.user_id); run_note(db, owner, rule, code, who.handle if who else None)
    except Exception: log.exception("rji ticket rule %s", code)


def business_facts(db: Session, owner: M.User) -> str:
    """The owner's OWN public facts, for their own replies: live business page (about, opening hours, website) and active products with prices.
    Nothing private, nothing of anybody else's, nothing made up: an empty string when the switch is off or there is nothing public."""
    from .realtime import feature
    if feature(db, owner, "rjiBusinessFacts") is not True: return ""
    try:
        from . import models_ads as A
        from .business_page import visible
        out = []
        for adv in db.scalars(select(A.Advertiser).where(A.Advertiser.owner_id == owner.id).limit(3)):
            p = visible(db, adv, owner)
            if not p: continue
            out.append(f"Business: {adv.business_name}")
            if p.get("about"): out.append("About: " + p["about"][:300])
            if (adv.website or "").strip(): out.append("Website: " + adv.website.strip()[:120])
            h = p.get("hours")
            if h and any(h): out.append("Hours: " + ", ".join(f"{d} {x['open']}-{x['close']}" if x else f"{d} closed" for d, x in zip(("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"), h)))
        for pr in db.scalars(select(M.Product).where(M.Product.creator_id == owner.id, M.Product.active.is_(True), M.Product.demo.is_(False)).order_by(M.Product.at.desc()).limit(15)):
            stock = "" if pr.stock is None else (" (sold out)" if pr.stock <= 0 else "")
            out.append(f"Product: {pr.title[:80]}, {pr.currency} {pr.price / 100:g}{stock}")
        return " · ".join(out)[:2000]
    except Exception:
        log.exception("rji business facts failed"); return ""

def _private_chat(db: Session, owner_id: str, conv_id: str) -> bool:
    """A chat the person keeps hidden or locked: RAJI neither reads it nor copies a word of it into the inbox or a notice."""
    from .vault_privacy import in_vault
    c = db.get(M.Conv, conv_id); s = ((c.state or {}).get(owner_id) or {}) if c else {}
    return bool(s.get("vault") or s.get("locked")) or in_vault(db, owner_id, {"id": conv_id})

def _still_there(db: Session, msg_id: str | None) -> bool:
    """The message a note or a draft came from: False once it was unsent, or went with its chat. Older notes carry no id and stay."""
    if not msg_id: return True
    m = db.get(M.ChatMsg, msg_id); return bool(m and not m.deleted)

def draft_for(db: Session, owner: M.User, tier: str, rule: dict, heard: str, first: bool, alone: bool = False) -> tuple[str, str]:
    """alone: the text goes out without the person reading it first, so the model gets only their public business facts, never what they told
    RAJI to remember (a stranger could ask for it).
    (text, lang): the rule's template, or the model with the owner's memory as knowledge; the plain line when neither. Disclosure first the first time."""
    from .rji_ai import settings_of
    s = settings_of(db, owner); lang = detect(heard, base(s.get("lang"))) if s.get("autoDetect", True) else base(s.get("lang"))
    name = owner.handle or "the account owner"; text = (rule.get("text") or "").strip()
    if not text and heard:
        try:
            from . import rji_models
            from .rji_chat import memory_items
            own = "" if alone else " · ".join(x["text"] for x in memory_items(db, owner)[-20:])
            know = " · ".join(x for x in (own, business_facts(db, owner)) if x)
            steer = {"from": "system", "text": f"You answer messages on behalf of {name} as RAJI, an AI assistant. Reply in {lang}. Be short and polite. Use only this knowledge, never invent prices, times or promises: {know or 'none'}. If unsure, say {name} will reply."}
            ans = rji_models.generate(db, owner, tier, [steer, {"from": "user", "text": heard}], s.get("model") or "auto")
            if ans: text = ans["text"].strip()[:600]
        except Exception: log.exception("rji draft model failed")
    if not text: text = PLAIN.get(lang, PLAIN["en"]).format(name=name)
    from .raji_care import put_first
    text = put_first(db, heard, lang, text) or text      # who writes about hurting themselves, or being hurt, gets the care answer from RAJI too
    return ((disclosure(lang, name) + " ") if first else "") + text, lang

def _queue(db: Session, owner: M.User, item: dict) -> dict:
    row = kv_lock(db, NS, f"inbox:{owner.id}", {"items": []}); items = [x for x in ((row.value or {}).get("items") or []) if x.get("status") in ("waiting", "doing")][-(MAX_INBOX - 1):]
    it = {**item, "id": M.nid("rin"), "at": M.now_ms(), "status": "waiting"}; items.append(it); row.value = {"items": items}
    try: db.add(M.Notice(user_id=owner.id, kind="rji", title="RAJI drafted a reply", body=item["draft"][:200], route="RjiInbox", params={"id": it["id"]}, module="chat"))
    except Exception: pass
    return it

def _ready(db: Session, owner: M.User, fid: str) -> dict | None:
    """The gate without raising: None when RAJI may not act for this person on this feature right now."""
    from .rji_ai import gate
    try: return gate(db, owner, fid, count=False)
    except HTTPException: return None

def _enqueue(db: Session, owner_id: str, item: dict) -> None:
    """The hooks only write a small note; the work (model, send) is done by the rji loop (drain_pending), never in the sender's request (vibeloop8 MED)."""
    row, items = _held(db, f"pending:{owner_id}"); items.append({**item, "at": M.now_ms()}); row.value = {"items": items[-MAX_INBOX:]}

def after_message(db: Session, c: M.Conv, m: M.ChatMsg, sender: M.User) -> None:
    """A 1:1 chat message arrived for somebody with RAJI: note it for the loop. Business away/greeting (biz_tools) ran before and wins. Never raises."""
    try:
        if c.group or len(c.members or []) != 2 or (m.meta or {}).get("auto") or m.send_at or not m.text or m.kind != "text" or m.enc or m.expires_at: return None      # view-once and disappearing messages are never copied
        owner_id = next(i for i in c.members if i != sender.id)
        from .realtime import feature
        owner = db.get(M.User, owner_id)
        if not owner or owner.suspended or feature(db, owner, "rji") is not True or feature(db, owner, "rjiMessaging") is not True: return None
        if _private_chat(db, owner_id, c.id): return None
        from .more_chat import raji_out
        if raji_out(c): return None      # "keep this chat private"
        if not _matching(rules_of(db, owner_id), "dm", m.text, M.now_ms()): return None
        _enqueue(db, owner_id, {"kind": "dm", "convId": c.id, "msgId": m.id, "senderId": sender.id, "from": sender.handle, "heard": m.text[:300]}); db.commit()
    except Exception: db.rollback(); log.exception("rji auto reply note failed")

def after_comment(db: Session, p: M.Post, cm: M.Comment, by: M.User) -> None:
    """A comment landed on a post whose author has RAJI: note it for the loop. Never raises."""
    try:
        if cm.by == p.author_id or cm.held or not cm.text: return None
        from .realtime import feature
        owner = db.get(M.User, p.author_id)
        if not owner or owner.suspended or feature(db, owner, "rji") is not True or feature(db, owner, "rjiSocial") is not True: return None
        from .v2common import blocked_between
        if blocked_between(db, owner.id, by.id): return None
        if not _matching(rules_of(db, owner.id), "comment", cm.text, M.now_ms()): return None
        _enqueue(db, owner.id, {"kind": "comment", "postId": p.id, "commentId": cm.id, "senderId": by.id, "from": by.handle, "heard": cm.text[:300]}); db.commit()
    except Exception: db.rollback(); log.exception("rji comment note failed")

def _ran(db: Session, owner: M.User, rule: dict, where: str, who: str | None, did: str) -> None:
    """The person's own list of what their rules did: which rule, when, whose message and the result. Never the words of the message."""
    row, items = _held(db, f"runs:{owner.id}"); items.append({"rule": rule["id"], "kind": rule["kind"], "where": where, "from": who, "did": did, "at": M.now_ms()}); row.value = {"items": items[-50:]}

def run_note(db: Session, owner: M.User, rule: dict, where: str, who: str | None) -> bool:
    """A rule that reminds or tells the person instead of replying. Once an hour for the same rule and the same chat, post or form, so a busy chat is one notice."""
    now = M.now_ms(); kind = {"dm": "message", "comment": "comment", "lead": "lead", "ticket": "refund request"}[rule["kind"]]; by = f"@{who}" if who else "someone"
    if any(x["rule"] == rule["id"] and x["where"] == where and now - x["at"] < 3_600_000 for x in _items(db, f"runs:{owner.id}")): return False
    text = (rule.get("text") or "").strip()[:200] or (f"Reply to the {kind} from {by}" if rule["then"] == "remind" else f"New {kind} from {by}")
    if rule["then"] == "remind":
        g = _ready(db, owner, "scheduling"); waiting = [x for x in _items(db, f"tasks:{owner.id}") if x.get("status") == "waiting"]
        if not g or (isinstance(g["value"], int) and len(waiting) >= g["value"]): _ran(db, owner, rule, where, who, "full"); return False
        plan(db, owner, "remind", now + int(rule.get("inMin") or 60) * 60_000, {"text": text}); _ran(db, owner, rule, where, who, "reminder"); return True
    db.add(M.Notice(user_id=owner.id, kind="rji", title="RAJI: your rule matched", body=text, route="RjiRules", params={"id": rule["id"]})); _ran(db, owner, rule, where, who, "notice"); return True

def _work_one(db: Session, owner: M.User, n: dict) -> None:
    """One pending note: the rule again (it may have changed), the draft, then auto-send or the inbox. Raises on a real fault; the caller logs and drops it."""
    if n["kind"] == "call":
        from .rji_phone import work_call; work_call(db, owner, n); return
    now = M.now_ms(); ok = _may_act(db, owner, n, now)
    if not ok: return
    g, rule, place, cm = ok
    if rule.get("then", "reply") != "reply": run_note(db, owner, rule, place.id, n.get("from")); return
    dm = n["kind"] == "dm"; X = M.ChatMsg
    if dm:
        last = db.scalar(select(X.at).where(X.conv_id == place.id, X.sender == owner.id, X.meta["auto"].as_string() == "rji").order_by(X.at.desc()).limit(1))
        if last and now - last < 3_600_000: return      # once an hour per chat
        first = last is None
    else: first = db.get(M.KV, (NS, f"commented:{owner.id}:{place.id}")) is None      # a marker, not the text: the disclosure goes out once per post
    from .raji_care import level
    alone = _alone(db, owner, g, rule, place, dm) and (dm or not level(n["heard"])); uid = owner.id      # under a post such words are never answered in public by themselves
    text, lang = draft_for(db, owner, g["tier"], rule, n["heard"], first, alone)
    # Writing can take seconds. Everything is asked again, from fresh rows, before a word goes out or is kept (vibeloop8, 16 Dec).
    db.commit(); db.expire_all(); owner = db.get(M.User, uid, populate_existing=True)
    if not owner or owner.suspended: return
    ok = _may_act(db, owner, n, M.now_ms())
    if not ok or ok[1] != rule: return      # taken back, or the rule was changed or deleted: nothing goes out
    g, rule, place, cm = ok; alone = alone and _alone(db, owner, g, rule, place, dm)      # back to "ask first" meanwhile: it waits in the inbox
    if alone and dm:
        from .routes_chat import add_message, publish_msg
        with db.begin_nested(): r = add_message(db, place, owner, "text", text, meta={"auto": "rji", "lang": lang})
        audit(db, owner.handle, "rji.act", f"autoReply dm {place.id} risk=medium tier={g['tier']}"); _ran(db, owner, rule, place.id, n.get("from"), "sent"); db.commit(); publish_msg(db, place, r); return
    if alone:
        _comment_as(db, owner, place, cm, text); audit(db, owner.handle, "rji.act", f"comments {place.id} risk=medium tier={g['tier']}"); _ran(db, owner, rule, place.id, n.get("from"), "sent"); db.commit()
        _chat_after_comment(db, owner, rule, place, cm, text, lang); return
    where = {"kind": "dm", "convId": place.id, "msgId": n.get("msgId")} if dm else {"kind": "comment", "postId": place.id, "commentId": cm.id}
    _queue(db, owner, {**where, "from": n.get("from"), "heard": n["heard"], "draft": text, "lang": lang, "mode": rule["mode"], "ruleId": rule.get("id")}); _ran(db, owner, rule, place.id, n.get("from"), "draft")

def _alone(db: Session, owner: M.User, g: dict, rule: dict, place, dm: bool) -> bool:
    """May it go out without a tap? A reply accepts a message request: only the person's own tap may do that, so a stranger's message waits in the inbox."""
    if rule["mode"] != "auto" or not may_self_send(db, owner, g.get("approval"), place.id if dm else None): return False
    return not dm or not ((place.state or {}).get(owner.id) or {}).get("request")

def _may_act(db: Session, owner: M.User, n: dict, now: int) -> tuple | None:
    """Every question before RAJI answers for somebody: the stops, the switches, the rule, the block, and that the message is still there.
    Asked before the model writes and again before anything goes out. (gate, rule, chat or post, comment) or None."""
    from .ai_stop import stopped
    if stopped(db): return None
    g = _ready(db, owner, "autoReply" if n["kind"] == "dm" else "comments")
    if not g: return None
    rule = _matching(rules_of(db, owner.id), n["kind"], n.get("heard") or "", now)
    from .v2common import blocked_between
    if not rule or (n.get("senderId") and blocked_between(db, owner.id, n["senderId"])): return None
    if n["kind"] == "dm":
        from .more_chat import raji_out
        c = db.get(M.Conv, n["convId"], populate_existing=True)
        if not c or owner.id not in (c.members or []) or raji_out(c) or _private_chat(db, owner.id, c.id) or not _still_there(db, n.get("msgId")): return None
        return g, rule, c, None
    p = db.get(M.Post, n["postId"], populate_existing=True); cm = db.get(M.Comment, n["commentId"], populate_existing=True)
    return (g, rule, p, cm) if p and cm and not cm.held and p.author_id == owner.id else None

def _comment_as(db: Session, owner: M.User, p: M.Post, under: M.Comment | None, text: str) -> M.Comment:
    """A comment by the person, the way the comment route stores one: the safety words look and the notices go out too (vibeloop8 LOW)."""
    r = M.Comment(post_id=p.id, by=owner.id, text=text[:1000], reply_to=under.id if under else None); db.add(r); db.flush()
    from . import safety_words; safety_words.comment(db, owner, p, r)
    try:
        from .social_notify import comment as _notify; _notify(db, owner, p, r)
    except Exception: log.exception("rji comment notify failed")
    kv_put(db, NS, f"commented:{owner.id}:{p.id}", {"at": M.now_ms()}); return r

def drain_pending(db: Session) -> int:
    """From the rji loop: every pending note of every person, each list locked while it is worked; a note that fails is logged and dropped (the message itself is untouched)."""
    done = 0
    from .ai_stop import stopped
    if stopped(db): return 0
    for key in list(db.scalars(select(M.KV.key).where(M.KV.ns == NS, M.KV.key.like("pending:%")))):
        uid = key.split(":", 1)[1]
        try:
            row, items = _held(db, key); owner = db.get(M.User, uid)
            row.value = {"items": []}; db.commit()      # taken: another process will not work the same notes
            if not owner or owner.suspended: continue
            for n in items:
                try: _work_one(db, owner, n); done += 1
                except Exception: db.rollback(); log.exception("rji pending note for %s failed", uid)
            db.commit()
        except Exception: db.rollback(); log.exception("rji pending for %s failed", uid)
    return done


# ---------------------------------------------------------------- the inbox
@router.get("/rji/inbox")
def inbox(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .rji_ai import on_for
    if not on_for(db, u): raise HTTPException(404, "Not available")
    from . import raji_yes as Y
    bound = Y.on(db, u)
    if bound: Y.close_ended(db, u); db.commit()
    items = _items(db, f"inbox:{u.id}"); keep = [x for x in items if _may_stay(db, u, x)]
    if len(keep) != len(items):      # unsent, or the chat was hidden since: the copy of its words goes too
        row, items = _held(db, f"inbox:{u.id}"); items = [x for x in items if _may_stay(db, u, x)]; row.value = {"items": items}; db.commit()
    if bound:
        h = Y.hours_for(db, u.id)
        return {"items": [Y.dress(x, h) for x in items if x.get("status") in ("waiting", "doing")], "sentToday": sum(1 for x in items if x.get("status") == "sent"), "bound": True}
    items = [x for x in items if x.get("kind") != "ask"]
    return {"items": [x for x in items if x.get("status") == "waiting"], "sentToday": sum(1 for x in items if x.get("status") == "sent")}

class EditIn(BaseModel): draft: str = Field(min_length=1, max_length=1000)

def _may_stay(db: Session, u: M.User, x: dict) -> bool:
    return x.get("kind") != "dm" or x.get("status") == "sent" or (_still_there(db, x.get("msgId")) and not _private_chat(db, u.id, x.get("convId") or ""))

def _take(db: Session, u: M.User, iid: str):
    row, items = _held(db, f"inbox:{u.id}")
    it = next((x for x in items if x["id"] == iid), None)
    if not it or it.get("status") != "waiting" or not _may_stay(db, u, it): raise HTTPException(404, "Not in your inbox")
    return row, items, it

@router.put("/rji/inbox/{iid}")
def edit(iid: str, b: EditIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .rji_ai import on_for
    if not on_for(db, u): raise HTTPException(404, "Not available")
    from . import raji_yes as Y
    row, items, it = _take(db, u, iid); bound = Y.on(db, u)
    if it["kind"] == "ask":
        k = Y.KINDS.get(it.get("does") or "")
        if not bound or not k or not k.edit: raise HTTPException(409, "These words can't be changed here")
        it["payload"] = k.edit(db, u, it["payload"], b.draft); it.update(Y._look(db, u, k, it["payload"]))
    else: it["draft"] = b.draft
    row.value = {"items": items}; db.commit(); return Y.dress(it, Y.hours_for(db, u.id)) if bound else it

class SendIn(BaseModel): fp: str | None = Field(default=None, max_length=40)      # the mark of what the person saw (raji_yes)

@router.post("/rji/inbox/{iid}/send")
def send(iid: str, b: SendIn | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The person's tap: the draft goes out as their message or comment, labelled as RAJI's, through the ordinary paths and their checks."""
    from .rji_ai import gate
    from . import raji_yes as Y
    if next((x for x in _items(db, f"inbox:{u.id}") if x["id"] == iid), {}).get("kind") == "ask": return Y.do(db, u, iid, b.fp if b else None)
    g = gate(db, u, "autoReply" if _items(db, f"inbox:{u.id}") and next((x for x in _items(db, f"inbox:{u.id}") if x["id"] == iid), {}).get("kind") in ("dm", "lead") else "comments")
    row, items, it = _take(db, u, iid); seen = Y.check(db, u, it, b.fp if b else None) if Y.on(db, u) else None
    if seen: Y.receipt(db, u.id, seen, "done")      # saved together with the message: both or neither
    if it["kind"] == "dm":
        from .routes_chat import add_message, get_conv, publish_msg
        c = get_conv(db, it["convId"], u)
        with db.begin_nested(): r = add_message(db, c, u, "text", it["draft"], meta={"auto": "rji", "lang": it.get("lang"), "approved": True})
        it["status"], it["sentId"] = "sent", r.id; row.value = {"items": items}; db.commit(); publish_msg(db, c, r)
    elif it["kind"] == "lead":      # rji_leads: the first message to somebody who answered the owner's lead form
        from .rji_leads import send_lead
        it["convId"] = send_lead(db, u, it); it["status"] = "sent"; row.value = {"items": items}; db.commit()
    else:
        p = db.get(M.Post, it["postId"])
        if not p or p.author_id != u.id: raise HTTPException(404, "Post not found")
        cm = db.get(M.Comment, it["commentId"]) if it.get("commentId") else None
        r = _comment_as(db, u, p, cm, it["draft"])
        it["status"], it["sentId"] = "sent", r.id; row.value = {"items": items}; db.commit()
        rule = next((x for x in rules_of(db, u.id) if x.get("id") == it.get("ruleId")), None) or next((x for x in rules_of(db, u.id) if x.get("kind") == "comment" and x.get("toChat")), None)
        if rule: it["chatId"] = _chat_after_comment(db, u, rule, p, cm, it["draft"], it.get("lang")); row.value = {"items": items}; db.commit()
    audit(db, u.handle, "rji.inbox.send", f"{it['kind']} {it['id']} tier={g['tier']}"); return it

@router.delete("/rji/inbox/{iid}")
def drop(iid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .rji_ai import on_for
    if not on_for(db, u): raise HTTPException(404, "Not available")
    from . import raji_yes as Y
    row, items = _held(db, f"inbox:{u.id}"); it = next((x for x in items if x["id"] == iid and x.get("status") == "doing"), None)
    if it and Y.dress(it, 1)["status"] == "unsure":      # the server stopped in the middle: the person has looked for themselves
        it["status"] = "dropped"; Y.receipt(db, u.id, it, "unsure"); row.value = {"items": items}; db.commit(); return {"ok": True}
    row, items, it = _take(db, u, iid); it["status"] = "dropped"; row.value = {"items": items}; db.commit(); return {"ok": True}


# ---------------------------------------------------------------- tasks
NO_TIME = "Say when, like 'at 6 pm', 'tomorrow' or 'in 2 hours'"
OPEN_TASK = ("waiting", "paused", "held")

def parse_when(text: str, now: int, soft: bool = False) -> int | None:
    """A time from plain words, India time: 'at 3 pm', 'at 15:30', 'tomorrow', 'in 2 hours', 'kal subah 9 baje' (raji_said.moment). None when there is none. soft: the words answer "when?", so 'friday' alone is enough."""
    try: m = raji_said.moment(text, now, soft)
    except raji_said.HourlyRepeat: return None
    return m.due if m else None

def when_of(db: Session, text: str, when: str | None, now: int, need: bool = True) -> raji_said.Moment | None:
    """The time a person gave for a reminder or a task, or a 422 with one sentence that says what is missing. RAJI repeats by the day or the week, never by the hour, and says so. need=False: no time is fine (None)."""
    try: m = raji_said.time_of(text, when, now)
    except raji_said.HourlyRepeat:
        from .rji_languages import answers_in
        raise HTTPException(422, raji_said.say("hourly", answers_in(db, detect(f"{when or ''} {text}"))))
    if not m and need: raise HTTPException(422, NO_TIME)
    return m

def plan(db: Session, owner: M.User, action: str, due_at: int, payload: dict, trigger: str = "at", approval: str = "auto", more: dict | None = None) -> dict:
    row = kv_lock(db, NS, f"tasks:{owner.id}", {"items": []}); old = (row.value or {}).get("items") or []
    items = [*[x for x in old if x.get("status") not in OPEN_TASK][-20:], *[x for x in old if x.get("status") in OPEN_TASK][-(MAX_TASKS - 21):]]      # the last finished ones stay: the person sees what ran
    it = {"id": M.nid("task"), "owner": owner.id, "trigger": trigger, "conditions": {}, "action": action, "payload": payload, "permission": "granted", "approval": approval, "dueAt": due_at, "tz": "Asia/Kolkata",
          "status": "waiting", "tries": 0, "result": None, "error": None, "at": M.now_ms(), **(more or {})}
    items.append(it); row.value = {"items": items}; return it

def plan_reminder(db: Session, owner: M.User, reminder: dict) -> dict | None:
    """From rji_chat: a reminder with a time becomes a task that notifies then, and again when it repeats. None: it has no time and stays a note."""
    return plan(db, owner, "remind", reminder["dueAt"], {"text": reminder["text"], "reminderId": reminder["id"]}, reminder.get("trigger") or "at") if reminder.get("dueAt") else None

def forget_reminder(db: Session, uid: str, rid: str) -> int:
    """A reminder is taken away or gets a new time: what was planned for it doesn't ring any more. What already rang stays in the list of tasks."""
    row, items = _held(db, f"tasks:{uid}"); keep = [x for x in items if (x.get("payload") or {}).get("reminderId") != rid or x.get("status") not in OPEN_TASK]
    if len(keep) != len(items): row.value = {"items": keep}
    return len(items) - len(keep)

class TaskIn(BaseModel):
    action: Literal["remind", "summary", "adsAlert"]; when: str = Field(min_length=1, max_length=80); text: str = Field(default="", max_length=300); trigger: Literal["at", "daily", "weekly"] = "at"
    priority: Literal["low", "normal", "high"] | None = None; deadline: str | None = Field(default=None, max_length=80); untilDays: int | None = Field(default=None, ge=0, le=365)      # raji_tasks (rjiTaskList)

@router.get("/rji/tasks")
def tasks(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .rji_ai import gate
    g = gate(db, u, "scheduling", count=False, switches=False)
    from . import raji_tasks as RT
    return {"items": _items(db, f"tasks:{u.id}"), "limit": g["value"], **(RT.extra_of(db, u) if RT.list_on(db, u) else {})}

@router.post("/rji/tasks")
def add_task(b: TaskIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .rji_ai import gate, settings_of
    g = gate(db, u, "scheduling", count=False); now = M.now_ms()
    if b.action == "summary" and not settings_of(db, u)["switches"].get("notifications", True):
        from .ai_stop import switch_off
        raise switch_off("notifications", "Summing up your notifications is off in your RAJI settings")
    m = when_of(db, b.text, b.when, now); trigger = m.trigger if b.trigger == "at" else b.trigger      # "every day at 9" said in the words counts too
    open_ = [x for x in _items(db, f"tasks:{u.id}") if x.get("status") in ("waiting", "held")]
    if isinstance(g["value"], int) and len(open_) >= g["value"]: raise HTTPException(429, f"Your plan keeps {g['value']} scheduled items.")
    from . import raji_tasks as RT
    more = RT.extras(RT.More(priority=b.priority, deadline=b.deadline, untilDays=b.untilDays), now) if RT.list_on(db, u) else {}
    it = plan(db, u, b.action, m.due, {"text": b.text}, trigger, g.get("approval", "approve"), more); audit(db, u.handle, "rji.task", f"{it['id']} {b.action} {trigger}"); db.commit(); return it

@router.delete("/rji/tasks/{tid}")
def drop_task(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .rji_ai import on_for
    if not on_for(db, u): raise HTTPException(404, "Not available")
    key = f"tasks:{u.id}"; rid = lambda x: (x.get("payload") or {}).get("reminderId")  # noqa: E731
    mine = next((rid(x) for x in _items(db, key) if x["id"] == tid), None)      # looked at without a lock: the reminders row is always locked before the tasks row
    told = kv_lock(db, NS, f"reminders:{u.id}", {"items": []}) if mine else None
    row, items = _held(db, key); items = [x for x in items if x["id"] != tid]; row.value = {"items": items}
    if told and not any(rid(x) == mine and x.get("status") in OPEN_TASK for x in items):      # nothing is planned for that reminder any more: it goes too
        told.value = {**(told.value or {}), "items": [x for x in (told.value or {}).get("items") or [] if x["id"] != mine]}
    db.commit(); return {"ok": True}

def pause_all(db: Session, uid: str, on: bool) -> int:
    """From /rji/pause: waiting tasks are held, and come back when the pause ends."""
    row, items = _held(db, f"tasks:{uid}"); n = 0
    for x in items:
        if on and x.get("status") == "waiting": x["status"] = "paused"; n += 1
        elif not on and x.get("status") == "paused": x["status"] = "waiting"; n += 1
    row.value = {"items": items}; return n

def _run_one(db: Session, owner: M.User, t: dict) -> str:
    if t["action"] == "remind":
        db.add(M.Notice(user_id=owner.id, kind="rji", title="Reminder from RAJI", body=(t["payload"].get("text") or "")[:200], route="RjiTasks", params={"id": t["id"]})); return "notified"
    if t["action"] == "summary":
        from .rji_ai import settings_of
        if not settings_of(db, owner)["switches"].get("notifications", True): return "off in your RAJI settings"
        n = db.scalar(select(M.Notice.id).where(M.Notice.user_id == owner.id, M.Notice.read == False).limit(1))  # noqa: E712
        unread = db.scalar(select(__import__("sqlalchemy").func.count()).select_from(M.Notice).where(M.Notice.user_id == owner.id, M.Notice.read == False)) if n else 0  # noqa: E712
        waiting = len([x for x in _items(db, f"inbox:{owner.id}") if x.get("status") == "waiting"])
        db.add(M.Notice(user_id=owner.id, kind="rji", title="Your RAJI summary", body=f"{unread} unread notifications · {waiting} replies waiting for your OK.", route="RjiAi")); return f"{unread} unread, {waiting} waiting"
    if t["action"] == "adsAlert":
        from .rji_content import ads_alert; return ads_alert(db, owner)
    raise ValueError(f"unknown action {t['action']}")

def run_due(db: Session, now: int | None = None) -> int:
    """Every waiting task whose time has come, for every person: one Notice each; daily/weekly ones are planned again. Each person's list is locked while it runs."""
    now = now or M.now_ms(); done = 0
    from .ai_stop import stopped
    if stopped(db): return 0
    from .realtime import feature
    from .rji_ai import settings_of
    for key in list(db.scalars(select(M.KV.key).where(M.KV.ns == NS, M.KV.key.like("tasks:%")))):
        uid = key.split(":", 1)[1]; owner = db.get(M.User, uid)
        if not owner or owner.suspended or not feature(db, owner, "rji") or not feature(db, owner, "rjiScheduling"): continue
        if not settings_of(db, owner)["switches"]["scheduling"]: continue      # planning is off for this person: their tasks wait, none is lost
        try:
            from . import raji_tasks as RT
            full = RT.list_on(db, owner); quiet = RT.quiet_end(RT.quiet_of(db, uid), now) if full else None
            row, items = _held(db, key); changed = False
            for t in items[:]:
                if t.get("status") != "waiting" or int(t.get("dueAt") or 0) > now: continue
                changed = True
                if full and RT.before(t, now, quiet): continue
                try:
                    with db.begin_nested(): t["result"] = _run_one(db, owner, t)
                    t["status"], t["error"] = "done", None; done += 1
                    if t["trigger"] in ("daily", "weekly"):      # the next time after now, never a catch-up flood
                        step = 86_400_000 if t["trigger"] == "daily" else 7 * 86_400_000; nxt = int(t.get("plannedAt") or t["dueAt"]) + step      # from the planned time, so quiet hours or a retry do not move every next one
                        while nxt <= now: nxt += step
                        if not t.get("until") or nxt <= t["until"]: items.append({**{k: v for k, v in t.items() if k != "plannedAt"}, "id": M.nid("task"), "status": "waiting", "tries": 0, "result": None, "dueAt": nxt, "at": now})
                except Exception as e:
                    t["tries"] = int(t.get("tries") or 0) + 1; t["error"] = type(e).__name__
                    if t["tries"] >= RETRIES: t["status"] = "failed"
                    else: t.setdefault("plannedAt", t["dueAt"]); t["dueAt"] = now + 60_000 * t["tries"]
            if changed: row.value = {"items": items[-MAX_TASKS:]}
            db.commit()
        except Exception: db.rollback(); log.exception("rji tasks for %s failed", uid)
    return done

def loop(stop: threading.Event, every_sec: int = 15):
    """Every 15 s: pending reply notes first (people are waiting), then due tasks (a minute's grain is enough for them)."""
    n = 0
    while not stop.wait(every_sec):
        try:
            with SessionLocal() as db:
                drain_pending(db); n += 1
                if n % 4 == 0: run_due(db)
                if n % 4 == 0:
                    from .raji_tasks import run_watches; run_watches(db)      # each minute: what people asked RAJI to wait for
                if n % 4 == 0:
                    from .rji_leads import run_leads; run_leads(db)      # each minute: drafts only, for people who switched lead replies on
                from .rji_studio import run_studio; run_studio(db)
                if n % 240 == 0:
                    from .raji_trust import read_pages; read_pages(db)      # hourly: the admin's pages of other websites, each once a day
                    from .rji_chat import forget_old; forget_old(db)      # hourly: memories past the person's own limit are deleted
                    from .rji_outreach import run_auto; run_auto(db)      # hourly: drafts only, for people who asked
        except Exception: log.exception("rji loop")


# ---------------------------------------------------------------- integrations
ADMIN_DEFAULT = {p: {"available": p.startswith("vibeloop"), "configured": p.startswith("vibeloop"), "note": "" if p.startswith("vibeloop") else "No provider is configured. Nothing is sent or read until the owner approves a provider and its keys."} for p in PROVIDERS}

def admin_integrations(db: Session) -> dict:
    r = db.get(M.KV, (NS, "integrations")); v = (r.value if r else None) or {}
    return {p: {**ADMIN_DEFAULT[p], **(v.get(p) or {})} for p in PROVIDERS}

@router.get("/rji/integrations")
def integrations(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .rji_ai import gate
    g = gate(db, u, "integrations", count=False, switches=False); mine = _doc(db, f"integrations:{u.id}"); adm = admin_integrations(db); out = []
    for p, name in PROVIDERS.items():
        a = adm[p]; m = mine.get(p) or {}
        status = "unavailable" if not (a["available"] and a["configured"]) else ("connected" if m.get("on", p.startswith("vibeloop")) else "off")
        out.append({"id": p, "name": name, "status": status, "features": ["read", "reply", "draft"] if p.startswith("vibeloop") else [], "permissions": ["messages you receive"] if p == "vibeloop_dm" else ["comments on your posts"] if p == "vibeloop_comments" else [],
                    "lastSync": m.get("at"), "error": None if status != "unavailable" else (a.get("note") or "Not available"), "canDisconnect": status == "connected"})
    return {"items": out, "limit": g["value"]}

class ConnIn(BaseModel): on: bool

@router.put("/rji/integrations/{pid}")
def connect(pid: str, b: ConnIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .rji_ai import gate
    if pid not in PROVIDERS: raise HTTPException(404, "Unknown integration")
    gate(db, u, "integrations", count=False); a = admin_integrations(db)[pid]
    if b.on and not (a["available"] and a["configured"]): raise HTTPException(409, a.get("note") or "This integration is not available yet")
    row = kv_lock(db, NS, f"integrations:{u.id}", {}); v = dict(row.value or {}); v[pid] = {"on": b.on, "at": M.now_ms()}; row.value = v
    audit(db, u.handle, "rji.integration", f"{pid} {'on' if b.on else 'off'}"); db.commit(); return {"id": pid, "status": "connected" if b.on else "off"}

class AdminIntIn(BaseModel): available: bool | None = None; note: str | None = Field(default=None, max_length=300)

@router.get("/admin/rji/integrations")
def admin_get(db: Session = Depends(get_db), _=Depends(perm("config"))):
    return {"items": [{"id": p, "name": PROVIDERS[p], **v} for p, v in admin_integrations(db).items()],
            "note": "Outside providers stay unavailable until the owner approves one and it is wired in code with its keys on the server. This page cannot set keys or mark one configured; LoopVib's own rows cannot be turned off."}

@router.put("/admin/rji/integrations/{pid}")
def admin_put(pid: str, b: AdminIntIn, db: Session = Depends(get_db), staff=Depends(perm("config"))):
    if pid not in PROVIDERS: raise HTTPException(404, "Unknown integration")
    if pid.startswith("vibeloop") and b.available is False: raise HTTPException(409, "LoopVib's own messages and comments stay available; turn the rjiMessaging or rjiSocial switch off instead")
    row = kv_lock(db, NS, "integrations", {}); v = dict(row.value or {}); cur = {**ADMIN_DEFAULT[pid], **(v.get(pid) or {})}
    if b.available is not None: cur["available"] = b.available
    if b.note is not None: cur["note"] = b.note
    v[pid] = cur; row.value = v; audit(db, staff.handle, "rji.integrations", f"{pid} available={cur['available']}"); db.commit(); return admin_get(db)

def erase(db: Session, uid: str) -> None:
    """Rules, inbox, tasks and connections are per-user keys (BY_PERSON 'rji' takes them). Nothing else to do here."""
    return None
