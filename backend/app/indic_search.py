"""Search across scripts (audit F/39; features.indicSearch, OFF): a word typed in an Indian script also finds its Latin spelling (रिया → riya, மதுரை → madurai).
Rules, no model and no word list: Unicode names every letter, so one table serves Devanagari, Bengali, Gurmukhi, Gujarati, Odia, Tamil, Telugu, Kannada and Malayalam.
The other way round, for people's names: search_names keeps how each word of a name written in an Indian script sounds (riya finds रिया). Bengali's own vowel isn't known (কলকাতা gives kalakata, not kolkata), nor are vowels that are written but not spoken inside a word. Admin word groups (search_v3) stay the way to add what the rules can't know."""
import re, unicodedata
from sqlalchemy import ForeignKey, String, delete, event, inspect, select
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship
from . import models as M
from .db import Base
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


# ---------- people's names the other way round: Latin letters find a name in an Indian script
class SearchName(Base):
    """One row per word of a name that has an Indian script in it. Nothing about visibility: routes_search2.people() applies every rule."""
    __tablename__ = "search_names"
    word: Mapped[str] = mapped_column(String(40), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True)
    user = relationship(M.User, passive_deletes=True)      # the account's row is written first

SAME = [(re.compile(a), b) for a, b in (("ph", "f"), ("ck", "k"), ("x", "ks"), ("zh", "l"), ("w", "v"), ("(?<=[bdgjkstc])h", ""), ("aa+", "a"), ("ee+", "i"), ("oo+", "u"), ("[fb]", "p"), ("g", "k"), ("d", "t"), ("[cj]", "s"), ("^([pkt])ir", r"\1r"), (r"(.)\1+", r"\1"), ("(?<=..)a$", ""))]      # Tamil writes p/b, k/g, t/d and s/ch/j with one letter each, and Prakash as Pirakash

def sound(word: str) -> str:
    """One form for the usual ways to write a name in Latin letters: Pooja and Puja, Deepak and Dipak, Geetha and Gita."""
    w = "".join(c for c in unicodedata.normalize("NFD", word.lower()) if "a" <= c <= "z")
    for a, b in SAME: w = a.sub(b, w)
    return w[:40]

def keys(name: str | None) -> set[str]:
    ws = [(w, latin(w)) for w in re.sub("[\u200b-\u200d]", "", name or "").split()]
    return {k for w, l in ws for x in (l or [w]) if len(k := sound(x)) > 1} if any(l for _, l in ws) else set()

def heard(q: str, name: str | None) -> list[str]:
    """For search_v3.level(): a name in another script that sounds like q counts as one that starts with q."""
    qs = [sound(w) for w in q.split()]; ks = keys(name) if q.isascii() and all(len(x) > 1 for x in qs) else ()
    return [q + "…"] if qs and ks and all(any(k.startswith(x) for k in ks) for x in qs) else []

def sounds(db: Session, u: M.User, q: str) -> list:
    """Conditions on users: each word of q is the start of a word of the name. Empty: switched off, or not in Latin letters."""
    from .realtime import feature
    qs = [sound(w) for w in q.split()][:4]
    if not q.isascii() or not qs or any(len(x) < 2 for x in qs) or feature(db, u, "indicSearch") is not True: return []
    return [M.User.id.in_(select(SearchName.user_id).where(SearchName.word >= x, SearchName.word <= x + "zzzz")) for x in qs]      # a range: the key serves it whatever the database's sorting is

@event.listens_for(Session, "before_flush")
def _sync(session: Session, ctx, instances):
    for x in [o for o in (*session.new, *session.dirty) if isinstance(o, M.User)]:
        new = x in session.new
        if not new and not inspect(x).attrs.name.history.has_changes(): continue
        if not new:      # the account's row first, as fill() does: two changes of one name wait for each other instead of meeting in search_names
            session.execute(select(M.User.id).where(M.User.id == x.id).with_for_update(key_share=True)); session.execute(delete(SearchName).where(SearchName.user_id == x.id))
        if x.id is None: x.id = M.nid("usr")
        session.add_all(SearchName(word=k, user_id=x.id) for k in sorted(keys(x.name)))

def fill(size: int = 500) -> int:
    """Once after the deploy that brings the table (safe to run again): python -c "from app.indic_search import fill; print(fill())" """
    from .db import SessionLocal
    after, n = "", 0
    while True:
        with SessionLocal() as db:      # the rows are held for one small batch, so no name changes in between
            rows = db.execute(select(M.User.id, M.User.name).where(M.User.id > after, M.User.name.regexp_match("[\u0900-\u0d7f]")).order_by(M.User.id).limit(size).with_for_update(read=True, of=M.User)).all()
            if not rows: return n
            db.execute(delete(SearchName).where(SearchName.user_id.in_([i for i, _ in rows])))
            for i, name in rows:
                for k in sorted(keys(name)): db.add(SearchName(word=k, user_id=i)); n += 1
            db.commit(); after = rows[-1][0]
