"""RAJI finds what a person wants (page 99: "RAJI request sorter 1.0"). LoopVib's own small sorter: 13 topics from English, Tamil, Hindi and mixed typing.
The fixed rules of rji_chat always speak first; this is asked only for what no rule knew. features.ai_raji_topic, OFF; the versions, the gate and the way back are ai.py's.

How sure: at 45 of 100 or more RAJI says the topic and its steps; under that it shows the three nearest topics as buttons (UNSURE).
It never decides about safety, money or something being deleted: careful() keeps such a text away from it, and the topics money, account and help only
lead to the pages where the fixed rules and people answer. It opens nothing and does nothing: every step waits for the person.
How good it is, said the same way in the admin: made from 240 starter lines, 56 of 65 unseen lines right, 58 of 100 in the stricter test. It gets better only with
real lines, and those come only from people who give one (rajiTopicLines, OFF): POST /raji/topics/lines keeps ONE sentence after a yes for that sentence.
  GET/POST/DELETE /raji/topics/lines          the sentences I gave, give one (first the exact words that would be kept come back, then yes + shown), take all back. GET and DELETE are open while the part is off
  GET    /admin/raji/topics                   how good, which version is live, what it waits for
  POST   /admin/raji/topics/starter           the starter version onto the list of versions (not live: "Put live" does that)
  POST   /admin/raji/topics/try {text}        what it would say; nothing is stored"""
import functools, hashlib, json, math, os, re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import ai, models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .raji_mind_words import mine, tr
from .security import audit, current_user

router = APIRouter(tags=["raji-topics"])
STAFF = perm("config")
NAME, SURE, LONGEST = "raji_topic", 0.45, 400
NS, LINES = "rji", "topiclines"
NEED_LINES, NEED_PEOPLE, MINE = 300, 30, 200
FILE = os.path.join(os.path.dirname(__file__), "data", "raji_topics.json")
QUALITY = {"madeFrom": 240, "unseenRight": 56, "unseenOf": 65, "strictPer100": 58, "note": "Measured when it was made, on 240 starter lines and not on real ones."}
META["rajiTopicLines"] = ("rji", "vibeloop15", "normal", ["rji", "rjiChat"]); BASE["features"].setdefault("rajiTopicLines", False)

