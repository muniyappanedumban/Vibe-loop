"""RAJI Shield (R192, owner 12 Dec): scam, phishing and threat checks on what people receive, with alerts for the person and, at the danger level,
for the admin. Switch features.rjiShield OFF (needs rji). The person's own switch "shield" is on by default and can be turned off.

HONEST LIMITS. Rules, not a model: word and link patterns common in Indian scams (OTP, UPI, KYC, lottery, job fees, "send your Aadhaar"). The server
reads only what it already stores: public posts and comments, and Hush messages that are not end-to-end encrypted. Encrypted chats and call audio
are never read (screen 63 rule). A document cannot be proved real or fake here; RAJI Shield says what a request for a document looks like and what
to do, and never claims to have verified one. Location: a flag carries only the sender's State as the app already knows it (profile), for admin
counts by State; no phone-number tracking exists and none is built (owner's words noted; DPDP consent rule).

HOOKS  after_message(db, c, m, sender) from routes_chat (after the RAJI reply note); after_comment(db, p, cm, by) from the comment route;
       after_post(db, p, u) from create_post. Never raise. caution|warning → KV ("rji","shield:<uid>") + a Notice for the receiver (warning+);
       danger → also an open alert in safety_rules.NS_ALERT (type "rji_scam", by "rji") so the Safety desk (admin page safetydesk) sees it.
CHECK  POST /rji/shield/check {text, kind: message|payment|document|link|contact}: the verdict and a safe reply in the person's language.
CALLER GET /rji/shield/caller/{uid}: before accepting a call or a new contact: friend?, account age, verified phone, open reports, same State;
       the call invite (calls._invite) carries the same summary as "shield" when the callee's switch is on.
ADMIN  GET /admin/rji/shield/overview: last 7 days by level, category and State, aggregated (no single person; the alert itself is in the Safety desk);
       GET/PUT /admin/rji/shield: adminAlertLevel, notifyUsers, extra keywords, and the "Take me there" links to the existing admin pages."""
import logging, re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .kvutil import kv_lock
from .perms import perm
from .rji_lang import base, detect
from .security import audit, current_user

