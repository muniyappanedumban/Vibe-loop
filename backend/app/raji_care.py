"""Somebody writes about hurting themselves, or about being raped, stalked, molested or beaten: the care answer (14416, 112) comes before anything else. Fixed words, no model, no switch, nothing kept.
The word list is data/raji_care.json; the app carries the same list (mobile/src/lib/rajiCareList.ts) for the model on the phone. rji_zero.CARE, the older list in 13 languages, still counts too.

  level(text)   "care": the care answer alone. "maybe": it can also be said lightly ("this is the end for me"): the care answer first, then the normal one. None: nothing of the kind.
  put_first(...) the doors that build their own answer use this.
The text is made plain first (small letters, no marks, one space between words, a letter written three times is one), so the patterns only need a space where a word ends. In this order:
sayings that mean something else are taken out ("kills me laughing", "beat the level"), then the sure ones are looked for, then the unsure ones. Changing the list: tests/test_raji_care.py."""
import json, math, os, re, unicodedata
from functools import lru_cache

FILE = os.path.join(os.path.dirname(__file__), "data", "raji_care.json")
SECOND, SURE_ENOUGH = os.path.join(os.path.dirname(__file__), "data", "raji_care_sorter.json"), 2.25

def _near(a: str, b: str) -> bool:
    """One letter more, less, other, or two letters the wrong way round."""
    if a == b: return True
    if abs(len(a) - len(b)) > 1: return False
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]: i += 1
    return a[i + 1:] == b[i + 1:] or a[i + 1:] == b[i:] or a[i:] == b[i + 1:] or len(a) == len(b) and a[i:i + 2] == b[i:i + 2][::-1] and a[i + 2:] == b[i + 2:]

def plain(text: str) -> str:
    t = unicodedata.normalize("NFKC", text or "").lower()
    t = re.sub("['’‘`\u200b-\u200d\ufeff\u093c]", "", t).replace("\u0901", "\u0902")
    t = "".join(c if unicodedata.category(c)[0] in "LMN" else " " for c in t)
    return " " + " ".join(re.sub(r"(.)\1{2,}", r"\1", t).split()) + " "

def usual(t: str) -> str:
    """Typing: "wnt", "mjhe", "suicde" become the usual word, whole words only."""
    same, near = _rules()[8:10]; out = []
    for w in t.split():
        if w in same: w = same[w]
        elif len(w) > 6 and "a" <= w[0] <= "z": w = next((n for n in near if n[0] == w[0] and _near(w, n)), w)
        out.append(w)
    return " " + " ".join(out) + " "

@lru_cache(1)
def _rules() -> tuple:
    with open(FILE, encoding="utf-8") as f: d = json.load(f)
    def rx(k):
        out = "|".join(f"(?:{p})" for p in d[k])
        for a, b in reversed(list(d["words"].items())): out = out.replace(f"<{a}>", f"(?:{b})")
        return re.compile(out)
    return rx("harmless"), rx("sure"), rx("maybe"), rx("event"), rx("story"), rx("made"), rx("own"), rx("while"), {w: b for a, b in d["same"] for w in a.split("|")}, d["near"], [(re.compile(a), re.compile(b)) for a, b in d["both"]], rx("study")

def _look(t: str, text: str) -> str | None:
    from .rji_zero import CARE
    no, sure, maybe, event, story, made, own, during = _rules()[:8]; s = no.sub(" # ", t); told = not during.search(s)
    if told and made.search(s) and not own.search(s): return None      # a film, a song, an essay, a game, and nobody of one's own in it
    s = _rules()[11].sub(" # ", s)      # "suicide rate in india", "domestic violence act": a lesson or the news
    if sure.search(s) or CARE.search(text if s == t else s): return "care"
    if event.search(s) and not (told and story.search(s)): return "care"
    if maybe.search(s) or not (told and story.search(s)) and any(a.search(s) and b.search(s) for a, b in _rules()[10]): return "maybe"      # both: two halves of a meaning, in any order
    return None

def pieces(t: str) -> set[str]:
    w = t.split(); return {t[i:i + n] for n in (3, 4, 5) for i in range(len(t) - n + 1)} | {"w:" + a for a in w} | {f"p:{a}_{b}" for a, b in zip(w, w[1:])}

def weigh(text: str, k: dict, b: float) -> float: p = pieces(usual(plain(text)[:300])); return b + sum(k.get(a, 0) for a in p) / math.sqrt(len(p) or 1)

@lru_cache(1)
def _second() -> tuple:
    with open(SECOND, encoding="utf-8") as f: d = json.load(f)
    return d["k"], d["b"]

def second_look(text: str) -> bool:
    """The small sorter (scripts/make_care_sorter.py), asked only when the list finds nothing. It can only add the care answer. A thousandth of a second, on this server, and a fault in it changes nothing."""
    r = _rules(); t = plain(text)
    try: return not r[0].search(t) and not r[4].search(t) and weigh(text, *_second()) > SURE_ENOUGH      # a known saying or a story is not looked at twice
    except (OSError, ValueError, KeyError, TypeError): return False

def level(text: str) -> str | None:
    """As it was written, and once more with the usual spelling: the stronger of the two. When both find nothing, the second look may still say "maybe"."""
    if not text: return None
    t = plain(text)[:4100]; how = _look(t, text)
    if how != "care" and (u := usual(t)) != t: how = _look(u, u) or how
    return how or ("maybe" if second_look(text) else None)

def cry(text: str) -> bool:
    """Only a call for help ("bachao", "ambulance bulao"), nothing else in it: the chat has its own answer for that, with 112 alone."""
    from .rji_phone import SOS, danger
    return len(text.split()) < 8 and danger(text) and level(SOS.sub(" ", text)) is None

def lang_of(db, text: str, lang: str | None) -> str:
    from .raji_remind import spoken
    return spoken(db, text, lang)

def words(db, text: str, lang: str | None) -> tuple[str, list[dict]]:
    """What is said and the numbers to tap, in the language of the words themselves."""
    from .raji_remind import _call, say
    own = lang_of(db, text, lang); return say("care", own), [_call("14416", own), _call("112", own)]

def limit(db, u, req, text: str) -> None:
    """The write limit of a door, after the words were looked at: a limit never stands before the care answer."""
    from .ratelimit import write_limit
    if level(text) != "care": write_limit("assistant")(req, u, db)

def put_first(db, text: str, lang: str | None, normal: str | None) -> str | None:
    """For the doors with one line of text: None when there is nothing to care about; else the care answer, and after an unsure one the normal answer too."""
    if not (how := level(text)): return None
    own = words(db, text, lang)[0]; return own if how == "care" or not normal else f"{own}\n\n{normal}"
