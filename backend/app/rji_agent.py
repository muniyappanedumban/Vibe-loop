"""RAJI super agent (R192, owner 12 Dec): ONE entry point for help — chat, account questions, enquiries — routed inside. features.rjiSuperAgent OFF.

People and RAJI work the same desk. Nothing new is invented here: the answer is rji_support's (help pages), the hours are help_center.availability
(the admin's support hours), the case is support_desk's real ticket. This module only decides WHO takes a question:
  1. a topic the admin marked "always a person" (humanOnly), or words that call for a person  → a ticket for the team, always;
  2. a question about the asker's OWN account ("my plan", "my payment"; not one with refund/safety words) → the person's own account summary (rji_support.account), if their accountChecks switch is on;
  3. a topic with an admin playbook → that saved reply, word for word;   4. otherwise RAJI's help-page answer.
When no answer is found: a ticket. The reply says honestly whether the team is in its hours now ("online") or the case waits in the queue.
Payments and account deletion are never done here; they keep their own confirmations.
  POST /rji/agent {text, lang?, module?}   ·   POST /rji/agent/voice {url, module?}   ·   admin GET/PUT /admin/rji/agent {humanOnly, playbooks, tone, langs, autoQueue}
Two layers of on/off: the admin's switches (rji, rjiSupport, rjiSuperAgent; place and plan rules apply through feature()/gate()) and the person's own
(the "support" switch for the whole thing, "accountChecks" for part 2). A person's OFF wins."""
import logging
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_put
from .perms import perm
from .ratelimit import write_limit
from .realtime import feature
from .rji_lang import LANGS
from .rji_support import CATS, _ask, _category, account
from .security import audit, current_user

BASE["features"].setdefault("rjiSuperAgent", False)
META["rjiSuperAgent"] = ("core", "vibeloop-rji", "low", ["rji", "rjiSupport"])
router = APIRouter(tags=["rji"])
log = logging.getLogger("rji.agent")
NS = "rji"
TONES = ("plain", "friendly", "formal", "short")
DEFAULTS = {"humanOnly": ["payment", "ads_billing", "privacy_help"], "playbooks": {}, "tone": "plain", "langs": [], "autoQueue": True}
ACCOUNT_WORDS = ("my plan", "my account", "my payment", "my order", "my ticket", "my subscription", "mera plan", "mera account", "meri payment", "मेरा प्लान", "मेरा खाता")

def config(db: Session) -> dict:
    row = db.get(M.KV, {"ns": NS, "key": "agent"}); return {**DEFAULTS, **(dict(row.value or {}) if row else {})}

def _team(db: Session, u: M.User, lang: str) -> dict:
    """Is the support team inside its hours right now? From the admin's own support hours; never guessed."""
    from .help_center import availability
    a = availability(db, None, lang, getattr(u, "state", None))
    return {"online": a["status"] in ("available", "limited"), "status": a["status"], "nextOpen": a.get("nextOpen"), "estimatedResponseHours": a.get("estimatedResponseHours")}

def _queue(db: Session, req: Request, u: M.User, module: str | None, cat: str, q: str) -> dict | None:
    """The real support ticket, as the person would file it. None when it could not be filed (the reply then says so)."""
    from .support_desk import NewIn, create
    try:
        t = create(NewIn(module=module or "glow", category=cat, subject=q[:120] if len(q) >= 4 else "Help needed", details=f"[asked RAJI first] {q}".ljust(10, ".")), req, u, db)
        return {"code": t.get("ticket"), "id": t.get("id")}
    except HTTPException as e: db.rollback(); log.info("rji agent could not queue: %s", e.detail); return None

class AgentIn(BaseModel):
    text: str = Field(min_length=2, max_length=500); lang: str | None = Field(default=None, max_length=10); module: Literal["glow", "hush"] | None = None