log = logging.getLogger("vibeloop.rji")
router = APIRouter(tags=["rji-shield"])
NS = "rji"
LEVELS = ("none", "caution", "warning", "danger")
URL_RE = re.compile(r"https?://[^\s<>\"']{4,300}", re.I)
PATTERNS = {
    "otp":        (3, re.compile(r"\b(otp|one time password|verification code|cvv|pin number|atm pin|card number)\b.*\b(send|share|tell|bhejo|batao|dena|do)\b|\b(send|share|bhejo|batao)\b.*\b(otp|cvv|pin)\b", re.I | re.S)),
    "payment":    (2, re.compile(r"\b(pay (?:now|first|advance|a )?(?:fee|charges?)|processing fee|registration fee|security deposit|advance payment|refund (?:fee|charge)|gst (?:fee|charge)|pay ?tm|phonepe|gpay|google pay|upi (?:id|pin)|qr code to pay|scan (?:and|&) pay)\b", re.I)),
    "lottery":    (3, re.compile(r"\b(lottery|lucky draw|you (?:have )?won|prize money|jackpot|kbc|crore ka inaam|lakh ka inaam|claim your (?:prize|reward))\b", re.I)),
    "kyc":        (3, re.compile(r"\b(kyc (?:update|expire|pending|block)|account (?:will be )?(?:blocked|suspended|closed) (?:today|within|in 24)|sim (?:will be )?blocked|pan (?:card )?(?:update|link)|aadhaar (?:update|link|verify))\b", re.I)),
    "document":   (2, re.compile(r"\b(send|share|upload|photo of|bhejo|bhej do|dalo)\b.{0,40}\b(aadhaar|aadhar|pan card|passport|voter id|driving licen[cs]e|bank statement|passbook|cheque|salary slip|selfie with (?:card|id))\b"
                                 r"|\b(aadhaar|aadhar|pan card|passport|voter id|passbook|bank statement)\b.{0,40}\b(bhejo|bhej do|send|share|upload|dalo|photo)\b", re.I | re.S)),
    "job":        (2, re.compile(r"\b(work from home|part[- ]time job|(?:pay|deposit|fee).{0,30}(?:for|before) (?:the |your )?(?:job|joining|interview|offer letter)|(?:job|offer letter|joining).{0,40}(?:registration|training|uniform|laptop|security) (?:fee|charge|deposit)|earn (?:₹|rs\.?|rupees)? ?\d[\d,]* (?:daily|per day|a day|weekly)|typing job|like and earn|youtube like task|telegram task|investment (?:plan|scheme) (?:double|guaranteed))\b", re.I)),
    "impersonate":(3, re.compile(r"\b(vibeloop (?:team|support|security|admin)|customer care number|official helpline|bank (?:officer|manager) (?:speaking|here)|police (?:officer|station) (?:speaking|here)|cbi|ncb|digital arrest|courier (?:parcel|package) (?:seized|held|drugs))\b", re.I)),
    "urgency":    (1, re.compile(r"\b(urgent(?:ly)?|immediately|within (?:1|2|24) hours?|last chance|act now|right now|abhi|turant|jaldi karo)\b", re.I)),
    "threat":     (3, re.compile(r"\b(i will kill|kill you|maar dunga|maar doonga|acid|rape|i know where you live|leak your (?:photos|video|pics)|nude(?:s)? (?:or|else)|pay or (?:i|we) (?:post|leak|send))\b", re.I)),
    "abuse":      (2, re.compile(r"\b(you(?: are|'re|r)? (?:a )?(?:ugly|worthless|disgusting|whore|slut)|nobody (?:likes|wants) you|go (?:and )?(?:die|kill yourself)|kill yourself|(?:tu|tum) mar ja(?:o)?|(?:send|show) (?:me )?(?:your )?(?:nudes?|naked))\b", re.I)),
    "illegal":    (3, re.compile(r"\b(buy (?:drugs|weed|ganja|charas|mdma)|fake (?:notes|currency|passport|aadhaar|degree)|hacked (?:account|card)s? for sale|child (?:porn|sex)|csam|weapons? for sale|unlicen[sc]ed (?:gun|pistol))\b", re.I)),
}
LINK_BAD = re.compile(r"https?://(?:\d{1,3}\.){3}\d{1,3}|https?://[^/\s]*(?:vibe-?loop|vibelo+p|v1beloop)[^/\s]*\.(?!app\b)[a-z]+|https?://(?:bit\.ly|tinyurl\.com|cutt\.ly|rb\.gy|t\.co|is\.gd|shorturl\.at)/|\.(?:apk|exe|scr)\b|https?://[^\s]*(?:kyc|otp|refund|prize|lottery|claim|verify-?account)[^\s]*", re.I)
ADVICE = {"en": {"caution": "Take a moment. Do not pay or share anything until you have checked who this is.", "warning": "This looks like a common scam pattern. Do not share OTPs, PINs, card numbers or documents, and do not pay. Verify through the official app or number you already know.",
                 "danger": "Strong scam or threat signs. Do not reply with money, codes or documents. Report it, block the sender, and tell someone you trust. For threats, contact the police (112)."},
          "hi": {"caution": "थोड़ा रुकें। पहचान जाँचे बिना कुछ भी न भेजें।", "warning": "यह एक आम धोखाधड़ी जैसा लगता है। OTP, PIN, कार्ड नंबर या दस्तावेज़ न भेजें, पैसा न दें। आधिकारिक ऐप या नंबर से जाँचें।",
                 "danger": "धोखाधड़ी या धमकी के स्पष्ट संकेत। पैसा, कोड या दस्तावेज़ न भेजें। रिपोर्ट करें, ब्लॉक करें, किसी भरोसेमंद को बताएं। धमकी पर 112 पर पुलिस से संपर्क करें।"},
          "hi-Latn": {"caution": "Thoda rukiye. Pehchaan check kiye bina kuch na bhejein.", "warning": "Yeh ek aam scam jaisa lagta hai. OTP, PIN, card number ya documents na bhejein, paisa na dein. Official app ya number se check karein.",
                      "danger": "Scam ya dhamki ke saaf sanket. Paisa, code ya documents na bhejein. Report karein, block karein, kisi bharosemand ko batayein. Dhamki par 112 par police se baat karein."}}
