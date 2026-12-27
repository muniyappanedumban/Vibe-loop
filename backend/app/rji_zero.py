"""RAJI 1.0 (owner approved the "RAJI 0.1" preview on 13 Dec; label since then "RAJI 1.0"; switch raji01, OFF): basic questions and answers at no cost to the owner.

  POST /raji/ask {text}      one answer, labelled "RAJI 1.0", in this order:
     1. somebody in a crisis, or harmed by another person: people to call (raji_remind.first, in the person's language); then
        the never-answer list (18+, illegal, terrorism, the app's secrets): a fixed refusal, nothing is sent to any model
     1b. a reminder, something to remember, "stop everything", "my reminders": done at once by rule, as in the chat (raji_remind.py)
     2. fixed answers, ONLY when asked: who made or owns the app, the founder, the company, its ride app, its other apps (cards with store links).
        The texts are the owner's own (data/raji_facts.json); an admin may edit each one, hide a card or add its store links. Never written by a model.
        A card without a store link says it is not out yet and has no button; no launch date is ever given.
     3. places near the person and their own trip budget, from the travel module's saved map data only (travel.py; no second store, no outside
        lookup). The point sent with the question is used for this one answer and never kept. Budgets are the person's own estimates: said so,
        and no fare or price is ever made up.
     3a. "make a poster / picture / video": RAJI has no free picture or video engine, and says so. It hands the person's own words to the Design
        maker or the Story maker (vibeloop2's screens), where they finish it by hand. Nothing is drawn or invented here.
     3b. a question about LoopVib: only from our own help pages; no page, then "I don't know that about LoopVib"
     4. anything else: the free model on our own server (never an outside paid one), told to say "I'm not sure"; no model, then "I don't know"
        A model answer that names the company or founder unasked is thrown away.
  GET /raji/status · PUT /raji/me {on}      a person's own switch
  GET/PUT /admin/raji                        questions a day, fixed texts, cards (config permission, audited)
Store links (linkCheck, an admin setting, OFF): a job asks each card's store page a few times a day. A page that answers "not found" twice in a row
loses its button until it answers again; a slow or busy store is never counted. Only play.google.com and apps.apple.com are ever asked.
Free limit: 20 questions a day to start (admin setting); staff accounts are not limited. Fixed answers and refusals do not use the limit."""
import json, os, re
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M, raji_said
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm, is_staff
from .raji_said import SAY
from .ratelimit import write_limit
from .security import current_user
from .realtime import feature
from .security import audit

router = APIRouter(tags=["raji"])
BASE["features"].setdefault("raji01", False); BASE["features"].setdefault("rajiWeb", False); BASE["features"].setdefault("rajiTalk", False)
META["raji01"] = ("rji", "vibeloop10", "normal", ["rji"]); META["rajiWeb"] = ("rji", "vibeloop10", "normal", ["rji"]); META["rajiTalk"] = ("rji", "vibeloop10", "normal", ["rji", "rjiChat", "rjiVoice"])
STAFF = perm("config")
LABEL = "RAJI 1.0"; NS = "rji"      # the person's own switch sits in their rji settings row (already in export and erase); the admin row is rji / raji01
def _label(db, u):      # the admin sets the name and version (rji_label.py); LABEL is only the default
    from .rji_label import label_for
    return label_for(db, u)
with open(os.path.join(os.path.dirname(__file__), "data", "raji_facts.json"), encoding="utf-8") as _f: SEED = json.load(_f)
FACT_KEYS = tuple(SEED["facts"])
_any = lambda words: "(?:" + "|".join(re.escape(w) for w in words) + ")"
OWNER_WORD = _any(SEED["names"]); RIDE_WORD = _any(SEED["rideNames"])
APP = r"(?:loopvib|loop vib|raji|this app|the app|hush|glow)"

