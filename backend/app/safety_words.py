"""R127 gap (vibeloop1, 3 Dec): a word check on PUBLIC text for terrorism, hate and threats, gambling and illegal goods. features.safetyWords, OFF.
A match only tells staff: an alert in the queue of safety_rules.py (GET /admin/safety/alerts). Nothing is blocked, hidden, deleted or said to the
person, because a word list can't tell a threat from a news report. (safety_rules.DETECTORS is the other path: what matches there is blocked.)
Looked at: public posts of public accounts, comments under them, open Hoods (anyone joins, no approval) and ad texts. Never Hush chats.

  GET  /admin/safety/words        moderation   the lists
  PUT  /admin/safety/words        config.write {lists: {category: [entry]}, allow: [phrase]}; what is sent replaces that list; audited
  POST /admin/safety/words/test   moderation   {text} → what it would match; nothing is stored

An entry is a phrase of whole words ("fake aadhaar"). "ganja + sale" = both within 8 words of each other. `allow` phrases are taken out first ("water pistol")."""
import hashlib, logging, unicodedata
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .cache import cache
from .db import get_db
from .perms import perm
from .security import audit

log = logging.getLogger("vibeloop.safety")
router = APIRouter(tags=["safety"])
CATEGORIES = ("terrorism", "hate_threats", "gambling", "illegal_goods")
GROUPS = ("muslims", "hindus", "christians", "sikhs", "dalits", "jews", "tribals", "biharis", "kashmiris")
DEFAULT = {"lists": {
    "terrorism": ["join isis", "support isis", "join al qaeda", "join lashkar", "join jihad", "how to make a bomb", "bomb making guide", "suicide attack + volunteers"],
    "hate_threats": [f"{v} {g}" for g in GROUPS for v in ("kill all", "death to", "burn all")] + [f"{g} should be killed" for g in GROUPS],
    "gambling": ["satta matka", "matka result", "betting id", "ipl satta", "casino + real cash", "teen patti + real cash", "rummy + real cash", "color prediction + earn"],
    "illegal_goods": ["ganja + sale", "charas + sale", "weed for sale", "mdma + sale", "cocaine + sale", "desi katta", "pistol for sale", "gun without licence", "fake aadhaar", "fake marksheet",
                      "fake degree certificate", "fake currency for sale", "fake notes for sale", "kidney for sale", "sell my kidney", "tiger skin + sale", "ivory for sale"]},
    "allow": ["bath bomb", "bomb cake", "bomb biryani", "water pistol", "toy pistol", "toy gun", "glue gun"]}
KEY, SEC, NEAR = "safety:words", 30, 8


def _norm(text: str) -> str:
    """Lower case, one space between words, letters with their vowel signs kept whole in every script, invisible characters gone."""
    t = "".join(c for c in unicodedata.normalize("NFKC", text or "").casefold() if unicodedata.category(c) != "Cf")
    return " " + " ".join("".join(c if unicodedata.category(c)[0] in "LMN" else " " for c in t).split()) + " "


def config(db: Session) -> dict:
    r = db.get(M.KV, ("safety", "words")); v = (r.value if r else None) or {}
    return {"lists": {c: list((v.get("lists") or {}).get(c, DEFAULT["lists"][c])) for c in CATEGORIES}, "allow": list(v.get("allow", DEFAULT["allow"]))}


def _ready(db: Session) -> dict:
    def build():
        c = config(db); return {"lists": {k: [[_norm(p) for p in e.split("+")] for e in es] for k, es in c["lists"].items()}, "allow": [_norm(a) for a in c["allow"]]}
    return cache.get_or_set(KEY, SEC, build)


def _places(words: list[str], phrase: list[str]) -> list[int]:
    n = len(phrase); return [i for i in range(len(words) - n + 1) if words[i:i + n] == phrase]


def match(ready: dict, text: str, skip: tuple = ()) -> tuple[str, str] | None:
    """(category, the entry that matched) or None."""
    t = _norm(text[:5000])
    for a in ready["allow"]: t = t.replace(a, " · ")
    words = t.split()
    for cat, entries in ready["lists"].items():
        if cat in skip: continue
        for parts in entries:
            if any(p not in t for p in parts): continue
            if len(parts) == 1: return cat, parts[0].strip()
            first, *rest = [_places(words, p.split()) for p in parts]
            if any(all(any(abs(i - j) <= NEAR for j in r) for r in rest) for i in first): return cat, " + ".join(p.strip() for p in parts)
    return None


def on(db: Session) -> bool:
    """The platform-wide switch only: no zone, plan or person layer can skip it."""
    from .config_resolver import BASE, layers
    return bool(((layers(db).get("base") or {}).get("features") or {}).get("safetyWords", BASE["features"].get("safetyWords", False)))