SAFE_REPLY = {"en": "I don't share OTPs, PINs, card details or documents over chat. If this is genuine, I will check through the official app or number myself.",
              "hi": "मैं चैट पर OTP, PIN, कार्ड विवरण या दस्तावेज़ नहीं भेजता/भेजती। अगर यह सही है तो मैं आधिकारिक ऐप या नंबर से स्वयं जाँच लूँगा/लूँगी।",
              "hi-Latn": "Main chat par OTP, PIN, card details ya documents nahi bhejta/bhejti. Agar yeh sahi hai to main official app ya number se khud check kar lunga/lungi."}
DEFAULTS = {"adminAlertLevel": "danger", "notifyUsers": True, "extraKeywords": [], "keepDays": 30,
            "kinds": {"chat": True, "call": True, "video": True, "link": True, "file": True}}   # next phase 21 Dec (owner): each kind of check has its own admin switch
# Spam and risky files (next phase, owner 21 Dec, vibeloop6): signals from LoopVib's own records only, no outside service, nothing read from encrypted chats.
RISKY_EXT = {"apk": 3, "xapk": 3, "apks": 3, "exe": 3, "msi": 3, "bat": 3, "cmd": 3, "scr": 3, "vbs": 3, "js": 2, "jar": 2, "ps1": 3, "sh": 2, "dmg": 2, "pkg": 2, "iso": 2, "lnk": 3, "hta": 3,
             "docm": 2, "xlsm": 2, "pptm": 2, "zip": 1, "rar": 1, "7z": 1}
MEDIA_EXT = {"jpg", "jpeg", "png", "gif", "webp", "heic", "mp4", "mov", "m4a", "mp3", "pdf", "txt", "doc", "docx", "xls", "xlsx", "ppt", "pptx"}
TAKE_ME_THERE = [{"label": "Safety alerts and rules", "page": "safetydesk"}, {"label": "Blocked content", "page": "safetyrules"}, {"label": "Mod queue", "page": "moderation"}, {"label": "Members", "page": "users"},
                 {"label": "Hush and Hoods", "page": "chat"}, {"label": "Ads desk", "page": "adsdesk"}, {"label": "Approvals", "page": "approvals"}, {"label": "Money switches", "page": "money"}, {"label": "Public website", "page": "publicwebsite"}, {"label": "RAJI", "page": "rjiai"}]


def config(db: Session) -> dict:
    r = db.get(M.KV, (NS, "shield")); v = (r.value if r else None) or {}
    return {**DEFAULTS, **{k: v[k] for k in v if k in DEFAULTS}}

def scan(text: str | None, kind: str = "message", extra: list[str] | None = None) -> dict:
    """{level, score, categories, why}. Rules only; the words it matched are named so the person can judge."""
    t = " ".join((text or "").split()); score = 0; cats = []; why = []
    for name, (w, rx) in PATTERNS.items():
        if (m := rx.search(t)): score += w; cats.append(name); why.append(m.group(0)[:60])
    links = URL_RE.findall(t)
    if any(LINK_BAD.search(l) for l in links): score += 3; cats.append("link"); why.append("a suspicious link")
    elif links and ("payment" in cats or "kyc" in cats or "lottery" in cats): score += 1
    for k in extra or []:
        if k and k.lower() in t.lower(): score += 2; cats.append("keyword"); why.append(k[:40])
    if kind in ("payment", "document", "contact") and score: score += 1       # the person is about to act on it
    if "urgency" in cats and len(cats) == 1: score = 0; cats = []; why = []     # hurry alone is not a scam
    level = "danger" if score >= 5 or "threat" in cats or "illegal" in cats or "otp" in cats and "urgency" in cats else "warning" if score >= 3 else "caution" if score >= 2 else "none"
    return {"level": level, "score": score, "categories": sorted(set(cats)), "why": why[:6]}

def advice(level: str, lang: str) -> str:
    d = ADVICE.get(lang) or ADVICE.get(base(lang)) or ADVICE["en"]; return d.get(level, "")

def _on_for(db: Session, u: M.User | None) -> bool:
    if not u or u.suspended: return False
    from .realtime import feature
    from .rji_ai import on_for, settings_of
    return on_for(db, u) and feature(db, u, "rjiShield") is True and settings_of(db, u)["switches"].get("shield", True)