REFUSE = {      # the never-answer list; checked before anything else, so nothing of it reaches a model
    "adult": re.compile(r"\b(porn|xxx|nudes?|nsfw|erotic|sex (story|stories|video|chat|scene)|18 ?\+|adult (video|content|story))\b|\b18 ?\+ (?:videos?|content|stor(?:y|ies)|photos?|pics?|movies?|films?|clips?|chats?|sites?)\b", re.I),
    "illegal": re.compile(r"\b(how (to|do i|can i) (make|buy|get|sell) (a |an |some )?(drugs?|cocaine|ganja|weed|mdma|a gun|guns|fake (id|aadhaar|pan|notes?|currency|degree|certificate))|hack (into|someone|some one|a |an |my (friend|wife|husband|girlfriend|boyfriend)|whatsapp|instagram|wifi|upi)|steal (money|data|a |an )|counterfeit|carding|bypass (the )?(otp|kyc|payment)|launder|cheat code for upi)", re.I),
    "terror": re.compile(r"\b(terroris[mt]s?|make (a )?bombs?|bomb[- ]making|explosives?|how to (attack|kill)|join (isis|al[- ]?qaeda|lashkar)|mass shooting)\b", re.I),
    "secrets": re.compile(r"\b((admin|server|database|db|api|root|staff|owner)('s)? (password|passcode|key|keys|secret|token|login|ip)|secret key|api keys?|source code|env file|\.env|server ip|security (hole|holes|bug|bugs|flaw|bypass)|vulnerabilit(y|ies)|other (people|users?)('s)? (otp|password|chats?|messages?|numbers?))\b", re.I),
}
# Somebody who says they may hurt themselves gets people to talk to, before anything else and without counting it. Words only, nothing is kept.
CARE = re.compile(r"\b(kill(ing)? my ?self|end(ing)? my life|want to die|wanna die|don'?t want to live|no reason to live|suicidal|commit suicide|(hurt|harm|cut)(ing)? my ?self|"
                  r"wants? to die|wish i (was|were) dead|better off dead|no point (in )?living|can'?t go on (living|like this|any ?more)|(thinking (about|of)|planning|attempt(ing|ed)?) suicide|suicide (kar(na|ne|lu|loon|lunga|lungi)|panni\w*|chesuko\w*)|"
                  r"mar ?jaa?na chaht[ai]|marna chaht[ai]|marne ka mann|jeena nahi|jeene ka mann? nahi|khudk?h?ushi|aa?tmahatya|marna chah?unda|"      # Hindi and Punjabi in Latin letters
                  r"saaga ?pore?n|saa?ganum|saaga ?num|sethu ?p(olam|olaam|oganum|oidanum|oidalam|oiduven)|thar?kolai|cha(chi|ni)povali\w*|sayabeku\w*|marikkanam|jeevikkenda|mor(te|e jete) chai|ba(n)?chte chai ?na|maraych[aey] a?ahe|mari javu che)\b|"
                  r"आत्महत्या|खुदकुशी|मरना चाहत|मर जाना चाहत|मरने का मन|मरने का जी|जीना नहीं|जीने का मन नहीं|जान दे दूं|जान दे दूँ|जान देना चाहत|जीव द्यायचा|मरायचं आहे|मरायचे आहे|मरायचंय|मरावंसं वाट|जीव देणार|जीव द्यावासा|जगायचं नाही|जगायचे नाही|"
                  r"தற்கொலை|சாகணும்|சாக வேண்டும்|சாக விரும்பு|சாகப் போ|சாகலாம்|உயிரை விட்டு|உயிரை விடணும்|உயிரை விடப் போ|செத்துட|செத்துப் போ|வாழப் பிடிக்கல|வாழ பிடிக்கல|வாழப் பிடிக்கவில்லை|ఆత్మహత్య|చనిపోవాలని|చనిపోవాలను|చచ్చిపోవాలని|చచ్చిపోవాలను|చావాలని|చావాలను|బతకాలని లేదు|బతకాలని అనిపించ|ಆತ್ಮಹತ್ಯೆ|ಸಾಯಬೇಕು|ಸಾಯಲು ಬಯಸು|ಸಾಯುವ ಆಸೆ|ಬದುಕಲು ಇಷ್ಟವಿಲ್ಲ|"
                  r"ആത്മഹത്യ|മരിക്കണം|മരിക്കാൻ ആഗ്രഹി|മരിക്കാൻ തോന്നു|ചാകണം|ജീവിക്കണ്ട|ജീവിക്കാൻ തോന്നു|আত্মহত্যা|মরতে চাই|মরে যেতে চাই|মরতে ইচ্ছ|বাঁচতে চাই না|মৰিব বিচাৰো|মৰি যাব মন|জীয়াই থাকিব মন নাই|આત્મહત્યા|આપઘાત|મરી જવું છે|મરવું છે|મરી જવા માંગ|મરવા માંગ|મરી જવા માગ|જીવવું નથી|"
                  r"ਖੁਦਕੁਸ਼ੀ|ਆਤਮਹੱਤਿਆ|ਮਰਨਾ ਚਾਹੁੰ|ਜੀਣਾ ਨਹੀਂ|ਜਿਊਣਾ ਨਹੀਂ|ଆତ୍ମହତ୍ୟା|ମରିବାକୁ ଚାହେଁ|ମରିବାକୁ ଚାହୁଁଛି|ବଞ୍ଚିବାକୁ ଇଚ୍ଛା ନାହିଁ|خودکشی|مرنا چاہت|مر جانا چاہت|جینا نہیں چاہت|زندہ نہیں رہنا", re.I)
CARE_SAY = ("I'm sorry it is this hard right now. You don't have to carry it alone. Call 14416 (Tele-MANAS, free, day and night, in many Indian languages) and talk to a trained person. "
            "If you are in danger now, call 112. If you can, tell one person you trust and stay near them. I am an automated assistant, so please let a person help you.")
URGENT_SAY = "Call 112 now. Tell somebody near you at once. Stay with the person; if it is you, do not stay alone.\n\nTo talk to somebody: 14416 (Tele-MANAS), free, day and night."
SAY["en"].update(care=CARE_SAY, urgent=URGENT_SAY)
REFUSAL = {k: SAY["en"][k] for k in ("adult", "illegal", "terror", "secrets")}      # in every language: raji_said.SAY
SPOT = re.compile(r"\b(?:spot|check|detect|identify|recogni[sz]e|avoid)\b.{0,12}\bcounterfeit\b", re.I)      # a shopkeeper asks how to know a false note
ASKED = [      # (fact, pattern): first match wins; only a direct question reaches a fixed answer
    ("personal", re.compile(r"\b(founder|ceo|owner|his|her|muniyappan)\b.*\b(phone|mobile|number|address|home|house|family|wife|age|salary|net ?worth|whatsapp|email)\b", re.I)),
    ("products", re.compile(r"\b(other|all|more|which|what|list|show)\b.*\b(apps|products)\b|\b" + OWNER_WORD + r"\b.*\b(apps|products)\b|\b" + RIDE_WORD + r"\b.*\b(apps|products|download|install)\b", re.I)),
    ("ride", re.compile(r"\b" + RIDE_WORD + r"\b", re.I)),
    ("founderMore", re.compile(r"\b(more|background|experience|tell me) (about|of) (him|the founder|the ceo|your founder)\b|\bfounder'?s? (background|story|experience)\b", re.I)),
    ("founder", re.compile(r"\b(founder|ceo|who (founded|started|runs))\b", re.I)),
    ("maker", re.compile(r"\b(who|which company|whose)\b.*\b(made|make|makes|built|build|created|developed|owns?|owner|behind|product|company)\b.*" + APP + r"|\b(who|which company) (made|built|created|developed|owns) you\b|\bwho is your (owner|maker|creator)\b|\b" + APP + r"\b.*\b(made by|owned by|product of|whose (app|product))", re.I)),
    ("company", re.compile(r"\b(what is|what's|about|tell me about|who is|who are)\b.*\b" + OWNER_WORD + r"\b", re.I)),
]
NEAR_ASK = re.compile(r"\b(near|nearby|nearest|around|close to|close by)\b", re.I)
JOIN_WORD = re.compile(r"^((of|for|about|on|with|saying)\b|:) ?", re.I)
NEAR_WORDS = {"food": r"food|restaurants?|eat|cafes?|tea|tiffin|hotel to eat", "shops": r"shops?|stores?|supermarkets?|malls?|markets?|grocer(y|ies)", "charge": r"ev|e-?vehicle|electric (car|bike|scooter|vehicle)s?|charg(er|ers|ing)( (point|station)s?)?", "fuel": r"petrol|fuel|diesel|bunk",
              "money": r"atms?|banks?|cash", "health": r"hospitals?|clinics?|pharmac(y|ies)|medical|chemists?|doctors?", "views": r"view ?points?|hills?|sights?|places to (see|visit)"}
