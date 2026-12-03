"""R67 support rules: staff-made rules that tag, route or prioritise a new support ticket. They extend the Vibe Desk routing list (support_desk.py).
A rule can only add tags, pick a department and raise the priority. It can't close, refund, ban or write to anyone, and it never sees a Speak Up report.
A ticket that sounds like danger, self-harm or a child at risk skips every rule: urgent, no department, marked for a person first.
Switch: features.supportRules (OFF: the routing list works as before; tags, priorities and the danger check do nothing)."""
import re, unicodedata
from .config_resolver import BASE

BASE["features"].setdefault("supportRules", False)
# A word list, not a judge. Too many matches cost a look by a person; a miss only leaves the ticket in the normal queue.
# The Indian-language words are not checked by native speakers yet. Manipuri (Meitei script) and Santali have none.
_WHO = r"(me|us|you|him|her|them|myself|himself|herself|themselves)\b"
_HOME = r"(my|our) (mother|mom|mum|father|dad|sister|brother|wife|husband|family|parents)\b"
_KID = r"(child|children|kid|kids|son|daughter|minor|niece|nephew|\d{1,2} ?(year|yr)s? ?old)\b"
_BAD = r"(harass|abus|touch|threat|bull(y|ied)|beat|groom|stalk|blackmail|molest|follow)\w*"
_LIST = "|".join((
    # self-harm
    r"suicid|self ?harm|overdos|end it all|better off dead|no reason to live|(cut+(ing)?|kill(ing)?|hurt(ing)?|harm(ing)?) (myself|himself|herself|themselves)\b",
    r"(end|tak)(e|ing) (my|his|her|their) (own )?life|want(s|ed)? to die|(do not|don ?t|doesn ?t|didn ?t) want to (live|be alive|exist)",
    r"(would|will) (ever )?miss me|disappear forever",
    # violence and threats
    r"\b(beat|hit|slap|punch|chok|strangl|attack|threaten|kill|hurt)\w* " + _HOME, r"\b(slapp|touch|grop)(es|ed|ing) " + _WHO, r"forced (him|her|them)sel(f|ves) on|follow(s|ed|ing)? me (home|everywhere|around)",
    r"\b(beat|hit|slap|punch|chok|strangl|attack|threaten|stalk|kill|murder|kidnap|rap)(s|e|es|ed|ing|ting|ping)? " + _WHO, r"death threat|acid attack|kidnap|traffick|\brap(e|ed|ing|ist)\b|domestic violence",
    # intimate pictures and blackmail
    r"sextort|blackmail|\bnudes?\b|(naked|intimate) (photo|pic|image|video)|leak(s|ed|ing)? (my|her|his|our|their) (\w+ )?(photo|pic|image|video|nude)",
    r"\b(he|she|they|ex|someone|somebody) (\w+ ){0,4}(post|shar|send|upload|publish|show)\w* my (\w+ )?(photo|pic|image|video)",
    # children
    r"\bi ?a?'?m ([6-9]|1[0-7]) (and|years?|yrs?|yo)\b",
    r"csam|child (abuse|porn|safety|sexual|marriage)|groom(ed|ing)\b|pa?edoph|molest|underage",
    r"\b(adult|stranger|older (man|guy|boy|woman)|unknown (man|person|number))s?\b[^.\n]{0,60}\b" + _KID, _KID + r"[^.\n]{0,60}\b(adult|stranger|older (man|guy|boy|woman)|unknown (man|person|number))s?\b",
    r"\b(asking|messaging|" + _BAD + r") (a|my|our|the|his|her|their) (\w+ ){0,4}" + _KID, _KID + r" (is|are|was|were|being|has been|gets|got|keeps) (\w+ ){0,2}" + _BAD,
    # Hindi and Urdu in English letters
    r"khud ?kh?ushi|aa?tma ?hatya|jaan se maa?r|mar ja(u|oo)n|mar(na|ne) chah|jee?na nahi+n? chah|maa?r dal|maa?r dunga|balatkar|jaan de d|zindagi (khatam|khatm)|tezaab",
    # suicide and killing: words with "hatya" in them cover both in many languages
    "हत्या|खुदकुशी|जान से मार|मार डाल|मार दूं|मरना चाह|मर जाऊ|मर जाउ|जीना नहीं चाह|बलात्कार|बाल शोषण|अपहरण|तेज़ाब|जीव देईन|ठार मार|मारून टाक|मार्छु",   # Hindi, Marathi, Nepali and others in Devanagari
    "হত্যা|খুন কর|মেরে ফেল|মৰি যাম|মাৰি পেলা|ধর্ষণ|ধৰ্ষণ", "હત્યા|આપઘાત|મારી નાખ|બળાત્કાર", "ਹੱਤਿਆ|ਖੁਦਕੁਸ਼ੀ|ਖ਼ੁਦਕੁਸ਼ੀ|ਜਾਨੋਂ ਮਾਰ|ਮਾਰ ਦੇ|ਬਲਾਤਕਾਰ", "ହତ୍ୟା|ମାରିଦେ|ମାରି ଦେ|ବଳାତ୍କାର",
    "தற்கொலை|கொலை|கொன்று|கொல்ல|பாலியல் வன்", "హత్య|చంపుతా|చంపేస్తా|చంపేసు|అత్యాచార", "ಹತ್ಯೆ|ಕೊಲೆ|ಕೊಲ್ಲು|ಅತ್ಯಾಚಾರ", "ഹത്യ|കൊല്ലു|കൊലപാതക|ബലാത്സംഗ", "خودکشی|خودڪشي|خۄدکشی|قتل|جان سے مار|مار ڈال|مار دوں",
))