# ---------------------------------------------------------------- the sorter itself: the same numbers as the page (sortIt in its app.js; tests/test_raji_topics.py)
_WS = " \t\n\r\x0b\x0c\xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"      # what a browser calls a space
TOKEN, LINK, DIGITS, SPACE = re.compile(rf"[^{_WS}]+"), re.compile(r"https?://.+", re.S), re.compile(r"[0-9]{4,}"), re.compile(rf"[{_WS}]+")
# what a sentence given to learn from may not hold: (what is said to the person, pattern). Read after the digits of every Indian script became 0-9.
PRIVATE = [("a number", re.compile(r"(?:\d[\s\-.,/()]*){5,}|\b(?:zero|one|two|three|four|five|six|seven|eight|nine|double|triple|ek|do|teen|char|paanch|onnu|rendu|moonu|naalu|anju)(?:[\s,.-]+(?:zero|one|two|three|four|five|six|seven|eight|nine|double|triple|ek|do|teen|char|paanch|onnu|rendu|moonu|naalu|anju)){4,}\b", re.I)),
           ("a link or an address on the internet", re.compile(r"https?:|\bwww\b|@|\b[\w-]{2,}\.(?:com|in|org|net|io|co|me|app|xyz|info|biz|shop|gov|edu|ly|link)\b|\bat\s+\S+\s*(?:\.|dot)\s*\w+|\bdot\s+(?:com|in|org|net|co)\b|\b(?:gmail|yahoo|hotmail|outlook|rediff\w*)\b|डॉट|जीमेल|டாட்|ஜிமெயில்", re.I)),
           ("a name", re.compile(r"\b(?:my|his|her|their|our) (?:\w+ )?names?\b|\b(?:name is|named|called|i am called|this is) [a-z]|\b(?:mera|meri|mere|iska|uska|unka) naam\b|\bnaam hai\b|\b(?:en|enoda|ennoda|avan|aval|avar) p[ey]+[ay]*r\b|\b(?:mr|mrs|miss|dr|shri|smt|thiru|selvi)\b\.? ?[a-z]|नाम (?:है|हैं)|(?:मेरा|मेरी|उसका|उसकी|उनका) नाम|पेयर|பெயர்|பேரு|பேர்", re.I)),
           ("a place where somebody lives", re.compile(r"\b(?:street|st\.|road|rd\.|lane|nagar|colony|avenue|apartment|apts?|flat|house|door|plot|sector|block|floor|villa|village|district|taluk|pin ?code|postcode|landmark|address|near the|opposite|gali|mohalla|makaan?|ghar|pata|theru|salai|veedu|vilaasam|mugavari|i live|we live|lives? (?:in|at|near)|rehta|rehti|staying at)\b|गली|सड़क|मार्ग|नगर|कॉलोनी|मकान|मोहल्ला|पता|घर|गाँव|गांव|ज़िला|जिला|रहता|रहती|தெரு|சாலை|நகர்|வீடு|வீட்ட|முகவரி|கிராம|மாவட்ட|வசிக்", re.I)),
           ("something about health", re.compile(r"\b(?:hiv|aids|cancer|tumou?r|diabet\w*|sugar level|blood|bp|covid|corona|tb|asthma|heart|kidney|liver|stroke|epilep\w*|thyroid|depress\w*|anxiety|bipolar|autis\w*|therap\w*|psych\w*|pregnan\w*|abortion|miscarr\w*|periods?|menstru\w*|disease|illness|sick|ill|fever|pain|infection|disab\w*|surgery|operation|medicine|medication|tablets?|pills?|doctor|hospital|clinic|patient|std|sti|ivf|infertil\w*|bimari|bimaar|beemar\w*|dawai?|dava|ilaj|noi|udambu|marunthu|marundhu|maruthuva\w*|karpp?am)\b|एचआईवी|एड्स|कैंसर|मधुमेह|शुगर|बीमार|रोग|दवा|अस्पताल|डॉक्टर|गर्भ|बुखार|दर्द|इलाज|எச்ஐவி|எய்ட்ஸ்|புற்றுநோய்|கேன்சர்|சர்க்கரை|நோய்|மருந்து|மருத்துவ|டாக்டர்|கர்ப்ப|காய்ச்சல்|வலி|உடம்பு", re.I))]

def private(text: str) -> str | None:
    """Why a sentence is not kept to learn from, or None. In doubt it is not kept: a sorter needs plain wishes, not facts about somebody."""
    import unicodedata
    t = "".join(str(unicodedata.digit(c)) if c.isdigit() and unicodedata.digit(c, None) is not None else c for c in unicodedata.normalize("NFKC", text or ""))
    return next((why for why, rx in PRIVATE if rx.search(t)), None)

def as_kept(text: str) -> str:
    """Exactly what is stored: small letters and no digit at all."""
    return re.sub(r"\d+", "number", plain(text)) if not private(text) else ""

def _links(m) -> str: x = m[0]; return " link " if "@" in x[1:-1] else LINK.sub(" link ", x)      # word by word, so a long text is never slow

def plain(text: str) -> str:
    """Small letters, no link, no e-mail address, no number of four digits or more. This is also all that is kept of a sentence somebody gives."""
    import unicodedata
    t = unicodedata.normalize("NFC", (text or "")[:LONGEST]).lower()
    return SPACE.sub(" ", DIGITS.sub(" number ", TOKEN.sub(_links, t))).strip(" ")

def parts(text: str) -> list[str]:
    t = plain(text); s = f" {t} "; out: dict = {}
    for n in (2, 3, 4):
        for i in range(len(s) - n + 1): out[s[i:i + n]] = 1
    w = t.split(" ")
    for i, x in enumerate(w):
        out["w:" + x] = 1
        if i: out[f"p:{w[i - 1]}_{x}"] = 1
    return list(out)

@functools.lru_cache(maxsize=4)
def _read(blob: bytes) -> tuple:
    d = json.loads(blob); n = len(d["names"])
    if len(d["w"]) != n * len(d["k"]) or len(d["b"]) != n: raise ValueError("the sorter's file is not whole")
    return tuple(d["names"]), tuple(d["b"]), {k: [(ord(c) - 356) / 40 for c in d["w"][i * n:i * n + n]] for i, k in enumerate(d["k"])}

