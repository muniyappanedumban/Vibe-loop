"""RAJI finds my notes when I use another word for the same thing (REST_23 K, owner's list 04/28). OFF; each person may switch it off for themselves.

features.rajiMeaning   "bijli" finds the note that says "EB bill"; "doctor" finds "மருத்துவமனை"; a small spelling slip still finds the note.

How, and its limit: a hand-kept list of words that mean the same (data/same_words.txt), the admin's own search groups, word endings and spelling.
There is no learned model in it: an idea that is not on a line of that list is found only by its own words. It costs nothing and needs no extra memory.
It reads only the asker's own RAJI notes and LoopVib notes, when they ask. Nothing is stored about the search, and a private note is shown to its owner
but never handed on to write an answer."""
import difflib, re, unicodedata
from functools import lru_cache
from pathlib import Path
from sqlalchemy.orm import Session
from . import feature_center as _FC, models as M
from .config_resolver import BASE
from .feature_registry import META

NAME = "rajiMeaning"
BASE["features"].setdefault(NAME, False); META[NAME] = ("core", "vibeloop-rji", "low", ["rji", "rjiTools"]); _FC.USER_OFF.add(NAME)
SMALL = set("""a an the is are was were be am i me my mine we our you your it its of to in on at for and or with from by this that these those what when where which who how much many
do did does have has had can will would please tell show find about note notes ka ki ke hai hain mera meri mere kya kab kahan ko se en enna eppo enge naan
का की के है हैं मेरा मेरी मेरे क्या कब कहाँ कहां को से में என் எனது என்ன எப்போது எங்கே எங்க""".split())

# How a Tamil word changes before an ending: வீடு > வீட்டில், ஆறு > ஆற்றில், பணம் > பணத்தை
TAMIL = (("டு", "ட்டு"), ("டு", "ட்டி"), ("று", "ற்று"), ("று", "ற்றி"), ("ம்", "த்த"), ("ம்", "த்து"), ("ம்", "த்தி"))


def words(text: str) -> list[str]:
    """Words in any script. Vowel signs are part of a word in Indian scripts, so marks are kept."""
    s = unicodedata.normalize("NFC", text or "").casefold(); out, cur = [], []
    for ch in s:
        if ch in "‌‍": continue
        if unicodedata.category(ch)[0] in "LMN": cur.append(ch)
        elif cur: out.append("".join(cur)); cur = []
    return out + (["".join(cur)] if cur else [])

def stem(w: str) -> str:
    """The plain English endings only; other scripts stay as they are."""
    if not w.isascii() or len(w) < 5: return w[:-1] if w.isascii() and len(w) == 4 and w.endswith("s") and not w.endswith("ss") else w
    for end, put in (("ies", "y"), ("ie", "y"), ("ing", ""), ("ed", ""), ("s", "")):
        if w.endswith(end) and not w.endswith("ss"): return w[:-len(end)] + put
    return w

def asked(text: str) -> list[str]:
    ws = words(text); keep = [w for w in ws if w not in SMALL and len(w) > 1]
    return list(dict.fromkeys(stem(w) for w in keep))[:12]

@lru_cache(maxsize=1)
def families() -> tuple[tuple[str, ...], ...]:
    rows = (Path(__file__).parent / "data" / "same_words.txt").read_text(encoding="utf-8").splitlines()
    return tuple(tuple(_flat(x) for x in r.split("|") if x.strip()) for r in rows if r.strip() and not r.startswith("#"))

def _flat(s: str) -> str: return " ".join(stem(w) for w in words(s))

def groups(db: Session) -> list[tuple[str, ...]]:
    from .search_v3 import synonyms
    return [*families(), *(tuple(_flat(x) for x in g) for g in synonyms(db, "glow"))]

def _has(text: str, ws: list[str], phrase: str) -> bool:
    """A phrase is in the note. In Indian scripts an ending is joined to the word (வீட்டில், घरों), so the beginning is enough there."""
    if not phrase: return False
    if " " in phrase: return f" {phrase} " in f" {text} "
    if phrase in ws: return True
    if phrase.isascii() or len(phrase) < 4: return False
    starts = [phrase] + [phrase[:-len(e)] + b for e, b in TAMIL if phrase.endswith(e)]
    return any(w.startswith(x) for w in ws for x in starts)

def score(want: list[str], fams: list[tuple[str, ...]], note: str) -> int:
    """3 the same word, 2 a word that means the same, 1 nearly the same spelling. A note must answer at least half of what was asked."""
    ws = [stem(w) for w in words(note)]; flat = " ".join(ws); ask = " ".join(want); got = total = 0
    for w in want:
        if _has(flat, ws, w): p = 3
        elif any(_has(flat, ws, x) for g in fams if any(x == w or (" " in x and w in x.split() and f" {x} " in f" {ask} ") for x in g) for x in g): p = 2
        elif len(w) >= 5 and difflib.get_close_matches(w, [x for x in ws if abs(len(x) - len(w)) <= 2], 1, 0.82): p = 1
        else: p = 0
        got += p > 0; total += p
    return total if got * 2 >= len(want) else 0

def mine(db: Session, u: M.User) -> list[dict]:
    """The asker's own RAJI notes and LoopVib notes; notes other people shared with them are left out."""
    from . import notes as N
    from .rji_chat import memory_items
    out = [{"id": m.get("id"), "text": m.get("text") or "", "from": "raji", "at": m.get("at") or 0, "private": False} for m in memory_items(db, u)]
    if not N.on(db, "quick"): return out
    for n in N.doc(db, u.id)["items"]:
        if n.get("private") and not N.on(db, "private"): continue
        x = N.out(n); text = "\n".join(str(v) for v in (x.get("title"), x.get("body"), x.get("url"), " ".join(x.get("tags") or [])) if v)
        out.append({"id": x["id"], "text": text, "from": "notes", "at": x.get("updatedAt") or x.get("at") or 0, "private": bool(x.get("private"))})
    return out

def find(db: Session, u: M.User, q: str, n: int = 5) -> list[dict]:
    want = asked(q)
    if not want: return []
    fams = groups(db); hits = [(score(want, fams, x["text"]), x) for x in mine(db, u)]
    return [{**x, "text": x["text"][:400]} for s, x in sorted((h for h in hits if h[0]), key=lambda h: (-h[0], -h[1]["at"]))[:n]]
