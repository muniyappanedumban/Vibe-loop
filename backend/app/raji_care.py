"""Somebody writes about hurting themselves, or about being raped, stalked, molested or beaten: the care answer (14416, 112) comes before anything else. Fixed words, no model, no switch, nothing kept.
The word list is data/raji_care.json; the app carries the same list (mobile/src/lib/rajiCareList.ts) for the model on the phone. rji_zero.CARE, the older list in 13 languages, still counts too.

  level(text)   "care": the care answer alone. "maybe": it can also be said lightly ("this is the end for me"): the care answer first, then the normal one. None: nothing of the kind.
  put_first(...) the doors that build their own answer use this.
The text is made plain first (small letters, no marks, one space between words, a letter written three times is one), so the patterns only need a space where a word ends. In this order:
sayings that mean something else are taken out ("kills me laughing", "beat the level"), then the sure ones are looked for, then the unsure ones. Changing the list: tests/test_raji_care.py."""
import json, os, re, unicodedata
from functools import lru_cache

FILE = os.path.join(os.path.dirname(__file__), "data", "raji_care.json")

def plain(text: str) -> str:
    t = unicodedata.normalize("NFKC", text or "").lower()
    t = re.sub("['’‘`\u200b-\u200d\ufeff\u093c]", "", t).replace("\u0901", "\u0902")
    t = "".join(c if unicodedata.category(c)[0] in "LMN" else " " for c in t)
    return " " + " ".join(re.sub(r"(.)\1{2,}", r"\1", t).split()) + " "

@lru_cache(1)
def _rules() -> tuple:
    with open(FILE, encoding="utf-8") as f: d = json.load(f)
    def rx(k):
        out = "|".join(f"(?:{p})" for p in d[k])
        for a, b in reversed(list(d["words"].items())): out = out.replace(f"<{a}>", f"(?:{b})")
        return re.compile(out)
    return rx("harmless"), rx("sure"), rx("maybe")

def level(text: str) -> str | None:
    if not text: return None
    from .rji_zero import CARE
    no, sure, maybe = _rules(); t = plain(text)[:4100]; s = no.sub(" # ", t)
    if sure.search(s) or CARE.search(text if s == t else s): return "care"
    return "maybe" if maybe.search(s) else None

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