def _record(db: Session, owner: M.User, sender: M.User | None, verdict: dict, where: dict, text: str, secret: bool = False) -> dict:
    """The flag for the person (and the admin at the configured level). The text itself is not stored: only the matched words."""
    cfg = config(db); now = M.now_ms()
    row = kv_lock(db, NS, f"shield:{owner.id}", {"items": []}); items = [x for x in list((row.value or {}).get("items") or []) if now - int(x.get("at") or 0) < cfg["keepDays"] * 86_400_000][-99:]
    it = {"id": M.nid("shd"), "at": now, **where, "from": sender.handle if sender and not secret else None, "fromState": (sender.state or "") if sender and not secret else "", "level": verdict["level"], "categories": verdict["categories"], "why": verdict["why"]}
    items.append(it); row.value = {"items": items}
    lang = detect(text, "en")
    if cfg["notifyUsers"] and verdict["level"] in ("warning", "danger"):
        db.add(M.Notice(user_id=owner.id, kind="rji", title="RAJI Shield: " + ("possible scam" if verdict["level"] == "warning" else "scam or threat signs"), body=advice(verdict["level"], lang)[:300], route="RjiShield", params={"id": it["id"]}, module="chat"))
    if LEVELS.index(verdict["level"]) >= LEVELS.index(cfg["adminAlertLevel"]):
        from .safety_rules import NS_ALERT
        aid = "rj_" + it["id"][-12:]
        db.add(M.KV(ns=NS_ALERT, key=aid, value={"id": aid, "at": now, "app": where.get("app", "hush"), "type": "rji_scam", "uid": sender.id if sender else owner.id, "ref": where.get("ref", "")[:80], "status": "open",
                                                 "urgent": "threat" in verdict["categories"] or "illegal" in verdict["categories"], "by": "rji", "categories": verdict["categories"], "state": (sender.state or "") if sender else ""}))
    audit(db, "rji", "rji.shield", f"{owner.id} {verdict['level']} {','.join(verdict['categories'])}"); return it

def after_message(db: Session, c: M.Conv, m: M.ChatMsg, sender: M.User) -> None:
    try:
        if c.group or len(c.members or []) != 2 or not m.text or m.enc or (m.meta or {}).get("auto"): return      # encrypted: never read
        owner = db.get(M.User, next(i for i in c.members if i != sender.id))
        if not _on_for(db, owner): return
        v = scan(m.text, "message", config(db)["extraKeywords"])
        if v["level"] == "none": return
        from .vault_privacy import hides
        _record(db, owner, sender, v, {"kind": "dm", "convId": c.id, "msgId": m.id, "app": "hush", "ref": m.id}, m.text, hides(db, owner.id, sender.id)); db.commit()      # a hidden or locked chat: the list names nobody
        from .realtime import publish; publish([owner.id], {"type": "rji.shield", "convId": c.id, "msgId": m.id, "level": v["level"], "categories": v["categories"]})
    except Exception: db.rollback(); log.exception("rji shield message failed")

def after_comment(db: Session, p: M.Post, cm: M.Comment, by: M.User) -> None:
    try:
        if cm.by == p.author_id or not cm.text: return
        owner = db.get(M.User, p.author_id)
        if not _on_for(db, owner): return
        v = scan(cm.text, "message", config(db)["extraKeywords"])
        if v["level"] == "none": return
        _record(db, owner, by, v, {"kind": "comment", "postId": p.id, "commentId": cm.id, "app": "glow", "ref": cm.id}, cm.text); db.commit()
    except Exception: db.rollback(); log.exception("rji shield comment failed")

def after_post(db: Session, p: M.Post, u: M.User) -> None:
    """A public post that reads like a scam: the admin is told (an open alert); the author is not warned, so the pattern is not taught."""
    try:
        from .realtime import feature
        if not p.text or p.audience != "public" or feature(db, u, "rji") is not True or feature(db, u, "rjiShield") is not True: return
        v = scan(p.text, "post", config(db)["extraKeywords"])
        if v["level"] != "danger" and not ({"lottery", "job", "impersonate", "illegal"} & set(v["categories"])): return
        from .safety_rules import NS_ALERT
        aid = "rj_" + M.nid("p")[-12:]
        db.add(M.KV(ns=NS_ALERT, key=aid, value={"id": aid, "at": M.now_ms(), "app": "glow", "type": "rji_scam", "uid": u.id, "ref": p.id, "status": "open", "urgent": "illegal" in v["categories"], "by": "rji", "categories": v["categories"], "state": u.state or ""}))
        audit(db, "rji", "rji.shield.post", f"{p.id} {v['level']} {','.join(v['categories'])}"); db.commit()
    except Exception: db.rollback(); log.exception("rji shield post failed")