def _route(db: Session, req: Request, u: M.User, q: str, lang: str | None, module: str | None, heard: str | None = None) -> dict:
    """Somebody in danger or thinking of ending their life hears the care answer before any saved reply, account check or ticket."""
    from . import raji_care
    if (how := raji_care.level(q)) is None: return _normal(db, req, u, q, lang, module, heard)
    if feature(db, u, "rjiSuperAgent") is not True: raise HTTPException(404, "Not available")
    said, tap = raji_care.words(db, q, lang); extra = {"care": True, "actions": tap}
    if how == "care": lg = raji_care.lang_of(db, q, lang); return {"category": _category(q), "lang": lg, "team": _team(db, u, lg), "tier": "free", "tone": "plain", "handledBy": "rji", "kind": "answer", "say": said, **extra}
    r = _normal(db, req, u, q, lang, module, heard); have = r.get("say") or ""
    return {**r, **extra, "say": have if have.startswith(said) else f"{said}\n\n{have.replace(said, '').strip()}"}

def _normal(db: Session, req: Request, u: M.User, q: str, lang: str | None, module: str | None, heard: str | None = None) -> dict:
    if feature(db, u, "rjiSuperAgent") is not True: raise HTTPException(404, "Not available")
    from .rji_ai import settings_of
    cfg = config(db); cat = _category(q); s = settings_of(db, u)
    lang_asked = lang if (not cfg["langs"] or lang in cfg["langs"]) else "en"
    base = _ask(db, u, q, lang_asked, module, False, heard)       # gate "support": admin switch, plan, the person's own switch, the limit
    if cfg["langs"] and base["lang"] not in cfg["langs"]: base = _ask(db, u, q, "en", module, False)
    team = _team(db, u, base["lang"]); out = {"category": cat, "lang": base["lang"], "team": team, "tier": base["tier"], "tone": cfg["tone"]}
    mine = any(w in q.lower() for w in ACCOUNT_WORDS)             # "what is my plan": a read of the asker's own records, not a payment case
    human = base["escalate"] or (cat in cfg["humanOnly"] and not mine)
    if not human and mine:
        if s["switches"].get("accountChecks", True) is False:
            return {**out, "handledBy": "rji", "kind": "answer", "say": "Account checks are off in your RAJI settings. Turn them on there and ask again."}
        return {**out, "handledBy": "rji", "kind": "account", "account": account(u, db), "say": "Here is your own account, from the records named below."}
    if not human and cfg["playbooks"].get(cat):
        return {**out, "handledBy": "rji", "kind": "playbook", "say": cfg["playbooks"][cat], "source": "Saved reply from the LoopVib team"}
    if not human and base.get("answer"):
        say, toned = base["say"], False
        if cfg["tone"] != "plain":                                   # the admin's tone: a model only rewords; with no model the help text goes out as it is
            from . import rji_models
            try:
                r = rji_models.generate(db, u, base["tier"], [{"from": "system", "text": f"Reword this LoopVib help text in a {cfg['tone']} tone, same language, same meaning, add nothing."}, {"from": "user", "text": say}])
                if r and r.get("text"): say, toned = r["text"], True
            except Exception: pass
        return {**out, "handledBy": "rji", "kind": "answer", "say": say, "toned": toned, "article": base.get("article"), "translated": base.get("translated")}
    t = _queue(db, req, u, module, cat, q) if cfg["autoQueue"] else None
    if t: audit(db, u.handle, "rji.agent.queue", f"{t['code']} {cat}"); db.commit()
    wait = "The team is in its hours now and will answer in the app." if team["online"] else "The team is away now; your case waits in the queue and they answer when they are back."
    say = (f"This needs a person from our team. I opened ticket {t['code']} for you. {wait}" if t else
           "This needs a person from our team. I could not open the ticket myself; please send it from Help.")
    if not human and not team["online"] and base.get("say") and base.get("answer"): say = f"{base['say']} {say}"
    return {**out, "handledBy": "person", "kind": "ticket", "ticket": t, "say": say, "next": base.get("next"), "contacts": base.get("contacts")}