def _plain(s: str) -> str: return unicodedata.normalize("NFKD", s).replace("‌", "").replace("‍", "")
DANGER = re.compile(_plain(_LIST), re.I)


def danger(text: str) -> bool:
    """Read as written and again without punctuation and marks between the words ("self-harm", "don't")."""
    t = _plain(text)
    return bool(DANGER.search(t) or DANGER.search(re.sub(r"[\s'’`\-_.,!?*/]+", " ", t)))


def _hits(r: dict, category: str, module: str, text: str) -> bool:
    return r.get("on") is not False and (not r.get("category") or r["category"] == category) and (not r.get("module") or r["module"] == module) \
        and (not r.get("keyword") or r["keyword"].lower() in text.lower())


def apply(rules: list[dict], category: str, module: str, text: str) -> dict:
    """What the rules say about one new ticket: {personFirst} or {department, tags, high}."""
    if danger(text): return {"personFirst": True, "department": None, "tags": [], "high": False}
    hit = [r for r in rules if _hits(r, category, module, text)]
    return {"personFirst": False, "department": next((r["department"] for r in hit if r.get("department")), None),
            "tags": sorted({t for r in hit for t in r.get("tags") or []}), "high": any(r.get("priority") == "high" for r in hit)}


def words(r: dict) -> str:
    """One rule as the audit log shows it."""
    when = [f"{k}={r[k]}" for k in ("category", "module", "keyword") if r.get(k)]
    then = [f"department={r['department']}" if r.get("department") else "", f"priority={r['priority']}" if r.get("priority") else "", f"tags={'+'.join(r['tags'])}" if r.get("tags") else ""]
    return f"{'' if r.get('on', True) else '(off) '}{' '.join(when) or 'any ticket'} -> {' '.join(x for x in then if x)}"


def changes(old: list[dict], new: list[dict]) -> list[tuple[str, str]]:
    a, b = [words(r) for r in old], [words(r) for r in new]
    out = [("removed", x) for x in a if x not in b] + [("added", x) for x in b if x not in a]
    return out or ([("reordered", "the same rules in another order")] if a != b else [])