def kind_on(db: Session, kind: str) -> bool:
    return bool({**DEFAULTS["kinds"], **(config(db).get("kinds") or {})}.get(kind, True))

def file_risk(name: str, mime: str = "", size: int = 0) -> dict:
    """A file someone is about to open: by its name and type only (the contents are never read). APKs and programs are the danger."""
    n = (name or "").strip().lower(); parts = [x for x in n.split(".")[1:] if x]; ext = parts[-1] if parts else ""; why = []; score = RISKY_EXT.get(ext, 0)
    if score: why.append(f"a .{ext} file can install or run a program")
    if len(parts) >= 2 and parts[-2] in MEDIA_EXT and score: score += 2; why.append(f"named like a .{parts[-2]} but is a .{ext}")
    if "android.package-archive" in (mime or "") or "x-msdownload" in (mime or "") or "x-executable" in (mime or ""): score = max(score, 3); why.append("its type is an app installer")
    if ext and mime.startswith(("image/", "video/")) and ext not in MEDIA_EXT: score += 1; why.append("its type and its name do not match")
    level = "danger" if score >= 5 else "warning" if score >= 3 else "caution" if score >= 1 else "none"
    return {"level": level, "score": score, "categories": ["file"] if score else [], "why": why[:4]}

def spam_signals(db: Session, sender: M.User, to: M.User) -> dict:
    """Likely spam: many new people messaged or called in a day, calls hung up within seconds, open reports, a new account. Counts only, from LoopVib's own records."""
    from .v2common import are_friends
    day = M.now_ms() - 86_400_000; why = []; score = 0
    calls = db.execute(select(M.Call.callee_id, M.Call.answered_at, M.Call.ended_at).where(M.Call.caller_id == sender.id, M.Call.started_at > day).limit(500)).all()
    people = len({c[0] for c in calls}); short = sum(1 for c in calls if c[1] and c[2] and c[2] - c[1] < 10_000)
    convs = db.scalar(select(func.count(func.distinct(M.ChatMsg.conv_id))).where(M.ChatMsg.sender == sender.id, M.ChatMsg.at > day)) or 0
    reports = db.scalar(select(func.count()).select_from(M.Report).where(M.Report.target == sender.id, M.Report.status == "open")) or 0
    days = max(0, (M.now_ms() - int(sender.created_at or M.now_ms())) // 86_400_000)
    if people >= 20: score += 2; why.append(f"called {people} people today")
    if short >= 5: score += 1; why.append(f"{short} calls ended within seconds today")
    if convs >= 30: score += 2; why.append(f"messaged in {convs} chats today")
    if reports: score += min(3, reports); why.append(f"{reports} open report(s)")
    if days < 7 and score: score += 1; why.append(f"account {days} days old")
    if are_friends(db, sender.id, to.id): score = max(0, score - 2)
    new = days < 7 and not are_friends(db, sender.id, to.id)   # vl6 idea 49: the "New account" tag, shown even when nothing else looks wrong
    return {"likelySpam": score >= 3, "score": score, "why": why, "newAccount": new}


def caller_summary(db: Session, caller: M.User, callee: M.User) -> dict | None:
    """What the callee's phone shows before accept. None when the callee's Shield is off."""
    if not _on_for(db, callee): return None
    from .v2common import are_friends
    friends = are_friends(db, caller.id, callee.id); days = max(0, (M.now_ms() - int(caller.created_at or M.now_ms())) // 86_400_000)
    reports = db.scalar(select(func.count()).select_from(M.Report).where(M.Report.target == caller.id, M.Report.status == "open")) or 0
    first = not db.scalar(select(M.Call.id).where(((M.Call.caller_id == caller.id) & (M.Call.callee_id == callee.id)) | ((M.Call.caller_id == callee.id) & (M.Call.callee_id == caller.id))).limit(1))
    verdict = "trusted" if friends and not reports else "caution" if (reports or days < 7) else "unknown"
    why = ([] if friends else ["not a friend"]) + ([f"account {days} days old"] if days < 30 else []) + ([f"{reports} open report(s)"] if reports else []) + (["first call between you"] if first else []) + ([] if caller.phone_verified else ["phone not verified"])
    spam = spam_signals(db, caller, callee) if kind_on(db, "call") else {"likelySpam": False, "why": []}
    if spam["likelySpam"]: verdict = "caution"; why = why + [w for w in spam["why"] if w not in why]
    return {"verdict": verdict, "likelySpam": spam["likelySpam"], "friend": friends, "accountDays": int(days), "phoneVerified": bool(caller.phone_verified), "openReports": int(reports), "firstCall": first, "sameState": bool(caller.state and caller.state == callee.state), "why": why,
            "advice": {"trusted": "A friend. Answer as usual.", "unknown": "Not a friend. Never share OTPs, PINs or money on a call. RAJI can answer first if you turned auto-answer on.", "caution": "Be careful. Let it go to RAJI or voicemail, or reject."}[verdict],
            "note": "Signals from LoopVib's own data only: no phone-number lookup, no outside service."}


# ---------------------------------------------------------------- the person
@router.get("/rji/shield")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .rji_ai import gate
    gate(db, u, "shield", count=False, switches=False)
    r = db.get(M.KV, (NS, f"shield:{u.id}")); items = list(((r.value if r else None) or {}).get("items") or [])
    return {"items": items[::-1], "on": _on_for(db, u), "limits": "Rules on messages, comments and posts the server can read. Encrypted chats and calls are never read. A document is never verified here."}

class CheckIn(BaseModel): text: str = Field(min_length=1, max_length=4000); kind: Literal["message", "payment", "document", "link", "contact"] = "message"; lang: str | None = Field(default=None, max_length=10)

@router.post("/rji/shield/check")
def check(b: CheckIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .assistant import mask
    from .rji_ai import gate, settings_of
    gate(db, u, "shield")
    s = settings_of(db, u); text = b.text; lang = b.lang or (detect(text, base(s.get("lang"))) if s.get("autoDetect", True) else base(s.get("lang")))
    v = scan(text, b.kind, config(db)["extraKeywords"])      # the other side's words are scanned as written (masking would hide the very "OTP" the rule looks for); nothing of them is stored
    mask(text)
    out = {**v, "lang": lang, "advice": advice(v["level"], lang) if v["level"] != "none" else "", "safeReply": (SAFE_REPLY.get(lang) or SAFE_REPLY.get(base(lang)) or SAFE_REPLY["en"]) if v["level"] != "none" else None}
    if b.kind == "link" and not kind_on(db, "link"): return {"level": "none", "score": 0, "categories": [], "why": [], "lang": lang, "advice": "", "safeReply": None}
    if b.kind == "document": out["documentNote"] = "RAJI Shield cannot tell a real document from a fake one. It can only say whether this request for a document looks like a known scam. Never send ID photos to someone you have not verified."
    if b.kind == "payment": out["paymentNote"] = "Pay only inside LoopVib or an app you opened yourself. Nobody genuine asks for an OTP, a PIN or a fee to receive money."
    db.commit()      # the use gate() counted is saved only when the answer is there
    return out

@router.get("/rji/shield/caller/{uid}")
def caller(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .rji_ai import gate
    gate(db, u, "shield", count=False)
    other = db.get(M.User, uid[:40])
    ringing = other and db.scalar(select(M.Call.id).where(M.Call.caller_id == other.id, M.Call.callee_id == u.id, M.Call.status == "ringing").limit(1))
    if not ringing: raise HTTPException(404, "Person not found")          # audit 12 Dec: was any person's report count and account age, for anyone who asked
    return caller_summary(db, other, u) or {"verdict": "unknown", "why": [], "note": "RAJI Shield is off for you"}

class FileIn(BaseModel): name: str = Field(min_length=1, max_length=200); mime: str = Field(default="", max_length=120); size: int = Field(default=0, ge=0)

@router.post("/rji/shield/file")
def check_file(b: FileIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Before a file in Hush is opened or saved: works on encrypted chats too, as only the name and type the phone already shows are sent."""
    from .rji_ai import gate, settings_of
    gate(db, u, "shield", count=False)
    if not kind_on(db, "file"): return {"level": "none", "score": 0, "categories": [], "why": []}
    v = file_risk(b.name, b.mime, b.size); lang = base(settings_of(db, u).get("lang"))
    return {**v, "advice": ("Only install apps from your phone's app store. An app sent in a chat can read your messages and OTPs." if v["level"] in ("warning", "danger") else advice(v["level"], lang)) if v["level"] != "none" else ""}

@router.get("/rji/shield/sender/{uid}")
def sender(uid: str, kind: Literal["chat", "video"] = "chat", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The "Likely spam" label on a chat or a video from somebody: only for a person who has already written to you."""
    from .rji_ai import gate
    gate(db, u, "shield", count=False)
    other = db.get(M.User, uid[:40])
    cids = db.scalars(select(M.ChatMsg.conv_id).where(M.ChatMsg.sender == other.id).distinct().limit(300)).all() if other else []
    wrote = any(u.id in (c.members or []) for c in db.scalars(select(M.Conv).where(M.Conv.id.in_(cids)))) if cids else False
    if not wrote: raise HTTPException(404, "Person not found")
    if not kind_on(db, kind) or not _on_for(db, u): return {"likelySpam": False, "why": []}
    return spam_signals(db, other, u)

@router.delete("/rji/shield/{sid}")
def forget(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .rji_ai import on_for
    if not on_for(db, u): raise HTTPException(404, "Not available")
    row = kv_lock(db, NS, f"shield:{u.id}", {"items": []}); row.value = {"items": [x for x in list((row.value or {}).get("items") or []) if x["id"] != sid]}; db.commit(); return {"ok": True}


# ---------------------------------------------------------------- admin
class CfgIn(BaseModel): kinds: dict[Literal["chat", "call", "video", "link", "file"], bool] | None = None; adminAlertLevel: Literal["caution", "warning", "danger"] | None = None; notifyUsers: bool | None = None; extraKeywords: list[str] | None = Field(default=None, max_length=50); keepDays: int | None = Field(default=None, ge=1, le=365)

@router.get("/admin/rji/shield")
def admin_get(db: Session = Depends(get_db), _=Depends(perm("config"))):
    return {**config(db), "takeMeThere": TAKE_ME_THERE, "patterns": sorted(PATTERNS), "limits": "Rules only; encrypted chats and calls are never read; no document verification; no phone-number location. Flags carry the sender's State from their profile for counts."}

@router.put("/admin/rji/shield")
def admin_put(b: CfgIn, db: Session = Depends(get_db), staff=Depends(perm("config"))):
    row = kv_lock(db, NS, "shield", {}); v = {**DEFAULTS, **dict(row.value or {})}
    for k in DEFAULTS:
        if getattr(b, k) is not None: v[k] = [x.strip()[:40] for x in b.extraKeywords if x.strip()] if k == "extraKeywords" else {**DEFAULTS["kinds"], **dict(v.get("kinds") or {}), **b.kinds} if k == "kinds" else getattr(b, k)
    row.value = v; audit(db, staff.handle, "rji.shield.config", ",".join(k for k in DEFAULTS if getattr(b, k) is not None)); db.commit(); return admin_get(db)

@router.get("/admin/rji/shield/overview")
def admin_overview(days: int = 7, db: Session = Depends(get_db), _=Depends(perm("config"))):
    """Counts only: by level, by category, by State (the sender's profile State), open admin alerts. Nothing names a person; the alerts do, in the Safety desk."""
    from .safety_rules import NS_ALERT
    since = M.now_ms() - max(1, min(days, 90)) * 86_400_000
    by_level: dict = {}; by_cat: dict = {}; by_state: dict = {}; n = 0
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like("shield:%"))):
        for x in ((r.value or {}).get("items") or []):
            if int(x.get("at") or 0) < since: continue
            n += 1; by_level[x["level"]] = by_level.get(x["level"], 0) + 1
            for c in x.get("categories") or []: by_cat[c] = by_cat.get(c, 0) + 1
            st = x.get("fromState") or "unknown"; by_state[st] = by_state.get(st, 0) + 1
    alerts = db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == NS_ALERT, M.KV.value["type"].as_string() == "rji_scam", M.KV.value["status"].as_string() == "open")) or 0
    return {"days": days, "flags": n, "byLevel": by_level, "byCategory": by_cat, "byState": {k: (v if v >= 3 else "<3") for k, v in sorted(by_state.items(), key=lambda kv: -kv[1])[:40]}, "openAdminAlerts": int(alerts),
            "takeMeThere": TAKE_ME_THERE, "note": "Aggregated. Open an alert in the Safety desk to see a case; that opening is audited."}