@router.post("/rji/agent")
def agent(b: AgentIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .raji_care import limit
    limit(db, u, req, b.text)
    return _route(db, req, u, b.text.strip(), b.lang, b.module)

class VoiceIn(BaseModel): url: str = Field(max_length=300); module: Literal["glow", "hush"] | None = None

@router.post("/rji/agent/voice")
def agent_voice(b: VoiceIn, req: Request, u: M.User = Depends(write_limit("rji_voice")), db: Session = Depends(get_db)):
    """The same desk by voice: the clip becomes text (speech.clip_to_text), is routed like a typed question, and the answer is read back
    when the person's voice replies are on. Needs the person's microphone switch."""
    if feature(db, u, "rjiSuperAgent") is not True: raise HTTPException(404, "Not available")
    from .rji_ai import settings_of
    from .rji_voice import config as vcfg, speech_for
    from .ai_stop import switch_off
    from .speech import clip_to_text
    s = settings_of(db, u)
    if not s["switches"].get("microphone", True): raise switch_off("microphone", "Microphone access is off in your RAJI settings")
    text, heard = clip_to_text(db, u, b.url, "auto", vcfg(db)["maxClipSec"])
    if not text: return {"heard": "", "handledBy": "rji", "kind": "answer", "say": "I did not catch that. Please try again or type."}
    out = _route(db, req, u, text[:500], None, b.module, heard)
    if s["switches"].get("voiceReplies", True): out["speak"] = speech_for(db, u, out["say"][:1500], out["lang"], min(float(s.get("speechRate") or 1.0), 0.85) if s.get("elderMode") else float(s.get("speechRate") or 1.0))
    return {"heard": text[:500], **out}

class CfgIn(BaseModel):
    humanOnly: list[Literal[CATS]] | None = Field(default=None, max_length=len(CATS))  # type: ignore[valid-type]
    playbooks: dict[str, str] | None = None; tone: Literal[TONES] | None = None  # type: ignore[valid-type]
    langs: list[str] | None = Field(default=None, max_length=40); autoQueue: bool | None = None

@router.get("/admin/rji/agent")
def admin_get(db: Session = Depends(get_db), _=Depends(perm("config"))):
    return {**config(db), "categories": CATS, "tones": TONES, "languages": sorted(LANGS),
            "note": "Agent hours are your Support hours (Help Centre). humanOnly topics always go to a person. A playbook is sent word for word. Payments and deletions are never done by RAJI."}

@router.put("/admin/rji/agent")
def admin_put(b: CfgIn, db: Session = Depends(get_db), staff=Depends(perm("config"))):
    v = config(db)
    if b.humanOnly is not None: v["humanOnly"] = sorted(set(b.humanOnly))
    if b.playbooks is not None:
        bad = [k for k in b.playbooks if k not in CATS]
        if bad: raise HTTPException(422, f"Unknown topic: {bad[0]}")
        v["playbooks"] = {k: t.strip()[:1000] for k, t in b.playbooks.items() if t.strip()}
    if b.tone is not None: v["tone"] = b.tone
    if b.langs is not None:
        bad = [x for x in b.langs if x not in LANGS]
        if bad: raise HTTPException(422, f"Unknown language: {bad[0]}")
        v["langs"] = sorted(set(b.langs))
    if b.autoQueue is not None: v["autoQueue"] = b.autoQueue
    kv_put(db, NS, "agent", v); audit(db, staff.handle, "rji.agent.config", ",".join(sorted(v["humanOnly"]))); db.commit(); return v


# ---------------- RAJI everywhere, part 1 and 2 (owner 13 Dec, .coord/RJI_EVERYWHERE_13DEC.md; features.rjiEverywhere, OFF) ----------------
# ONE door: POST /rji/ask. It is the desk above with two things added: the NAME of the screen the person is on (never what the screen shows), used
# only to finish a short question such as "how does this work"; and, for a member of a company whose panel has RAJI, company figures go to /ent/rji.
# "What's new": at most one tip a day, written by staff, shown once; a person can switch tips off. Nothing here does anything for the person:
# doing things (with confirm and Undo) is part 3.
import re as _re
BASE["features"].setdefault("rjiEverywhere", False); META["rjiEverywhere"] = ("core", "vibeloop10", "low", ["rji", "rjiSuperAgent"])
SCREEN = _re.compile(r"^[A-Za-z][A-Za-z0-9]{1,39}$"); TIP_ID = _re.compile(r"^[a-z0-9][a-z0-9-]{1,39}$")
POINTING = ("this", "here", "it", "yeh", "ye", "isme", "yahan", "idhu", "inga", "यह", "यहाँ", "इसमें", "இது", "இங்கே")
EV_DEFAULTS = {"places": {}, "tips": []}

def everywhere(db: Session) -> dict:
    r = db.get(M.KV, (NS, "everywhere")); return {**EV_DEFAULTS, **((r.value if r else None) or {})}

def screen_words(name: str) -> str:
    """'CallLinks' -> 'call links': the screen's own name as words, nothing else about it."""
    return _re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", name).lower()

def with_screen(q: str, screen: str | None) -> str:
    """A short question that points ("how does this work", "help") is finished with the screen's name; a full question is left as asked."""
    if not screen: return q
    words = _re.findall(r"\w+", q.lower())
    return f"{q} {screen_words(screen)}" if len(words) <= 7 and (any(w in POINTING for w in words) or len(words) <= 2) else q

def _door(db: Session, u: M.User, screen: str | None = None) -> dict:
    if feature(db, u, "rjiEverywhere") is not True: raise HTTPException(404, "Not available")
    cfg = everywhere(db)
    if screen and cfg["places"].get(screen) is False: raise HTTPException(403, "RAJI help is switched off on this page")
    return cfg

class AskIn(BaseModel):
    text: str = Field(min_length=2, max_length=500); screen: str | None = Field(default=None, max_length=40); lang: str | None = Field(default=None, max_length=10); module: Literal["glow", "hush"] | None = None

@router.post("/rji/ask")
def ask_door(b: AskIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .raji_care import limit
    limit(db, u, req, b.text)
    screen = b.screen if b.screen and SCREEN.match(b.screen) else None      # a name that isn't one is dropped, not passed on
    _door(db, u, screen); q = b.text.strip()
    from . import rji_support as S
    try: S._ent(u, db); company = True
    except HTTPException: company = False
    if company and S._ent_topic(q): return {"door": "company", "screen": screen, **S.ent_rji_ask(S.EntAskIn(question=q), u, db)}
    asked = with_screen(q, screen)
    return {"door": "help", "screen": screen, "screenUsed": asked != q, **_route(db, req, u, asked, b.lang, b.module)}

@router.get("/rji/ask/status")
def ask_status(screen: str | None = None, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    if feature(db, u, "rjiEverywhere") is not True: return {"on": False}
    r = db.get(M.KV, (NS, f"settings:{u.id}"))
    return {"on": everywhere(db)["places"].get(screen or "") is not False, "tips": ((r.value if r else None) or {}).get("tips") is not False}

def _mine(db: Session, u: M.User):
    from .kvutil import kv_lock
    return kv_lock(db, NS, f"settings:{u.id}", {})      # the person's own RAJI row: exported and erased with their RAJI settings

@router.get("/rji/tips/next")
def tip_next(u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    """The one tip for today, or none: tips off, one already shown today, or nothing new. Showing it counts as today's tip."""
    from .rji_ai import _day
    cfg = _door(db, u); row = _mine(db, u); v = dict(row.value or {}); now = M.now_ms()
    if v.get("tips") is False or v.get("tipDay") == _day(): return {"tip": None}
    seen = set(v.get("tipsSeen") or [])
    t = next((t for t in cfg["tips"] if t.get("on") is not False and t["id"] not in seen and (t.get("from") or 0) <= now), None)
    if not t: return {"tip": None}
    row.value = {**v, "tipDay": _day(), "tipsSeen": [*list(seen)[-199:], t["id"]]}; db.commit()
    return {"tip": {"id": t["id"], "title": t["title"], "text": t["text"], "route": t.get("route")}}

class TipsOn(BaseModel): on: bool

@router.put("/rji/tips")
def tips_mine(b: TipsOn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    _door(db, u); row = _mine(db, u); row.value = {**dict(row.value or {}), "tips": b.on}; db.commit(); return {"on": b.on}

class Tip(BaseModel):
    id: str = Field(max_length=40); title: str = Field(min_length=2, max_length=60); text: str = Field(min_length=2, max_length=200); route: str | None = Field(default=None, max_length=40); on: bool = True; from_: int | None = Field(default=None, alias="from", ge=0)
class EvIn(BaseModel): places: dict[str, bool] | None = None; tips: list[Tip] | None = Field(default=None, max_length=50)

@router.get("/admin/rji/everywhere")
def ev_get(db: Session = Depends(get_db), _=Depends(perm("config"))): return everywhere(db)

@router.put("/admin/rji/everywhere")
def ev_put(b: EvIn, db: Session = Depends(get_db), staff=Depends(perm("config"))):
    cur = everywhere(db)
    if b.places is not None:
        if len(b.places) > 400 or any(not SCREEN.match(k) for k in b.places): raise HTTPException(422, "A place is a screen's name: letters and digits only")
        cur["places"] = {k: v for k, v in b.places.items() if v is False}      # only the places switched off are kept
    if b.tips is not None:
        ids = [t.id for t in b.tips]
        if len(set(ids)) != len(ids) or any(not TIP_ID.match(i) for i in ids): raise HTTPException(422, "Each tip needs its own id: small letters, digits and dashes")
        if any(t.route and not SCREEN.match(t.route) for t in b.tips): raise HTTPException(422, "A tip opens a screen by its name")
        cur["tips"] = [{"id": t.id, "title": " ".join(t.title.split()), "text": " ".join(t.text.split()), "route": t.route, "on": t.on, "from": t.from_ or 0} for t in b.tips]
    kv_put(db, NS, "everywhere", cur); audit(db, staff.handle, "rji.everywhere", f"places off {len(cur['places'])}, tips {len(cur['tips'])}"); db.commit(); return cur


# ---------- RAJI everywhere, part 3 (first slice): "do it for me" for the person's own settings ----------
# RAJI only PLANS. It names the one setting from the settings list (settings_registry), says what it is now and what it would become, and hands the app
# the owning route to call after the person confirms, plus the body that undoes it. RAJI never writes a setting itself, so every existing check stays.
# No model: fixed commands. A command must START with an action word, so words inside a pasted message or page cannot start anything.
import re as _re
BASE["features"].setdefault("rjiDoIt", False)
META["rjiDoIt"] = ("rji", "vibeloop10", "high", ["rji", "rjiEverywhere"])
_START = _re.compile(r"^(please\s+)?(turn|switch|make|set|enable|disable|stop|start|allow|block|show|hide|lock|unlock|pause|resume|silence|use|hold|don'?t|do not)\b", _re.I)
_OFF = _re.compile(r"\b(turn off|switch off|disable|stop|don'?t|do not|never|no more)\b", _re.I)
_OPP = {"show": r"hid(e|ing)", "hide": r"show(ing)?", "pause": r"resum(e|ing)", "lock": r"unlock(ing)?", "allow": r"block(ing)?", "silence": r"unsilenc(e|ing)", "hold": r"releas(e|ing)"}      # the word that means the opposite of a setting's own verb
_SKIP = {"my", "the", "for", "who", "can", "may", "me", "in", "i'm", "im", "when", "with", "a", "an", "to", "of", "on", "off", "is", "sees", "see", "after", "new", "please", "account"}
_words = lambda s: [w for w in _re.findall(r"[a-z']+", s.lower()) if w not in _SKIP]

def _body(r: dict, v):
    """The owning route's own body for this one value, for the two plain setting routes; None when the person has to use the page itself."""
    st = r["store"]
    if r["change"] == "/me/hush-settings" and st.startswith("settings.hush."):
        path = st[len("settings.hush."):].split("."); out = v
        for p in reversed(path): out = {p: out}
        return {"method": "PATCH", "path": "/me/hush-settings", "body": out}
    if r["change"] == "/social-prefs" and st.startswith("social.privacy."):
        return {"method": "PUT", "path": "/social-prefs", "body": {"privacy": {st.rsplit(".", 1)[1]: v}}}
    return None

def plan_setting(db: Session, u: M.User, text: str) -> dict:
    from .settings_registry import ROWS, rules_of, state, server_version
    t = " ".join(text.split())
    if not _START.match(t): return {"kind": "unknown", "say": "Tell me what to change, starting with the action. For example: turn on screenshot protection."}
    low = t.lower(); have = set(_words(low)); scored = []
    for r in ROWS:
        if r["kind"] not in ("bool", "enum"): continue
        name = _words(r["name"]); lead = name[0] if name and name[0] in _OPP else None
        core = [w for w in name if w != lead] or name
        if lead and lead not in have and not _re.search(r"\b" + _OPP[lead] + r"\b", low): core = name      # "Lock Hush" needs its own verb, or "… in Hush" would match it
        hit = sum(1 for w in core if w in have) / len(core)
        if hit >= 0.6: scored.append((hit, r, lead))
    if "private" in have and "reactions" not in have: scored = [(1.0, next(r for r in ROWS if r["id"] == "shield.private"), None)]
    elif "public" in have: scored = [(1.0, next(r for r in ROWS if r["id"] == "shield.private"), "public")]
    if not scored: return {"kind": "unknown", "say": "I could not find that setting. Open Settings to see the full list.", "open": "VibeControl"}
    top = max(h for h, _, _ in scored); best = [x for x in scored if x[0] == top]
    if len(best) > 1: return {"kind": "choose", "say": "Which one do you mean?", "options": [{"id": r["id"], "name": r["name"]} for _, r, _ in best[:5]], "open": "VibeControl"}
    _, r, lead = best[0]; s = state(db, u, r, rules_of(db), server_version())
    if not s["may"]: return {"kind": "blocked", "id": r["id"], "name": r["name"], "say": f"{r['name']} cannot be changed here: {s['why']}."}
    if r["kind"] == "bool":
        to = lead != "public"
        if lead in _OPP and _re.search(r"\b" + _OPP[lead] + r"\b", low): to = not to      # "hide last seen" turns "Show last seen" off
        if _OFF.search(low): to = not to      # and a second no turns it back: "don't hide my last seen" is on
    else:
        allowed = [a for a in (s.get("allowed") or []) if isinstance(a, str)]; said = [a for a in allowed if a.lower() in have]
        if len(said) != 1: return {"kind": "value", "id": r["id"], "name": r["name"], "say": f"{r['name']}: which one?", "options": allowed, "open": "VibeControl"}
        to = said[0]
    if s["value"] == to: return {"kind": "same", "id": r["id"], "name": r["name"], "say": f"{r['name']} is already {'on' if to is True else 'off' if to is False else to}."}
    word = lambda v: "on" if v is True else "off" if v is False else str(v)
    return {"kind": "plan", "id": r["id"], "name": r["name"], "from": s["value"], "to": to, "high": bool(r["high"]),
            "say": f"{r['name']}: {word(s['value'])} → {word(to)}." + (" This is a privacy or safety setting." if r["high"] else "") + " Confirm to change it.",
            "do": _body(r, to), "undo": _body(r, s["value"]), "open": "VibeControl"}      # do is None: the app opens the page; nothing is changed by RAJI itself

class DoIn(BaseModel):
    text: str = Field(min_length=3, max_length=200)

@router.post("/rji/do")
def do_it(b: DoIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    _door(db, u)
    if feature(db, u, "rjiDoIt") is not True: raise HTTPException(404, "Not available")
    return {"needsConfirm": True, **plan_setting(db, u, b.text)}
