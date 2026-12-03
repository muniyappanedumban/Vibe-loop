"""Search across scripts (audit F/39; features.indicSearch, OFF): a word typed in an Indian script also finds its Latin spelling (रिया → riya, மதுரை → madurai).
Rules, no model and no word list: Unicode names every letter, so one table serves Devanagari, Bengali, Gurmukhi, Gujarati, Odia, Tamil, Telugu, Kannada and Malayalam.
Only this direction: "riya" doesn't find रिया yet. Bengali's own vowel isn't known (কলকাতা gives kalakata, not kolkata), nor are vowels that are written but not spoken inside a word. Admin word groups (search_v3) stay the way to add what the rules can't know."""
import unicodedata
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("indicSearch", False); META["indicSearch"] = ("glow", "vibeloop2", "normal", [])

NORTH = ("DEVANAGARI", "BENGALI", "GURMUKHI", "GUJARATI"); SCRIPTS = (*NORTH, "ORIYA", "TAMIL", "TELUGU", "KANNADA", "MALAYALAM")
CONS = {"CA": "ch", "SSA": "sh", "SHA": "sh", "NNA": "n", "NNNA": "n", "LLA": "l", "LLLA": "zh", "RRA": "r", "TTA": "t", "TTHA": "th", "DDA": "d", "DDHA": "dh", "DDDHA": "dh", "RHA": "dh",
        "NGA": "ng", "NYA": "ny", "YYA": "y", "FA": "f", "ZA": "z"}
VOW = {"A": "a", "AA": "a", "I": "i", "II": "i", "U": "u", "UU": "u", "E": "e", "EE": "e", "AI": "ai", "O": "o", "OO": "o", "AU": "au", "VOCALIC R": "ri", "CANDRA E": "e", "CANDRA O": "o"}
SOFT = {"k": "g", "t": "d", "p": "b"}      # Tamil writes both sounds with one letter: soft between vowels

def latin(word: str) -> list[str]:
    """Up to two Latin spellings, the likelier first. Empty: not in one of these scripts."""
    parts: list[list] = []; script = None      # [sound, "c" consonant | "v" vowel | "a" the a every bare consonant carries]
    for ch in unicodedata.normalize("NFC", word):
        s, _, name = unicodedata.name(ch, "").partition(" ")
        if s not in SCRIPTS: return []
        script = s
        if name.startswith("LETTER "):
            n = name[7:]
            if n in VOW: parts.append([VOW[n], "v"])
            else: parts += [[CONS.get(n, n[:-1].lower() if n.endswith("A") else n.lower()), "c"], ["a", "a"]]
        elif name.startswith("VOWEL SIGN "):
            if parts and parts[-1][1] == "a": parts.pop()
            parts.append([VOW.get(name[11:], ""), "v"])
        elif name == "SIGN VIRAMA":
            if parts and parts[-1][1] == "a": parts.pop()
        elif name in ("SIGN ANUSVARA", "SIGN CANDRABINDU", "TIPPI", "SIGN BINDI"): parts.append(["n", "n"])
        elif name in ("SIGN NUKTA", "ADDAK", "SIGN VISARGA"): pass
        else: return []
    if not parts: return []
    for i, p in enumerate(parts[:-1]):
        if p[1] == "n" and parts[i + 1][0] in ("b", "bh", "p", "ph", "m"): p[0] = "m"
    if len(parts) > 2 and script in NORTH and parts[-1][1] == "a": parts.pop()      # राज is raj
    plain = "".join(p[0] for p in parts); soft = plain
    if script == "TAMIL":
        v = ("v", "a"); soft = "".join(SOFT.get(p[0], p[0]) if 0 < i < len(parts) - 1 and parts[i - 1][1] in v and parts[i + 1][1] in v else p[0] for i, p in enumerate(parts))
    return list(dict.fromkeys([soft, plain]))

def spellings(q: str) -> list[str]:
    """The whole query in Latin letters; words that are Latin already stay."""
    ws = [latin(w) or [w] for w in q.split()]; out = [" ".join(w[min(i, len(w) - 1)] for w in ws) for i in (0, 1)]
    return [x for x in dict.fromkeys(out) if x != q and len(x) >= 3]

def more(db: Session, u: M.User, q: str, blocked: list[str]) -> list[str]:
    from .realtime import feature
    if feature(db, u, "indicSearch") is not True: return []
    out = spellings(q); return [] if any(r in x for r in blocked for x in out) else out      # one blocked spelling: none of them