def predict(blob: bytes, text: str) -> list[tuple[str, float]]:
    """Every topic with how sure, the nearest first."""
    names, b, k = _read(blob); P = parts(text); z = list(b); q = math.sqrt(len(P) or 1)
    for p in P:
        if (w := k.get(p)) is not None:
            for j, v in enumerate(w): z[j] += v / q
    m = max(z); e = [math.exp(v - m) for v in z]; u = sum(e)
    return sorted(((n, x / u) for n, x in zip(names, e)), key=lambda x: -x[1])

def starter() -> bytes:
    with open(FILE, "rb") as f: return f.read()

def score(blob: bytes, held: list) -> float: return sum(predict(blob, r["x"])[0][0] == r["y"] for r in held) / len(held) if held else 0.0

def given(db: Session) -> list[dict]:
    """The sentences people gave, only of those a small sorter may learn from (ai.agrees: 18 or over, not switched off, not gone)."""
    from .realtime import feature
    if feature(db, None, "rajiTopicLines") is not True: return []      # off: nothing given is used
    rows = [(r.key.split(":", 1)[1], (r.value or {}).get("items") or []) for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like(f"{LINES}:%")))]
    ok = ai.agreeing(db, [u for u, _ in rows])
    return [{"x": i["text"], "y": i["topic"], "by": u, "source": "given"} for u, items in rows if u in ok for i in items if i.get("topic") in SAY]

def build(db: Session) -> tuple[list, list]:
    rows = given(db); people = len({r["by"] for r in rows})
    if len(rows) < NEED_LINES or people < NEED_PEOPLE: return [], []      # too few: train says so
    aside = lambda r: int(hashlib.sha256(r["x"].encode()).hexdigest(), 16) % 5 == 0      # by the words, so the same sentence is never on both sides
    return [r for r in rows if not aside(r)], [r for r in rows if aside(r)]

def train(rows: list) -> bytes:
    """Goes on from the starter version: word parts seen twice or more are added, every sentence moves the numbers a little."""
    if not rows: raise HTTPException(409, f"It waits for real sentences, given with a yes: {NEED_LINES} from {NEED_PEOPLE} people")
    import numpy as np
    d = json.loads(starter()); names = d["names"]; keys = list(d["k"]); n = len(names); seen: dict = {}; at = {k: i for i, k in enumerate(keys)}; have = [(parts(r["x"]), names.index(r["y"])) for r in rows]
    for p, _ in have:
        for x in p: seen[x] = seen.get(x, 0) + 1
    for x, c in seen.items():
        if c > 1 and x not in at and len(keys) < 20_000: at[x] = len(keys); keys.append(x)
    W = np.zeros((len(keys), n)); W[:len(d["k"])] = (np.array([ord(c) for c in d["w"]]).reshape(-1, n) - 356) / 40; b = np.array(d["b"], dtype=float)
    data = [(np.array([at[x] for x in p if x in at], dtype=int), math.sqrt(len(p) or 1), y) for p, y in have]; order = np.random.default_rng(7)
    for turn in range(8):
        for i in order.permutation(len(data)):
            ix, q, y = data[i]; z = b + W[ix].sum(0) / q; e = np.exp(z - z.max()); g = e / e.sum(); g[y] -= 1; step = 0.5 / (1 + turn)
            W[ix] -= step * g / q; b -= step * 0.1 * g
    w = np.clip(np.rint(W * 40), -200, 600).astype(int) + 356
    return json.dumps({"names": names, "b": [round(float(x), 4) for x in b], "k": keys, "w": "".join(map(chr, w.ravel()))}, ensure_ascii=False, separators=(",", ":")).encode()

ai.register(ai.Spec(NAME, ("glow",), 0.55, lambda x: [], build, train, predict, score))
META["ai_raji_topic"] = ("rji", "vibeloop15", "normal", ["rji", "rjiChat"])