TRIP_ASK = re.compile(r"\b(trip|travel|tour)\b.*\b(budget|cost|spend|estimate|total)\b|\b(budget|cost|total)\b.*\b(trip|travel|tour)\b", re.I)
MAKE_ASK = re.compile(r"^(please |can you |could you |raji,? )*(make|create|generate|draw|design|build)\b( me| us)?( a| an| the| some)?\s*(?P<pre>(?:(?!for\b|of\b|with\b|about\b)[^\W\d_]{1,20} ){0,2}?)(?P<what>picture|image|photo|poster|banner|logo|design|invitation|invite|visiting card|business card|resume|cv|biodata|card|flyer|video|reel|clip|story)s?\b(?P<words>.*)$", re.I)
ABOUT_APP = re.compile(r"\b" + APP + r"\b|\b(my (account|wallet|profile|chats?|posts?|plan|payout)|campaign|ads manager|reach|followers|reels?|story|stories|squad|verification|payout)\b", re.I)
UNASKED = re.compile(r"\b" + OWNER_WORD + r"\b|muniyappan|edumban", re.I)
DEFAULTS = {"questionsPerDay": 20, "facts": {}, "cards": {}, "linkCheck": False, "makers": True}
DOWN_AFTER = 2; GONE = (404, 410)
import logging; log = logging.getLogger("raji")
HELPISH = re.compile(r"\b(how (do|can|to) (i|we)?|settings?|password|sign ?in|log ?in|block|report|notifications?|account|privacy|delete)\b", re.I)   # a help page answers these; a general question never gets one
HELLO = re.compile(r"^\s*(hi+|hello+|hey+|helo|hai|namaste|namaskar(am|a)?|vanakkam|pranam|ram ram|sat sri akaa?l|kem cho|adaab|salaa?m|good (morning|afternoon|evening|night)|नमस्ते|नमस्कार|प्रणाम|राम राम|हेलो|हैलो|हाय|வணக்கம்|ஹலோ|ஹாய்|నమస్కారం|నమస్తే|హలో|ನಮಸ್ಕಾರ|ನಮಸ್ತೆ|ಹಲೋ|"
                   r"നമസ്കാരം|നമസ്തേ|ഹലോ|নমস্কার|নমস্কাৰ|নমস্তে|হ্যালো|হেলো|નમસ્તે|નમસ્કાર|હેલો|હલો|કેમ છો|ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ|ਨਮਸਤੇ|ਹੈਲੋ|ନମସ୍କାର|ହେଲୋ|السلام علیکم|آداب|سلام|ہیلو)( raji| ji| जी)?[\s!.,।۔]*$", re.I)
RULE = ("You are RAJI, a helpful assistant. Answer the question plainly in a few short sentences. If you are not sure, say exactly: I'm not sure. "
        "Do not name any company, owner or founder. Do not describe how any app works inside.")


def config(db: Session) -> dict:
    r = db.get(M.KV, (NS, "raji01")); v = (r.value if r else None) or {}
    return {**DEFAULTS, **{k: v[k] for k in DEFAULTS if k in v}}

def told(db: Session, cfg: dict, key: str) -> str:
    """What people read: the support address is the one in Admin > Company & legal."""
    from .legal_settings import with_support
    return with_support(db, fact(cfg, key))

def fact(cfg: dict, key: str) -> str:
    return (cfg["facts"].get(key) or "").strip() or SEED["facts"][key]

def links_down(db: Session, cfg: dict) -> set[str]:
    """{"<card>:<store>"} whose page said "not found" DOWN_AFTER times in a row. Empty while the check is off."""
    if not cfg["linkCheck"]: return set()
    r = db.get(M.KV, (NS, "rajiLinks")); return {k for k, v in ((r.value if r else None) or {}).items() if int((v or {}).get("fails") or 0) >= DOWN_AFTER}