def _safely(db: Session, f, otherwise=None):
    """This check never stops anybody from posting: an error in it (a damaged word list, say) is logged, and only its own work is undone."""
    db.flush()      # the caller's own errors are the caller's
    try:
        with db.begin_nested(): return f()
    except Exception: log.exception("word check failed"); return otherwise


def look(db: Session, u: M.User, app: str, text: str | None, ref: str) -> None:
    if text: _safely(db, lambda: _look(db, u, app, text, ref))


def _look(db: Session, u: M.User, app: str, text: str, ref: str) -> None:
    """After public text is written, in the caller's transaction. One alert per text: the same words again, or words staff already dismissed, don't ring twice."""
    if not on(db): return
    m = match(_ready(db), text)
    if not m: return
    from .safety_rules import NS_ALERT
    aid = "sw_" + hashlib.sha256(f"{ref}|{_norm(text)}".encode()).hexdigest()[:16]
    if db.get(M.KV, (NS_ALERT, aid)): return
    db.add(M.KV(ns=NS_ALERT, key=aid, value={"id": aid, "at": M.now_ms(), "app": app, "type": m[0], "uid": u.id, "ref": ref[:80], "status": "open", "urgent": m[0] == "terrorism", "by": "words", "match": m[1]}))


def post(db: Session, u: M.User | None, p: M.Post) -> None:
    """Only what everybody can see now. A scheduled, archived or soft-launched post is looked at when it opens to all (the callers below)."""
    from .private_account import is_private
    if u and p.publish_at is None and p.audience == "public" and not is_private(u): look(db, u, "flicks" if p.kind == "motion" else "glow", p.text, f"post:{p.id}")


def comment(db: Session, u: M.User, p: M.Post, c: M.Comment) -> None:
    from .private_account import is_private
    if not c.held and p.publish_at is None and p.audience == "public" and not is_private(db.get(M.User, p.author_id)): look(db, u, "glow", c.text, f"comment:{c.id}")


def ad_flags(db: Session, text: str) -> list[dict]:
    """For the ad reviewer: a warning beside the other checks. Gambling ads have their own rule (vibeloop8)."""
    m = _safely(db, lambda: match(_ready(db), text, skip=("gambling",)) if on(db) else None)
    return [{"code": "public_safety_words", "level": "warn", "detail": f"{m[0].replace('_', ' ')}: {m[1]}"}] if m else []


# ---------------- staff ----------------
@router.get("/admin/safety/words")
def get_words(a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)): return {**config(db), "categories": CATEGORIES, "on": on(db)}


class WordsIn(BaseModel): lists: dict[str, list[str]] = {}; allow: list[str] | None = None


def _clean(entries: list[str]) -> list[str]:
    out = list(dict.fromkeys(" ".join(e.split()).lower() for e in entries if e.strip()))
    if len(out) > 500: raise HTTPException(400, "At most 500 entries in a list")
    for e in out:
        if len(e) > 80 or e.count("+") > 2 or any(len(_norm(p).strip()) < 2 for p in e.split("+")) or len(_norm(e).replace(" ", "")) < 4: raise HTTPException(400, f"Too short, too long or incomplete: {e[:40]}")
    return out


@router.put("/admin/safety/words")
def put_words(b: WordsIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    if set(b.lists) - set(CATEGORIES): raise HTTPException(400, f"Lists: {', '.join(CATEGORIES)}")
    new = {"lists": {k: _clean(v) for k, v in b.lists.items()}, **({"allow": _clean(b.allow)} if b.allow is not None else {})}
    kv_lock(db, "safety_lock", "words"); cur = config(db)      # two admins at once: each list as last saved
    if any(set(cur["lists"].get(k) or []) - set(v) for k, v in new["lists"].items()) or set(new.get("allow", [])) - set(cur["allow"] or []):
        from .settings_guard import need; need(db, a, "moderation.write", "Taking words off the lists, or allowing more,")
    db.merge(M.KV(ns="safety", key="words", value={"lists": {**cur["lists"], **new["lists"]}, "allow": new.get("allow", cur["allow"])}))
    audit(db, a.handle, "safety.words", ", ".join(f"{k}: {len(v)}" for k, v in [*new["lists"].items(), *([("allow", new["allow"])] if "allow" in new else [])])); db.commit(); cache.delete(KEY)
    return get_words(a, db)


class TestIn(BaseModel): text: str = Field(min_length=1, max_length=2000)

@router.post("/admin/safety/words/test")
def try_words(b: TestIn, a: M.User = Depends(perm("moderation.read")), db: Session = Depends(get_db)):
    m = match(_ready(db), b.text); return {"category": m[0] if m else None, "match": m[1] if m else None}