# ---------------------------------------------------------------- the 13 topics, who takes them and their steps
SAY = {"make_film": "Make a film", "make_picture": "Make or change a picture", "write": "Write something", "voice": "Work with voice", "translate": "Translate", "publish": "Post or plan", "advert": "Make an advert",
       "numbers": "Show numbers", "festival": "Something for a festival", "avatar": "Change an avatar", "money": "Bill or payment", "account": "Account", "help": "Get help"}
HELP = {"make_film": "Film helper", "make_picture": "Picture helper", "write": "Writing helper", "voice": "Voice helper", "translate": "Writing helper", "publish": "Post helper", "advert": "Advert helper", "numbers": "Numbers helper",
        "festival": "Festival helper", "avatar": "Avatar helper", "money": "Support helper", "account": "Support helper", "help": "Support helper"}
HANDED = ("money", "account", "help")      # the fixed rules and people answer these; the sorter only shows where
# step: (name, what it does, do, page, the switches it stands on). do: page = the person does it there; time = the person says when and who sees it; write, check, post = RAJI, and post always asks first
STEPS = {"film": ("Photos to film", "Your photos with camera moves, voice and music", "page", "StudioHub", ()), "captions": ("Words under the video", "Writes what is said under the picture", "page", "StudioHub", ("autoCaptions",)),
         "hook": ("Three first seconds", "A plan with a strong start", "page", "RjiCreate", ("rjiVideo",)), "cut": ("Take the background away", "Cuts the person or thing out", "page", "PhotoMaker", ("photoMaker",)),
         "picture": ("Make the picture", "Words, colours and your own photo", "page", "StudioHub", ()), "write": ("First draft", "RAJI writes from your words only", "write", None, ("rjiSocial",)),
         "translate": ("Translate it", "Into the language you choose", "page", "RjiWrite", ("rjiAssist", "rjiTranslate")), "voice": ("Clean the voice", "Less noise, clear words", "page", "StudioHub", ()),
         "check": ("Check the words", "Links, phone numbers, secrets and rude words", "check", None, ()), "time": ("Choose the time and the people", "Now, or a day and an hour, and who sees it", "time", None, ()),
         "post": ("Post it", "Stops here and asks you first", "post", None, ("rjiSocial",)), "campaign": ("Make the advert", "A draft with its words, people and days", "page", "RjiAds", ("rjiAds", "adsManagerApp")),
         "advert_words": ("Words for the advert", "RAJI writes from your words only", "write", None, ("rjiSocial",)), "send_advert": ("Send it to be checked", "You send it yourself in Ads Manager. RAJI never spends", "page", "Business", ("ads",)),
         "numbers": ("Your numbers", "What was counted, day by day", "page", "CreatorInsights", ("insights",)), "festival": ("The festival and its days", "Ready plans by state", "page", "FestivalPlanner", ("adsFestival",)),
         "avatar": ("Your picture", "Change it on your profile", "page", "EditProfile", ()), "pages": ("Read the help page", "RAJI finds the right page", "page", "RjiSupport", ("rjiSupport",)), "person": ("A person of our team", "They answer in your request", "page", "ContactSupport", ())}
PLAN = {"make_film": ("film", "captions", "hook", "write", "check"), "make_picture": ("cut", "picture", "check"), "write": ("write", "check"), "voice": ("voice", "captions"), "translate": ("translate", "check"), "publish": ("write", "check", "time", "post"),
        "advert": ("advert_words", "check", "campaign", "send_advert"), "numbers": ("numbers",), "festival": ("festival", "write", "picture", "check"), "avatar": ("avatar",), "money": ("person",), "account": ("person",), "help": ("pages", "person")}