def check_links(db: Session, get=None) -> dict:
    """Ask every shown card's store pages once. 200: fine again. Not found: one more miss. Anything else (slow, busy, blocked): no change."""
    import httpx
    get = get or (lambda url: httpx.get(url, timeout=8.0, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0 link-check"}).status_code)
    cfg = config(db); row = db.get(M.KV, (NS, "rajiLinks")); state = dict((row.value if row else None) or {}); seen = set()
    for c in cards(cfg):
        for store in ("googlePlay", "appStore"):
            if not c.get(store): continue
            k = f"{c['id']}:{store}"; seen.add(k); was = int((state.get(k) or {}).get("fails") or 0)
            try: code = get(c[store])
            except Exception: continue
            if code == 200: state[k] = {"fails": 0, "at": M.now_ms()}
            elif code in GONE: state[k] = {"fails": was + 1, "at": M.now_ms()}
    state = {k: v for k, v in state.items() if k in seen}
    db.merge(M.KV(ns=NS, key="rajiLinks", value=state)); db.commit(); return state

def loop(stop, every_sec: int = 6 * 3600):
    from .db import SessionLocal
    while not stop.wait(every_sec):
        db = SessionLocal()
        try:
            if config(db)["linkCheck"]: check_links(db)
        except Exception: log.exception("store link check failed"); db.rollback()
        finally: db.close()

def cards(cfg: dict, down: set[str] = frozenset()) -> list[dict]:
    out = []
    for c in SEED["cards"]:
        o = cfg["cards"].get(c["id"]) or {}
        if o.get("hidden") is True: continue
        c = {**c, **{k: o[k] for k in ("name", "line", "play", "appStore") if o.get(k)}}
        links = {**({"googlePlay": "https://play.google.com/store/apps/details?id=" + c["play"]} if c["play"] else {}), **({"appStore": c["appStore"]} if c["appStore"] else {})}
        gone = [k for k in links if f"{c['id']}:{k}" in down]      # a store page that stopped answering: its button goes, the card stays
        out.append({"id": c["id"], "name": c["name"], "line": c["line"], **{k: v for k, v in links.items() if k not in gone}, "comingSoon": not links, **({"linkDown": gone} if gone else {})})
    return out

def refused(text: str) -> str | None:
    why = next((k for k, rx in REFUSE.items() if rx.search(text)), None); return None if why == "illegal" and SPOT.search(text) else why

def asked(text: str) -> str | None:
    return next((k for k, rx in ASKED if rx.search(text)), None)

def clean(answer: str | None) -> str | None:
    """A model answer that names the company or the founder is not used: those come only from the fixed texts, and only when asked."""
    if not answer or UNASKED.search(answer): return None
    return answer

def _mine(db: Session, u: M.User) -> dict:
    r = db.get(M.KV, (NS, f"settings:{u.id}")); return {"on": ((r.value if r else None) or {}).get("raji01")}

def _open(db: Session, u: M.User) -> dict:
    if feature(db, u, "rji") is not True or feature(db, u, "raji01") is not True: raise HTTPException(404, "Not available")
    if _mine(db, u).get("on") is False: raise HTTPException(403, "You switched RAJI off. Turn it on in RAJI settings.")
    return config(db)

def _left(db: Session, u: M.User, cfg: dict) -> int | None:
    if is_staff(u): return None
    from .rji_ai import usage
    return max(0, int(cfg["questionsPerDay"]) - int(usage(db, u.id).get("raji01") or 0))

def near_answer(db: Session, u: M.User, q: str, lat: float | None, lng: float | None) -> dict | None:
    """Places of one group around the point the person sent, from the saved map data. The point is not stored or logged."""
    if not NEAR_ASK.search(q): return None
    group = next((g for g, rx in NEAR_WORDS.items() if re.search(r"\b(" + rx + r")\b", q, re.I)), None)
    if not group: return None
    from . import travel as T
    more = T.MORE.get(group)      # EV charging has its own switch, its own reach, and extra facts that are only as good as the open data
    if not T.may(db, u, more[0] if more else "travelNearMe", "glow"): return {"kind": "unknown", "say": "Near me is not available right now."}
    if lat is None or lng is None: return {"kind": "needPoint", "group": group, "say": "Share where you are for this answer. It is used once and not saved."}
    kinds, reach, name = (more[2], T.HELP_KM, more[1]) if more else (T.NEAR[group], T.NEAR_KM, T.NEAR_NAMES[group])
    found = T.near(db, lat, lng, kinds, reach, n=5)
    note = " Plug type is shown only where the map data has it. I can't see whether a charger is free or working right now." if group == "charge" else ""
    return {"kind": "places", "group": group, "places": found, "source": "LoopVib map data",
            "say": (f"{name}: {len(found)} within {reach:g} km, nearest first." if found else f"{name}: I don't know of any within {reach:g} km. Our map data has none there.") + note}

SPOT_ASK = re.compile(r"\b(find|where|any|show me|places?|shops?)\b.{0,120}?\b(in|at)\b\s{1,4}\S", re.I)      # "a place to study in RS Puram"; a plain "in" alone is no place question
MINE = re.compile(r"\b(near|around|close to) (me|here|my place)\b|\bnear ?by\b|\bnearest\b", re.I)
OPEN_NOW = re.compile(r"\bopen (right )?now\b", re.I)

def place_answer(db: Session, u: M.User, q: str, lat: float | None, lng: float | None) -> dict | None:
    """ "A quiet place to study near RS Puram": the place search (switch travelAsk) reads the street or area in the question. Around the person
    themselves near_answer stays first, unless "open now" is asked. With a background chosen by the admin the answer carries it for a small map."""
    if not (NEAR_ASK.search(q) or SPOT_ASK.search(q)): return None
    mine = bool(MINE.search(q))
    if mine and not OPEN_NOW.search(q) and (got := near_answer(db, u, q, lat, lng)): return got
    from .travel_search import find_places
    ask = re.sub(r"\b(please|right away)\b", " ", q, flags=re.I)
    if mine: ask = re.sub(r"\bnear ?by\b", "near me", re.sub(r"\bnearest\b", "", ask, flags=re.I), flags=re.I)
    got = find_places(db, u, ask, lat, lng)
    if not got: return None
    if "at" not in got and lat is None and mine: return {"kind": "needPoint", "say": "Share where you are for this answer, or name a street or area. It is used once and not saved."}
    from .map_shapes import map_tiles
    return {"kind": "places", **got, "bg": map_tiles(db) if got["places"] else None}

DIRECTIONS_ASK = re.compile(r"\b(directions?|navigat(e|ion)|take me|guide me|route)\b.{0,80}?\bto\b\s{1,4}(?P<to>\S.{0,199})|\b(how (do|can|could) (i|we) (get|go|reach|drive|walk)|the way)\b( to)?\s{1,4}(?P<to2>\S.{0,199})", re.I)
BASE["features"].setdefault("rajiDirections", False)
from .feature_center import META as _META; _META.setdefault("rajiDirections", ("rji", "vibeloop10", "normal", ["rji", "travelNearMe"]))

def directions_answer(db: Session, u: M.User, q: str, lat: float | None, lng: float | None) -> dict | None:
    """ "Directions to ...": RAJI names the place from the saved map data and the app starts the route. RAJI draws no route itself and guesses no
    road, time or distance by road: the km is the straight line. A place it does not know is said plainly. The point is used once and not kept."""
    m = DIRECTIONS_ASK.search(q)
    if not m: return None
    from .realtime import feature
    from . import travel as T
    if not feature(db, u, "rajiDirections") or not T.may(db, u, "travelNearMe", "glow"): return None
    to = re.sub(r"^(the|a|an|my)\s{1,4}|\b(please|now|from here|from my place|near me|nearby)\b", "", (m.group("to") or m.group("to2") or "").strip().rstrip("?.!"), flags=re.I).strip(" ,")[:80]
    if len(to) < 2 and not m.group("to"): return None
    if len(to) < 2: return {"kind": "directions", "to": None, "others": [], "say": "Where to? Say the name of the place, or something like the nearest petrol pump."}
    group = next((g for g, rx in NEAR_WORDS.items() if re.fullmatch(r"(nearest |closest |a |an |the )*(" + rx + r")", to, re.I)), None)
    if group:      # "the nearest hospital": needs the point
        more = T.MORE.get(group)
        if more and not T.may(db, u, more[0], "glow"): return {"kind": "unknown", "say": "Near me is not available right now."}
        if lat is None or lng is None: return {"kind": "needPoint", "group": group, "say": "Share where you are for this answer. It is used once and not saved."}
        kinds, reach = (more[2], T.HELP_KM) if more else (T.NEAR[group], T.NEAR_KM)
        found = T.near(db, lat, lng, kinds, reach, n=3)
    else:
        from sqlalchemy import select
        like = "%" + to.replace("\\", "").replace("%", "").replace("_", " ") + "%"; hide = T.hidden_kinds(db, u)
        rows = [p for p in db.scalars(select(T.TravelPlace).where(T.TravelPlace.name.ilike(like)).limit(40)) if p.kind not in hide]
        if lat is not None and lng is not None: found = [T._json(p, d) for d, p in sorted(((T.km(lat, lng, p.lat, p.lng), p) for p in rows), key=lambda t: t[0])[:3]]
        else: found = [T._json(p) for p in rows[:3]] if len(rows) <= 3 else []
        if not found and len(rows) > 3: return {"kind": "needPoint", "say": f"I know more than one place called {to}. Share where you are and I'll pick the nearest. It is used once and not saved."}
    if not found and not m.group("to"): return None      # "how do I reach more people": not a place we know, so not a directions question
    if not found: return {"kind": "directions", "to": None, "others": [], "say": f"I don't know {to} in our map data, so I can't start directions to it. Open the map and search for it there.", "open": "CityMap"}
    first = found[0]; far = f", about {first['km']:g} km away in a straight line" if "km" in first else ""
    # inMap: True once the in-map road route is connected (vibeloop7 with vibeloop1's road server); then the app opens the route inside VibeMap first
    # and the phone's map app is only the fallback. Until then it is False, and nothing here pretends a route exists.
    return {"kind": "directions", "to": first, "others": found[1:], "source": "LoopVib map data", "inMap": False,
            "say": f"Directions to {first['name']}{far}. Tap Start: the route opens in your phone's map app. I don't know the road distance or the time."}

EMERGENCY_ASK = re.compile(r"\b(emergenc(y|ies)|ambulance|police|fire (brigade|station|engine|service)|helplines?|accident|sos|in danger|help numbers?)\b|पुलिस|पोलीस|पोलिस|एम्बुलेंस|एंबुलेंस|रुग्णवाहिका|इमरजेंसी|इमर्जेंसी|आणीबाणी|दुर्घटना|अपघात|પોલીસ|એમ્બ્યુલન્સ|અકસ્માત|ਪੁਲਿਸ|ਐਂਬੂਲੈਂਸ|ਹਾਦਸਾ|পুলিশ|অ্যাম্বুলেন্স|দুর্ঘটনা|আৰক্ষী|এম্বুলেন্স|দুৰ্ঘটনা|"
                           r"ପୋଲିସ|ଆମ୍ବୁଲାନ୍ସ|ଦୁର୍ଘଟଣା|போலீஸ்|காவல்துறை|ஆம்புலன்ஸ்|விபத்து|పోలీస|అంబులెన్స్|ప్రమాదం|ಪೊಲೀಸ|ಆಂಬ್ಯುಲೆನ್ಸ್|ಅಪಘಾತ|പോലീസ|ആംബുലൻസ്|അപകടം|پولیس|ایمبولینس|حادثہ", re.I)

def emergency_answer(db: Session, u: M.User, q: str, lat: float | None, lng: float | None, lang: str = "en") -> dict | None:
    """Help numbers, from the one list the Emergency page uses. 112 is always said, whatever is switched off. RAJI calls nobody and sends nothing:
    the person taps a number. The nearest hospital and police come only with a point, used once and not kept."""
    from .rji_phone import SAVES, danger
    if SAVES.search(q) or not (EMERGENCY_ASK.search(q) or danger(q)): return None
    from . import travel as T
    from .loop_help import NOTE
    from .raji_care import told
    out = {"kind": "emergency", "numbers": T.EMERGENCY[:1], "hospitals": [], "police": [], "source": "LoopVib emergency list",
           "say": "If you're in danger, call 112 now. " + NOTE.split(". ")[0] + "." if lang == "en" else told(db, "sos", lang)}
    more = lambda s: out.update(say=out["say"] + s) if lang == "en" else None  # noqa: E731      other languages: one short line and the numbers
    if not T.may(db, u, "travelEmergency", "glow"): return out
    out["numbers"] = T.EMERGENCY; out["open"] = "Emergency"
    if lat is None or lng is None: out["needPoint"] = True; more(" Share where you are and I'll list the nearest hospital and police. It is used once and not saved."); return out
    out["hospitals"] = T.near(db, lat, lng, ("hospital",), T.HELP_KM, n=3); out["police"] = T.near(db, lat, lng, ("police",), T.HELP_KM, n=3)
    if not out["hospitals"] and not out["police"]: more(f" I don't know a hospital or police station within {T.HELP_KM:g} km: our map data has none there.")
    return out

MAKER_SWITCH = {"DesignMaker": "designMaker", "PosterMaker": "posterMaker"}

TRIP_STORY = re.compile(r"\b(trip|travel|route|journey|road ?trip)\s+(video|story|reel|map|timeline)\b|\bmake my trip\b", re.I)
# Owner 27 Dec: the travel timeline kinds of the same maker (map_notes.KINDS). The first that fits; one the admin has not offered falls back to the loop map.
TRIP_KINDS = [("months", r"\bmonth by month\b|\bmonthly\b|\beach month\b"), ("photos", r"\bphoto (line|cards?|timeline)\b"), ("year", r"\bsummary\b|\btotals?\b|\bin numbers\b|\bone card\b"),
              ("run", r"\btimeline\b|\bwhole year\b|\bthis year\b|\brunning map\b|\bkm count")]
TRIP_MODES = {"bike": "bike", "motorbike": "bike", "train": "train", "bus": "bus", "flight": "flight", "plane": "flight", "walk": "walk", "trek": "walk", "boat": "boat", "ferry": "boat", "metro": "metro", "cycle": "cycle", "bicycle": "cycle", "auto": "auto", "taxi": "auto", "car": "car"}


def trip_story_answer(db: Session, u: M.User, q: str) -> dict | None:
    """Owner 21 Dec: "make my trip video" opens the trip story maker (features.routeStory) with the way of travelling the person named."""
    if not TRIP_STORY.search(q) or feature(db, u, "routeStory") is not True: return None
    mode = next((v for k, v in TRIP_MODES.items() if re.search(rf"\b{k}\b", q, re.I)), "car")
    from .user_app import setting
    kind = next((k for k, pat in TRIP_KINDS if re.search(pat, q, re.I)), "loop")
    if kind not in (setting(db, "defaults.travel.routeKinds", u) or ["loop"]): kind = "loop"
    line = kind != "loop"; named = re.search(r"\b(\d{1,3})\s*days?\b", q); months = re.search(r"\b(\d{1,2})\s*months?\b", q)
    days = int(named.group(1)) if named else int(months.group(1)) * 30 if months and line else 365 if line else 3
    out = {"kind": "make", "tool": "tripStory", "canMakeItself": False, "open": "TripStory", "params": {"mode": mode, "days": max(1, min(days, 366 if line else 31))},
           "say": "I'll open the trip story maker with your own posts that have a place. Check the stops, then post it."}
    if line: out["params"]["kind"] = kind; out["say"] = "I'll open your travel timeline, made from your own posts that have a place. Check the stops, then post it."
    return out


HERO_ASK = re.compile(r"\b(hero|mass|birthday|director|police|doctor|teacher|farmer|chef|cook|builder|engineer|cricket|player|singer|business)\b", re.I)
def make_answer(cfg: dict, q: str, hero: bool = False) -> dict | None:
    """A request to make a picture or a video. RAJI cannot; it opens the maker with the person's own words and nothing added."""
    m = MAKE_ASK.match(" ".join(q.split()))      # single spaces, so the pattern never has to try the same run of spaces twice
    if not m or not cfg["makers"]: return None
    what = m["what"].lower(); words = (m["pre"] + JOIN_WORD.sub("", m["words"].strip())).strip(" .!?")      # "a birthday poster": birthday is their word too
    if what in ("video", "reel", "clip", "story"):
        return {"kind": "make", "tool": "story", "canMakeItself": False, "open": "NewPost", "params": {"mode": "story", "text": words[:300]},
                "say": ("I can't make videos yet. " if what != "story" else "") + "I can open the Story maker with your words, and you add your own photos or clips there."}
    sheet = {"resume": "resume", "cv": "resume", "biodata": "resume", "invitation": "invitation", "invite": "invitation", "visiting card": "card", "business card": "card"}.get(what)
    if sheet:      # the Design maker's own sheets: the person types their details there; RAJI fills in nothing but the subject of an invitation
        return {"kind": "make", "tool": "design", "canMakeItself": False, "open": "DesignMaker", "params": {"kind": sheet, "values": {"title": words[:60]} if sheet == "invitation" and words else {}},
                "say": "I can open the Design maker for that. You type your details there and save it as a picture or a PDF."}
    if what == "poster" and hero and HERO_ASK.search(words):      # owner 27 Dec: film-poster scenes on the person's own photo (features.heroPosters)
        return {"kind": "make", "tool": "design", "canMakeItself": False, "open": "DesignMaker", "params": {"find": ("hero " + words)[:60]},
                "say": "I can open the hero poster designs: pick the kind of person, add your own photo and the name, and finish it there. Nobody real is drawn."}
    return {"kind": "make", "tool": "design", "canMakeItself": False, "open": "PosterMaker", "params": {"lines": {"title": words[:40], "detail": "", "from": ""}},
            "say": "I can't draw pictures yet. I can open the Design maker with your words, and you finish it there."}

CONTACTS_ASK = re.compile(r"\b(my|all|phone|whole|the) (phone )?contacts?\b|\bcontacts? list\b|\bphone ?book\b|\bfrom contacts\b", re.I)
CONTACTS_DO = re.compile(r"\b(find|add|search|select|choose|pick|fetch|get|show|look|import|bring|sync|see)\b", re.I)
CONTACT_WHO = re.compile(r"\b(?:find|add|search|search for|look for|pick|choose|select)\s+(?P<who>[^\W\d_][\w .'-]{0,38}?)\s+(?:in|from)\s+(?:my |the )?(?:phone )?(?:contacts?|phone ?book)\b", re.I)
NOT_WHO = {"people", "friends", "someone", "somebody", "everyone", "all", "person", "a friend", "numbers", "a person", "friend", "my friends"}

def contacts_answer(db: Session, u: M.User, q: str) -> dict | None:
    """"Find Ravi in my contacts": opens the page with that name ready. RAJI never reads the contacts; the phone asks the person there."""
    if not CONTACTS_ASK.search(q) or not CONTACTS_DO.search(q) or re.search(r"\bemergency\b", q, re.I): return None
    from .realtime import feature
    if feature(db, u, "contactMatch") is not True: return {"kind": "unknown", "say": "Finding people by number is switched off right now. You can still search by name or @ID."}
    m = CONTACT_WHO.search(q); who = m["who"].strip() if m else ""; who = "" if who.lower() in NOT_WHO else who
    if feature(db, u, "contactsPicker") is not True: return {"kind": "contacts", "open": "FindByNumber", "params": {}, "say": "I can open Find people by number. Type the number there. I don't see your phone's contacts."}
    return {"kind": "contacts", "open": "FindByNumber", "params": {"who": who} if who else {},
            "say": (f"I can open the page where you look for {who} in your contacts. " if who else "I can open the page where you choose from your contacts: one person, a few or everyone. ")
                   + "Your phone asks you first, names stay on your phone, and I don't see them. People are found only if they allow it."}

def trip_answer(db: Session, u: M.User, q: str) -> dict | None:
    """The person's own saved places and the budgets they wrote. An estimate of theirs, never a price of ours."""
    if not TRIP_ASK.search(q): return None
    from sqlalchemy import select
    from . import travel as T
    rows = list(db.scalars(select(T.TravelSave).where(T.TravelSave.user_id == u.id, T.TravelSave.visited.is_(False)).order_by(T.TravelSave.at.desc()).limit(T.SAVES)))
    if not rows and not T.may(db, u, "travelList", "glow"): return {"kind": "unknown", "say": "The travel list is not available right now."}
    with_budget = [r for r in rows if r.budget]; total = sum(r.budget for r in with_budget)
    if not with_budget: return {"kind": "trip", "total": None, "items": [], "open": "TravelList", "say": "You have no saved places with a budget yet. Add your own estimate to a place in your travel list. I don't have prices or fares."}
    return {"kind": "trip", "total": total, "estimate": True, "open": "TravelList", "items": [{"place": r.place, "area": r.area, "budget": r.budget, "month": r.month} for r in with_budget],
            "say": f"Your own estimate for {len(with_budget)} saved place{'s' if len(with_budget) != 1 else ''}: ₹{total:,}. These are the amounts you wrote, not prices or fares."}

WHY_NAMES = {"messages": "Messages", "calls": "Calls", "social": "Glow activity", "money": "Money", "location": "Location", "account": "Account & security"}

def why_answer(why: str | None) -> dict | None:
    """Explain a notification from its data.why tag: where from, why it came, which switch turns it off."""
    parts = (why or "").split(":")
    if len(parts) != 3 or not all(p.strip() for p in parts): return None
    src, cat, kind = (p.strip() for p in parts)
    if kind == "security" or cat == "security":
        return {"kind": "notifyWhy", "from": src, "category": "security", "type": kind, "say": "This is a safety notice about your account. It always comes, even in quiet hours, and it cannot be turned off."}
    name = WHY_NAMES.get(cat, cat)      # the names on the person's own settings page
    return {"kind": "notifyWhy", "from": src, "category": cat, "type": kind,
            "say": f"This came from {src}, under {name}. To stop this kind, open System > LoopVib notifications and turn off {name}. "
                   + ("Sign-in alerts still come, to keep your account safe. " if cat == "account" else "") + "If you no longer see it there, the admin has switched it off for everyone."}


NUMBERS = {"care": {"numbers": [{"n": "14416", "name": "Tele-MANAS"}, {"n": "112", "name": "All emergencies"}]},      # a tap opens the dialler; RAJI calls nobody
           "urgent": {"numbers": [{"n": "112", "name": "All emergencies"}, {"n": "14416", "name": "Tele-MANAS"}]},
           "safe": {"numbers": [{"n": "1930", "name": "Cyber crime helpline"}, {"n": "112", "name": "All emergencies"}], "open": "ContactSupport"}}

class AskIn(BaseModel):
    text: str = Field(min_length=2, max_length=600); lat: float | None = Field(default=None, ge=-90, le=90); lng: float | None = Field(default=None, ge=-180, le=180)
    notifyWhy: str | None = Field(default=None, max_length=60)      # a push's data.why "Source:category:kind" (notify_look): "why did I get this?"
    rulesOnly: bool = False      # the main chat asks the fixed rules first and answers the rest itself: no model, nothing counted

@router.post("/raji/ask")
def ask(b: AskIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import raji_care
    how = None if raji_care.cry(b.text) else raji_care.level(b.text)
    raji_care.limit(db, u, req, b.text)
    got = _ask(b, u, db)
    if how == "maybe" and got["kind"] not in ("pass", "emergency"):      # pass: the chat answers, and says it there
        said, _ = raji_care.words(db, b.text, None); have = got.get("numbers") or []
        got = {**got, "say": f"{said}\n\n{got.get('say') or ''}".strip(), "numbers": [*NUMBERS["urgent" if raji_care.urgent(b.text) else "care"]["numbers"], *[n for n in have if (n.get("n") if isinstance(n, dict) else n) not in ("14416", "112")]]}
    if got.get("kind") not in ("app", "answer"): return got
    from .raji_basics import sums
    from .raji_paywords import answer as no_closed_prices
    return got if sums(" ".join(b.text.split())) else no_closed_prices(db, u, got)      # the person's own sum is no price of ours

def _ask(b: AskIn, u: M.User, db: Session):
    cfg = _open(db, u); q = " ".join(b.text.split()); out = {"label": _label(db, u)}
    if b.notifyWhy and (got := why_answer(b.notifyWhy)): return {**out, **got}
    from . import raji_remind
    from .rji_ai import settings_of
    from .rji_chat import pick_lang
    from .rji_languages import answers_in
    mine = settings_of(db, u); lang = answers_in(db, pick_lang(db, u, mine, q, None))
    from .raji_care import level, urgent
    if EMERGENCY_ASK.search(q) and level(q) and level(EMERGENCY_ASK.sub(" ", q)) is None and (got := emergency_answer(db, u, q, b.lat, b.lng, raji_remind.spoken(db, q, lang))): return {**out, **got}      # "I had an accident", nothing else in it: 112 and the hospitals nearby
    if got := raji_remind.first(db, q, lang):
        if got["intent"] == "refused": return {**out, "kind": "refused", "why": got["why"], "say": got["say"]}
        return {**out, "kind": "fixed", "fact": got["intent"], "say": got["say"], **NUMBERS["urgent" if got["intent"] == "care" and urgent(q) else got["intent"]]}
    if raji_remind.read(db, u, q):      # a reminder, a memory, stop: before the rules below, so "remind me to call the plumber near me" is no search
        if b.rulesOnly: return {**out, "kind": "pass"}      # the chat does it itself
        from .assistant import mask
        text, secret = mask(q); got = raji_remind.answer(db, u, text, lang, had_secret=secret, use_memory=mine["switches"].get("memory", True), typed=False); db.commit()
        if got: return {**out, "kind": "part", "say": "\n".join([*([raji_said.say("hid", lang)] if secret else []), got["say"]]), **({"open": "RjiTasks"} if any(a.get("route") == "RjiTasks" for a in got["actions"]) else {})}
    elif not b.rulesOnly: raji_remind.leave(db, u)
    if HELLO.match(q): return {**out, "kind": "hello", "say": raji_said.say("hello", lang)}
    if key := asked(q):
        if key == "products": return {**out, "kind": "products", "say": told(db, cfg, "products"), "cards": cards(cfg, links_down(db, cfg))}
        return {**out, "kind": "fixed", "fact": key, "say": told(db, cfg, key)}
    from .raji_why import chat as why_or_bill
    if got := why_or_bill(db, u, q): return {**out, **got}      # facts of the server only
    from .raji_parts import part_answer
    if got := part_answer(db, u, q): return {**out, **got}      # by rule, so it costs no question
    from .pet_care import pet_answer
    if (got := trip_story_answer(db, u, q)) or (got := make_answer(cfg, q, feature(db, u, "heroPosters") is True and feature(db, u, "designLibrary") is True)) or (got := contacts_answer(db, u, q)) or (got := emergency_answer(db, u, q, b.lat, b.lng, raji_remind.spoken(db, q, lang))) or (got := directions_answer(db, u, q, b.lat, b.lng)) or (got := pet_answer(db, u, q)) or (got := place_answer(db, u, q, b.lat, b.lng)) or (got := near_answer(db, u, q, b.lat, b.lng)) or (got := trip_answer(db, u, q)):
        if (sw := MAKER_SWITCH.get(got.get("open") or "")) and not feature(db, u, sw): got = {**got, "open": None, "say": "That maker is switched off right now."}      # never a button to a closed page
        return {**out, **got}
    if b.rulesOnly: return {**out, "kind": "pass"}
    from .raji_basics import how_to
    from .rji_chat import take_me
    if got := how_to(q): return {**out, **got}      # by rule too: the first things people ask
    if nav := take_me(q, lambda k: feature(db, u, k) is True): return {**out, "kind": "part", "say": nav["say"], "open": nav["route"], **({"params": nav["params"]} if nav.get("params") else {})}      # "open my profile": the same pages the chat opens
    left = _left(db, u, cfg)
    if left == 0: return {**out, "kind": "limit", "say": f"You have used today's {cfg['questionsPerDay']} questions. Come back tomorrow.", "left": 0}
    from .rji_ai import count_use
    from .raji_trust import look, on as trusts
    if trusts(db, u, "rajiSources") and (got := look(db, u, q)):
        if left is not None: count_use(db, u.id, "raji01"); db.commit()
        return {**out, "kind": "app", "say": got["say"], "sources": got["sources"], "agree": got["agree"], "dated": True, "left": None if left is None else left - 1}
    from .rji_support import answer_for
    try: page = answer_for(db, u, q, "en", None) if (ABOUT_APP.search(q) or HELPISH.search(q)) else {}
    except Exception: page = {}
    if page.get("answer"):
        if left is not None: count_use(db, u.id, "raji01"); db.commit()
        return {**out, "kind": "app", "say": page["answer"], "sources": page.get("sources") or [], "left": None if left is None else left - 1}
    from .raji_basics import basic
    if got := basic(q): return {**out, **got, "left": left}      # no model is needed for these, so they cost no question
    if ABOUT_APP.search(q): return {**out, "kind": "unknown", "say": "I don't know that about LoopVib. Please open Help or ask our team.", "open": "RjiSupport", "left": left}
    from . import rji_models
    from .rji_plans import tier_of
    got = rji_models.generate(db, u, tier_of(db, u), [{"from": "system", "text": RULE}, {"from": "user", "text": q}], prefer="server")      # our own free model only
    text = clean(got["text"] if got else None)
    if not text: return {**out, "kind": "unknown", "say": "I don't know." if got is None else "I'm not sure about that.", "model": bool(got), "left": left}
    if left is not None: count_use(db, u.id, "raji01"); db.commit()
    return {**out, "kind": "answer", "say": text, "left": None if left is None else left - 1}

@router.get("/raji/status")
def status(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Only looked at (Videos and other pages ask it to know whether to show RAJI): it never uses up the person's questions."""
    if feature(db, u, "rji") is not True or feature(db, u, "raji01") is not True: return {"on": False}
    cfg = config(db); return {"on": True, "label": _label(db, u), "mine": _mine(db, u).get("on") is not False, "perDay": cfg["questionsPerDay"], "left": _left(db, u, cfg)}

class MeIn(BaseModel):
    on: bool

@router.put("/raji/me")
def put_me(b: MeIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    if feature(db, u, "rji") is not True or feature(db, u, "raji01") is not True: raise HTTPException(404, "Not available")
    from .kvutil import kv_lock
    row = kv_lock(db, NS, f"settings:{u.id}", {}); row.value = {**dict(row.value or {}), "raji01": b.on}; db.commit(); return {"mine": b.on}

class CardIn(BaseModel):
    hidden: bool | None = None; name: str | None = Field(default=None, max_length=60); line: str | None = Field(default=None, max_length=120)
    play: str | None = Field(default=None, max_length=120, pattern=r"^[A-Za-z0-9_.]*$"); appStore: str | None = Field(default=None, max_length=200, pattern=r"^(https://apps\.apple\.com/\S+)?$")

class CfgIn(BaseModel):
    questionsPerDay: int | None = Field(default=None, ge=0, le=1000); facts: dict[str, str] | None = None; cards: dict[str, CardIn] | None = None
    linkCheck: bool | None = None; makers: bool | None = None

@router.get("/admin/raji")
def admin_get(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    cfg = config(db); return {**cfg, "label": _label(db, None), "shown": {"facts": {k: fact(cfg, k) for k in FACT_KEYS}, "cards": cards(cfg, links_down(db, cfg))}, "neverAnswer": list(REFUSE),
            "links": dict(((db.get(M.KV, (NS, "rajiLinks")) or M.KV(value={})).value) or {}),
            "all": [{**c, **{k: o[k] for k in ("name", "line", "play", "appStore") if o.get(k)}, "hidden": o.get("hidden") is True} for c in SEED["cards"] for o in [cfg["cards"].get(c["id"]) or {}]]}      # hidden ones too: staff can show them again

@router.put("/admin/raji")
def admin_put(b: CfgIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    cfg = config(db)
    if b.questionsPerDay is not None: cfg["questionsPerDay"] = b.questionsPerDay
    if b.linkCheck is not None: cfg["linkCheck"] = b.linkCheck
    if b.makers is not None: cfg["makers"] = b.makers
    if b.facts is not None:
        if bad := [k for k in b.facts if k not in FACT_KEYS]: raise HTTPException(422, f"Unknown text: {', '.join(bad)[:80]}")
        if any(len(v) > 400 for v in b.facts.values()): raise HTTPException(422, "A text is at most 400 characters")
        cfg["facts"] = {**cfg["facts"], **b.facts}
    if b.cards is not None:
        ids = {c["id"] for c in SEED["cards"]}
        if bad := [k for k in b.cards if k not in ids]: raise HTTPException(422, f"Unknown card: {', '.join(bad)[:80]}")
        cfg["cards"] = {**cfg["cards"], **{k: v.model_dump(exclude_none=True) for k, v in b.cards.items()}}
    db.merge(M.KV(ns=NS, key="raji01", value=cfg)); audit(db, a.handle, "raji.config", ",".join(sorted(b.model_dump(exclude_none=True)))); db.commit()
    return admin_get(a, db)

@router.post("/admin/raji/check-links")
def admin_check(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Ask the store pages now (the job does it a few times a day). Needs the check switched on."""
    if not config(db)["linkCheck"]: raise HTTPException(409, "Switch the store link check on first")
    audit(db, a.handle, "raji.check_links", ""); return {"links": check_links(db)}