# safety, money and things that go away: the fixed rules only, whatever the sorter thinks
# Something that goes away, in every spelling, near a thing of the person's: never a topic and never a plan. "Take the background away" is not that and is taken out first.
_EDIT = r"(?:back ?ground|bg|noise|watermark|shadow|blur|spots?|scratch\w*|object|logo|echo|hiss|wind|silence|hashtags?|बैकग्राउंड|पृष्ठभूमि|शोर|आवाज़?|பின்னணி[^ ]*|பின்புல[^ ]*|சத்த\w*|இரைச்சல்\w*)"
_AWAY = r"(?:d[ei]?l+[ei]*t(?!a\b)\w*|det[ei]+l\w*|erase\w*|wipe\w*|trash\w*|unpublish\w*|unsend\w*|rem[ou]+v\w*|tak\w* (?:[^ ]+ ){0,4}down|take (?:it|this|that|them) off|taken down|get rid of|hat[ha]+\w*|h[ae]ta?(?:o|do|na|de|yo|iye)\w*|mit[a]+\w*|azhi\w*|alichu\w*|neekk?[iu]\w*|हटा[^ ]*|मिटा[^ ]*|डिली?ट[^ ]*|டெலிட்[^ ]*|டிலீட்[^ ]*|அழி[^ ]*|அழிச்[^ ]*|நீக்[^ ]*)"
_EDITS = re.compile(rf"(?<!\w)(?:{_EDIT}(?: (?:ko|ka|ke|ai|se|को|का|के))? {_AWAY}|{_AWAY}(?: (?:the|this|my|all|its|any))* {_EDIT})(?!\w)", re.I)
_GONE = re.compile(rf"(?<!\w){_AWAY}(?!\w)", re.I)
_MINE = r"(?:vi?de?o\w*|vids?|reels?|films?|clips?|photos?|pics?|pictures?|images?|posts?|stor(?:y|ies)|status|chats?|messages?|msgs?|accounts?|acct|profiles?|ids?|comments?|albums?|वी?डि?यो[^ ]*|फ़?ोटो[^ ]*|फोटो[^ ]*|पोस्ट[^ ]*|रील[^ ]*|स्टोरी|चैट[^ ]*|अकाउंट[^ ]*|खाता|मैसेज[^ ]*|வீடியோ[^ ]*|போட்டோ[^ ]*|புகைப்பட[^ ]*|படத்த?[^ ]*|போஸ்ட்[^ ]*|பதிவ[^ ]*|ரீல்[^ ]*|ஸ்டோரி[^ ]*|சாட்[^ ]*|கணக்[^ ]*|அக்கவுண்ட்[^ ]*)"
_TAKE = r"(?:ed(?:u)?th[ui]+\w*|th?[uo]+kk?[iu]\w*|nik[a]+l\w*|uda ?(?:do|de|dena|na)|tak(?:e|en|ing) away|throw away|எடுத்[^ ]*|எடுங்க[^ ]*|தூக்கி[^ ]*|தூக்கு[^ ]*|निकाल[^ ]*|उड़ा[^ ]*)"      # can also mean something else, so only near the thing
_NEAR = re.compile(rf"(?<!\w)(?:{_MINE}(?: [^ ]+){{0,4}} {_TAKE}|{_TAKE}(?: [^ ]+){{0,3}} {_MINE})(?!\w)", re.I)
def goes_away(text: str) -> bool:
    import unicodedata
    t = " ".join("".join(c if unicodedata.category(c)[0] in "LMN" else " " for c in unicodedata.normalize("NFC", text or "").lower()).split()); t = _EDITS.sub(" # ", t)
    return bool(_GONE.search(t) or _NEAR.search(t))

CAREFUL = re.compile(r"\b(?:deactivate|close my|remove (?:my |the )?(?:account|profile|chats?|messages?|posts?|data)|account (?:hata|band|delete)\w*|otp|pin|cvv|password|passcode|pay|paid|payments?|refunds?|money|paisa|paise|rupees?|panam|upi|bank|transfer|withdraw\w*|deposit|loan|salary|"
                     r"suicide|kill|die|hurt|harm|abuse\w*|threat\w*|blackmail\w*|harass\w*|rape|beat(?:ing)? me|unsafe|danger|police|emergency|fraud|scam\w*|hack\w*|stolen|marna|mar dunga|bachao|kaapathu|kapathunga)\b"
                     r"|₹|पैसा|पैसे|भुगतान|हटा दो खाता|पुलिस|बचाओ|खतरा|धमकी|பணம்|காப்பாற்ற|மிரட்ட|போலீஸ்|கடவுச்சொல்", re.I)

def careful(text: str) -> bool:
    from .raji_care import level
    from .raji_remind import _victim
    return bool(CAREFUL.search(text or "") or goes_away(text) or _victim(text or "") or level(text or ""))

def steps_of(db: Session, u: M.User, topic: str, lang: str = "en") -> list[dict]:
    """The steps of a topic with what each needs. A step whose part is off for this person has no page to open and says so."""
    from .realtime import feature
    out = []
    for i in PLAN[topic]:
        name, line, do, page, need = STEPS[i]; on = all(feature(db, u, k) is True for k in need)
        out.append({"id": i, "name": tr(lang, name), "line": tr(lang, line), "do": do, "on": on, "asks": do == "post", **({"open": page} if page and on else {})})
    return out

def topic_answer(db: Session, u: M.User, text: str, picked: str | None = None, lang: str = "en") -> dict | None:
    """None: off, or not for the sorter. kind plan: sure (or the person picked it), with helper and steps. kind unsure: three buttons. kind hand: a page where rules and people answer."""
    if not ai.on(db, u, NAME, "glow") or not ai.agrees(u) or careful(text): return None
    got = ai.answer(db, NAME, "glow", text, u)
    if not got: return None      # no version is live yet
    top, sure = (picked, 1.0) if picked in SAY else got[0]
    if sure < SURE:
        near = [n for n, _ in got[:3]]
        return {"kind": "unsure", "say": tr(lang, "I am not sure what you mean. Is it one of these?"), "actions": [{"label": tr(lang, SAY[n]), "topic": n} for n in near], "topic": {"near": near}}
    st = steps_of(db, u, top, lang); first = next((s for s in st if s.get("open")), None)
    card = {"key": top, "steps": [{k: s[k] for k in ("id", "name", "line", "on", "asks")} for s in st], "picked": picked == top}
    if top in HANDED: return {"kind": "hand", "say": tr(lang, "{x}. Our help pages and our team answer this; I decide nothing here.", x=tr(lang, SAY[top])), "topic": card, "actions": [{"label": s["name"], "route": s["open"]} for s in st if s.get("open")]}
    lines = "\n".join(f"{i}. {s['name']}" + (tr(lang, " (I ask you first)") if s["asks"] else "") + ("" if s["on"] else tr(lang, " (not open yet)")) for i, s in enumerate(st, 1))
    from .realtime import feature
    acts = [{"label": tr(lang, "Make my plan"), "route": "RajiCrew", "params": {"tab": "plans", "wish": text[:300], "topic": top}}] if feature(db, u, "rajiPlan") is True else [{"label": first["name"], "route": first["open"]}] if first else []
    return {"kind": "plan", "say": tr(lang, "{t}. {h} takes this.", t=tr(lang, SAY[top]), h=tr(lang, HELP[top])) + f"\n{lines}", "topic": card, "actions": acts}

# ---------------------------------------------------------------- one sentence, given with a yes
def _lines_on(db: Session, u: M.User) -> None:
    from .realtime import feature
    from .rji_ai import on_for
    if not on_for(db, u) or feature(db, u, "rajiTopicLines") is not True: raise HTTPException(404, "Not available")

class LineIn(BaseModel):
    text: str = Field(min_length=3, max_length=LONGEST); topic: str = Field(max_length=20); yes: bool = False; shown: str | None = Field(default=None, max_length=LONGEST)      # the words as they were shown before the yes

def _own(db: Session, u: M.User) -> dict:
    from .realtime import feature
    r = db.get(M.KV, (NS, f"{LINES}:{u.id}")); g = mine(db, u); return {"on": feature(db, u, "rajiTopicLines") is True, "items": (r.value or {}).get("items") or [] if r else [], "most": MINE, "topics": {k: tr(g, v) for k, v in SAY.items()}}

@router.get("/raji/topics/lines")
def my_lines(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always open, also while the part is off: everybody can see what they gave."""
    return _own(db, u)

@router.post("/raji/topics/lines")
def give(b: LineIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .assistant import mask
    _lines_on(db, u)
    if b.topic not in SAY: raise HTTPException(422, "Pick one of the topics")
    if not ai.agrees(u): raise HTTPException(403, "RAJI learns only from people of 18 and over who keep RAJI on")
    g = mine(db, u); _, secret = mask(b.text); why = "money, safety or a secret" if secret or careful(b.text) else private(b.text); t = as_kept(b.text)
    if why or len(t) < 3: raise HTTPException(422, tr(g, "RAJI doesn't keep this sentence. It holds something private: {x}.", x=tr(g, why or "a number")))
    if b.yes is not True or b.shown != t: return {**_own(db, u), "would": t}      # first the exact words, then the yes for them; nothing was kept
    row = kv_lock(db, NS, f"{LINES}:{u.id}", {"items": []}); items = [x for x in (row.value or {}).get("items") or [] if x["text"] != t]
    row.value = {"items": [{"text": t, "topic": b.topic, "at": M.now_ms()}, *items][:MINE]}; audit(db, u.handle, "raji.line.given", b.topic); db.commit(); return _own(db, u)

@router.delete("/raji/topics/lines")
def take_back(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always open, also while the part is off: what somebody gave they can take back."""
    row = kv_lock(db, NS, f"{LINES}:{u.id}", {"items": []}); n = len((row.value or {}).get("items") or []); row.value = {"items": []}
    audit(db, u.handle, "raji.line.back", str(n)); db.commit(); return {"items": [], "taken": n, "note": tr(mine(db, u), "Taken back. A version of RAJI that already learned from them keeps what it learned; the next one learns without them.") if n else None}

# ---------------------------------------------------------------- admin
def tickets_status(db: Session) -> dict:
    """Sorting requests to the right team: key words (support_desk.route) and the suggestion on the phone (ticketCategory). The trained one was refused, and says what it waits for."""
    n = int(db.scalar(select(func.count()).select_from(M.Ticket).where(M.Ticket.status.in_(("actioned", "closed")))) or 0)
    return {"now": "key words", "trained": "refused", "per100": 44, "solved": n, "note": "Waits for real tickets: 300 solved ones whose writers said yes to learning from them. Until then the key words choose the team."}

@router.get("/admin/raji/topics")
def desk(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    rows = given(db); live = ai.active(db, NAME, "glow"); had = db.scalar(select(func.count()).select_from(M.AiModel).where(M.AiModel.name == NAME)) or 0
    return {"switches": ["ai_raji_topic", "rajiTopicLines"], "topics": SAY, "helpers": HELP, "sure": round(SURE * 100), "quality": QUALITY, "live": live.version if live else None, "listed": int(had), "lines": len(rows), "people": len({r["by"] for r in rows}),
            "needLines": NEED_LINES, "needPeople": NEED_PEOPLE, "tickets": tickets_status(db)}

@router.post("/admin/raji/topics/starter")
def add_starter(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    blob = starter(); sha = hashlib.sha256(blob).hexdigest(); kv_lock(db, NS, "topics:starter", {})
    if m := db.scalar(select(M.AiModel).where(M.AiModel.name == NAME, M.AiModel.sha256 == sha)): db.rollback(); return ai.mj(m)
    v = (db.scalar(select(func.max(M.AiModel.version)).where(M.AiModel.name == NAME)) or 0) + 1
    ms = ai._p95(ai.SPECS[NAME], blob, ["make a video from my photos", "meri photo ka background hatao", "பொங்கல் வாழ்த்து அட்டை செய்"])
    m = M.AiModel(name=NAME, version=v, mode="glow", status="candidate", blob=blob, sha256=sha, trained_by="page 99", note="Starter version. The score is the stricter test of the day it was made, not measured here.",
                  metrics={"elsewhere": True, "score": QUALITY["strictPer100"] / 100, "p95ms": ms, "n": QUALITY["madeFrom"], "held": QUALITY["unseenOf"], "floor": ai.SPECS[NAME].floor})
    db.add(m); audit(db, a.handle, "ai.starter", f"{NAME} v{v}"); db.commit(); return ai.mj(m)

class TryIn(BaseModel): text: str = Field(min_length=1, max_length=LONGEST)

@router.post("/admin/raji/topics/try")
def try_it(b: TryIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if careful(b.text): return {"careful": True, "near": [], "say": "Safety, money or deleting: the fixed rules answer this, never the sorter."}
    m = ai.active(db, NAME, "glow"); got = predict(m.blob if m else starter(), b.text)
    return {"careful": False, "near": [{"topic": n, "name": SAY.get(n, n), "per100": round(p * 100)} for n, p in got[:3]], "sure": got[0][1] >= SURE, "version": m.version if m else 0}
