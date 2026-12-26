"""Keyword intelligence for public content (owner 21 Dec: LoopVib keyword/SEO algorithm, part (a) of the split in .coord). Rules only, no model,
nothing paid. Extends rji_content (its stop words and its compose drafts stay the place for free-form writing).

Switches, all OFF:
  contentKeywords   keywords per public post from its own words: caption, on-screen captions (edit.captions) and any transcript text kept on the
                    post. 1 primary, up to 5 secondary, up to 10 long-tail, 3-5 hashtags; each with a score and where it came from. Hush is never read.
  keywordSuggest    the creator's helper before posting: keywords, 5 title ideas, 3 caption shapes, hashtags, an SEO score with plain reasons, and
                    warnings for stuffing, repeated or unrelated hashtags. Suggestions only: nothing replaces what the creator wrote.
  keywordSignal     search puts the posts that are really about the searched words first (by_match, read by routes_search2.text_posts); newest first when off.
The feed engine reads post.canvas["signals"] {keyword, originality}, written with the keywords; staff's weight for them (0 as shipped) decides whether they count.
Admin: GET/PUT /admin/keywords {blocked: [...restricted hashtags], maxTags, minScore}. Stored: KV "postkw"/<pid> (recomputed when the post's words change).
"""
import hashlib
import logging
import re
from collections import Counter
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .rji_content import STOP_WORDS
from .security import audit, current_user

for _k, _d in (("contentKeywords", []), ("keywordSuggest", ["contentKeywords"]), ("keywordSignal", ["contentKeywords"])):
    BASE["features"].setdefault(_k, False); META[_k] = ("glow", "vibeloop10", "normal", _d)
router = APIRouter(tags=["keywords"]); log = logging.getLogger("vibeloop.keywords")
NS, CFG = "postkw", "keywords_admin"
STOP = STOP_WORDS | {"a", "an", "the", "is", "it", "in", "on", "of", "to", "at", "by", "or", "be", "as", "so", "if", "my", "me", "we", "us", "i", "its", "all", "just",
                     "very", "more", "most", "some", "any", "can", "get", "got", "here", "there", "what", "when", "how", "why", "who", "which", "do", "does", "did",
                     "not", "no", "yes", "one", "two", "also", "too", "than", "then", "them", "they", "their", "his", "her", "she", "he", "him", "was", "were",
                     "been", "being", "had", "would", "could", "should", "today", "now", "like", "follow", "share", "comment", "subscribe", "link", "bio", "video", "post",
                     "ka", "ki", "ke", "ko", "se", "hi", "bhi", "na", "nahi", "toh", "yeh", "woh", "hain", "tha", "thi"}
WORD = re.compile(r"[#@]?[\w\u0900-\u0DFF]+", re.U)
GENERIC_TAGS = {"viral", "trending", "fyp", "foryou", "foryoupage", "explore", "like4like", "follow4follow", "followme", "likeforlike"}

def _cfg(db: Session) -> dict:
    r = db.get(M.KV, ("config", CFG)); v = dict((r.value if r else None) or {})
    return {"blocked": [str(x).lower() for x in v.get("blocked") or []][:500], "maxTags": int(v.get("maxTags") or 5), "minScore": float(v.get("minScore") or 0.0)}

def _on(db: Session, u: M.User | None, key: str) -> bool:
    from .realtime import feature
    return feature(db, u, key) is True

def tokens(text: str) -> list[str]:
    return [w.lower() for w in WORD.findall(text or "") if not w.startswith("@")]

def post_words(text: str | None, tags=()) -> set[str]:
    """The words a post is about: its caption and hashtags without the small words. For the feed's "words they like" (ranking.taste_of)."""
    got = {w.lstrip("#") for w in tokens(text or "")} | {str(x).lower().lstrip("#") for x in tags or []}
    return {w for w in got if len(w) >= 3 and w not in STOP and w not in GENERIC_TAGS and not w.isdigit()}

def extract(text: str, sources: dict[str, str] | None = None, blocked: list[str] | None = None, max_tags: int = 5) -> dict:
    """Keywords from the content's own words. A word scores by how often it appears, how early, and in how many sources (caption, captions, transcript);
    phrases of 2-3 words score from their words and count. Words the creator tagged with # count once more. Nothing outside the text is added."""
    sources = sources or {"caption": text}
    blocked = set(blocked or [])
    seq: list[tuple[str, str, int]] = []       # (word, source, position)
    tagged: set[str] = set()
    for src, t in sources.items():
        for i, w in enumerate(tokens(t)):
            if w.startswith("#"): w = w[1:]; tagged.add(w)
            seq.append((w, src, i))
    words = [w for w, _, _ in seq]
    if not words: return {"primary": None, "secondary": [], "longTail": [], "hashtags": [], "phrases": [], "words": 0}
    ok = lambda w: len(w) >= 3 and w not in STOP and not w.isdigit()  # noqa: E731
    tf = Counter(w for w in words if ok(w)); srcs: dict[str, set] = {}; first: dict[str, int] = {}
    for w, s, i in seq:
        if ok(w): srcs.setdefault(w, set()).add(s); first.setdefault(w, i)
    n = len(words)
    def score(w: str) -> float:
        return round(tf[w] * (1 + 0.5 * (len(srcs[w]) - 1)) * (1 + (w in tagged) * 0.5) * (1.5 - min(1.0, first[w] / max(1, n))), 4)
    single = sorted(tf, key=lambda w: (-score(w), first[w]))
    # phrases: runs of 2-3 kept words inside one source, no stop word inside
    ph: Counter = Counter(); phf: dict[str, int] = {}
    for src, t in sources.items():
        tk = [w.lstrip("#") for w in tokens(t)]
        for k in (2, 3):
            for i in range(len(tk) - k + 1):
                g = tk[i:i + k]
                if all(ok(x) for x in g): p = " ".join(g); ph[p] += 1; phf.setdefault(p, i)
    phrases = sorted(ph, key=lambda p: (-(ph[p] + sum(tf[x] for x in p.split()) / 10), phf[p]))
    primary = phrases[0] if phrases and ph[phrases[0]] >= 2 else (single[0] if single else None)
    secondary = [w for w in single if not primary or w not in primary.split()][:5]
    long_tail = [p for p in phrases if p != primary][:10]
    tags = []
    for w in [*(t for t in tagged if ok(t)), *(primary.replace(" ", "") if primary else "",), *secondary]:
        w = re.sub(r"\W", "", w.lower())
        if w and len(w) >= 3 and w not in GENERIC_TAGS and w not in blocked and w not in tags: tags.append(w)
    return {"primary": primary, "secondary": secondary, "longTail": long_tail, "hashtags": ["#" + t for t in tags[:max(3, min(5, max_tags))]],
            "phrases": phrases[:5], "scores": {w: score(w) for w in single[:16]}, "from": {w: sorted(srcs[w]) for w in single[:16]}, "words": n}

def checks(text: str, kw: dict, blocked: list[str] | None = None) -> list[dict]:
    """Plain warnings. Similar keywords alone are never a fault."""
    out = []; tk = tokens(text); tags = [w[1:] for w in tk if w.startswith("#")]; words = [w for w in tk if not w.startswith("#")]
    if len(tags) > 15: out.append({"id": "many_tags", "say": f"{len(tags)} hashtags. 3 to 5 that fit the post reach the right people better."})
    if len(tags) != len(set(tags)): out.append({"id": "repeat_tags", "say": "Some hashtags are repeated."})
    gen = [t for t in tags if t in GENERIC_TAGS]
    if gen: out.append({"id": "generic_tags", "say": "Tags like " + ", ".join("#" + g for g in gen[:3]) + " don't say what the post is about."})
    off = [t for t in tags if t not in GENERIC_TAGS and t not in words and not any(t in w or w in t for w in words if len(w) >= 4)]
    if len(off) >= 3 and len(off) > len(tags) / 2: out.append({"id": "unrelated_tags", "say": "Many hashtags are not about anything in the post."})
    bl = [t for t in tags if t in set(blocked or [])]
    if bl: out.append({"id": "blocked_tags", "say": "Some hashtags are not allowed here: " + ", ".join("#" + t for t in bl[:3])})
    c = Counter(w for w in words if len(w) >= 3 and w not in STOP)
    if c and len(words) >= 12 and c.most_common(1)[0][1] / len(words) > 0.2: out.append({"id": "stuffing", "say": f"“{c.most_common(1)[0][0]}” is repeated a lot. Say it once or twice, naturally."})
    return out

def seo_score(text: str, kw: dict, warn: list[dict]) -> dict:
    """0-100 from parts anyone can check; each part says why. An estimate of findability, not a promise of reach."""
    tk = [w for w in tokens(text) if not w.startswith("#")]; tags = [w for w in tokens(text) if w.startswith("#")]
    first = " ".join(tk[:12]); parts = []
    def add(i, ok, pts, yes, no): parts.append({"id": i, "ok": ok, "points": pts if ok else 0, "say": yes if ok else no})
    add("primary", bool(kw.get("primary")), 25, "There is a clear main topic.", "Say clearly what the post is about.")
    add("early", bool(kw.get("primary")) and kw["primary"].split()[0] in first, 15, "The main topic comes early.", "Put the main topic in the first line.")
    add("length", 8 <= len(tk) <= 220, 15, "The caption is a good length.", "Write a little more about what people will see." if len(tk) < 8 else "Shorten the caption.")
    add("tags", 3 <= len(tags) <= 5, 15, "3 to 5 hashtags.", "Use 3 to 5 hashtags that fit.")
    add("related", len(kw.get("secondary") or []) >= 3, 15, "Related words help people find it.", "Mention a few related things (place, food, skill).")
    add("clean", not warn, 15, "No problems found.", "Fix the warnings below.")
    return {"score": sum(p["points"] for p in parts), "parts": parts, "note": "An estimate of how easy the post is to find. Not a promise of views."}

TITLE_SHAPES = ["{P}", "{P}: {S}", "{P} in {L}", "How to {p}", "My {p} story", "{P} – {S} and {T}"]
def titles(kw: dict, place: str | None = None) -> list[str]:
    P = (kw.get("primary") or "").strip()
    if not P: return []
    S, T = (kw.get("secondary") + ["", ""])[:2]
    out = []
    for s in TITLE_SHAPES:
        if "{L}" in s and not place: continue
        if ("{S}" in s and not S) or ("{T}" in s and not T): continue
        t = s.replace("{P}", P.title()).replace("{p}", P).replace("{S}", S.title()).replace("{T}", T.title()).replace("{L}", place or "")
        if t not in out: out.append(t[:90])
    return out[:5]

def captions(text: str, kw: dict) -> list[dict]:
    first = re.split(r"(?<=[.!?])\s", (text or "").strip())[0][:160] if text else ""
    tags = " ".join(kw.get("hashtags") or [])
    P = kw.get("primary") or ""
    return [{"kind": "short", "text": f"{first}\n{tags}".strip()},
            {"kind": "explain", "text": f"{P.capitalize()}: {first}\nSave this for later.\n{tags}".strip()},
            {"kind": "question", "text": f"{first}\nHave you tried {P}? Tell me below.\n{tags}".strip()}] if P else []

def _post_sources(p: M.Post) -> dict[str, str]:
    e = p.edit or {}
    s = {"caption": p.text or "", "captions": " ".join(c.get("text", "") for c in (e.get("captions") or []) if isinstance(c, dict))}
    tr = e.get("transcript")
    if isinstance(tr, str): s["transcript"] = tr
    return {k: v for k, v in s.items() if v.strip()}

def for_post(db: Session, p: M.Post) -> dict:
    """Cached by a hash of the post's own words; recomputed when they change."""
    src = _post_sources(p); h = hashlib.sha256(repr(sorted(src.items())).encode()).hexdigest()[:16]
    r = db.get(M.KV, (NS, p.id))
    if r and (r.value or {}).get("h") == h: return r.value["kw"]
    c = _cfg(db); kw = extract("", src, c["blocked"], c["maxTags"]); row = kv_lock(db, NS, p.id); row.value = {"h": h, "kw": kw}
    _signals(db, p, kw); db.flush(); return kw

def originality(db: Session, p: M.Post) -> float:
    """1.0 unless the same caption (8+ words, case and spaces ignored) was posted earlier by another post; then 0.2. Similar topics are never a fault."""
    words = [w for w in tokens(p.text or "") if not w.startswith("#")]
    if len(words) < 8: return 1.0
    h = hashlib.sha256(" ".join(words).encode()).hexdigest()[:20]; row = kv_lock(db, "kwtext", h); first = (row.value or {}).get("pid")
    if not first or not db.get(M.Post, first): row.value = {"pid": p.id}; return 1.0
    return 1.0 if first == p.id else 0.2

def _signals(db: Session, p: M.Post, kw: dict) -> None:
    """For the ranking engine (vl3, ranking.py): post.canvas["signals"] keyword = findability 0..1, originality 0..1. Reliability is not set here."""
    from sqlalchemy.orm.attributes import flag_modified
    w = checks(p.text or "", kw); cv = dict(p.canvas or {}); sig = dict(cv.get("signals") or {})
    sig.update(keyword=round(seo_score(p.text or "", kw, w)["score"] / 100, 3), originality=originality(db, p)); cv["signals"] = sig; p.canvas = cv; flag_modified(p, "canvas")

def match(kw: dict, query: str) -> float:
    """0..1: how much of the query is in these keywords (the main topic counts most)."""
    q = [w.lstrip("#") for w in tokens(query) if w.lstrip("#") not in STOP]
    if not q: return 0.0
    prim = set((kw.get("primary") or "").split()); bag = prim | set(kw.get("secondary") or []) | {w for t in kw.get("longTail") or [] for w in t.split()}
    return round(min(1.0, sum(1.0 if w in prim else 0.6 if w in bag else 0 for w in q) / len(q)), 3)

def words_first(db: Session) -> bool: return _on(db, None, "keywordSignal")

def by_match(db: Session, posts: list, query: str) -> list:
    """Search results with the posts that are about these words first; equal ones keep their order. Reads only: a post whose keywords aren't kept yet is read on the spot.
    keywordSignal off: the list as it came."""
    if len(posts) < 2 or not words_first(db): return posts
    from sqlalchemy import select
    kept = {k: (v or {}).get("kw") for k, v in db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == NS, M.KV.key.in_([p.id for p in posts]))).all()}
    got = {p.id: match(kept.get(p.id) or extract("", _post_sources(p)), query) for p in posts}
    return sorted(posts, key=lambda p: -got[p.id])

class SuggestIn(BaseModel): text: str = Field(min_length=1, max_length=5000); transcript: str = Field("", max_length=20000); place: str | None = Field(None, max_length=40)

@router.post("/keywords/suggest")
def suggest(b: SuggestIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u, "keywordSuggest"): raise HTTPException(404, "Not available")
    c = _cfg(db); src = {"caption": b.text, **({"transcript": b.transcript} if b.transcript.strip() else {})}
    kw = extract(b.text, src, c["blocked"], c["maxTags"]); w = checks(b.text, kw, c["blocked"])
    return {"keywords": kw, "titles": titles(kw, b.place), "captions": captions(b.text, kw), "warnings": w, "seo": seo_score(b.text, kw, w), "replacesNothing": True}

@router.get("/posts/{pid}/keywords")
def post_keywords(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The author sees their post's keywords and score. Only public Glow posts."""
    if not _on(db, u, "contentKeywords"): raise HTTPException(404, "Not available")
    p = db.get(M.Post, pid)
    if not p or p.author_id != u.id: raise HTTPException(404, "Not found")
    kw = for_post(db, p); w = checks(p.text or "", kw, _cfg(db)["blocked"]); db.commit()
    return {"keywords": kw, "warnings": w, "seo": seo_score(p.text or "", kw, w), "titles": titles(kw)}

class CfgIn(BaseModel): blocked: list[str] = Field(default_factory=list, max_length=500); maxTags: int = Field(5, ge=3, le=5); minScore: float = Field(0.0, ge=0, le=100)

@router.get("/admin/keywords")
def admin_get(db: Session = Depends(get_db), _=Depends(perm("config.read"))): return _cfg(db)

@router.put("/admin/keywords")
def admin_put(b: CfgIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    row = kv_lock(db, "config", CFG); row.value = {"blocked": sorted({re.sub(r"\W", "", x.lower()) for x in b.blocked if x.strip()}), "maxTags": b.maxTags, "minScore": b.minScore}
    audit(db, a.id, "keywords.config", f"{len(row.value['blocked'])} restricted tags"); db.commit(); return _cfg(db)


def sweep(db: Session, limit: int = 200) -> int:
    """Background: keywords and ranking signals for new public posts (last 2 days) that have none yet. Only while contentKeywords is on."""
    if not _on(db, None, "contentKeywords"): return 0
    from sqlalchemy import select
    since = M.now_ms() - 2 * 86_400_000
    done = select(M.KV.key).where(M.KV.ns == NS, M.KV.key == M.Post.id).exists()      # one look by key for each new post, not the list of all posts ever read
    rows = db.scalars(select(M.Post).where(M.Post.at >= since, M.Post.audience == "public", ~done).order_by(M.Post.at.desc()).limit(limit)).all()
    for p in rows: for_post(db, p)
    db.commit(); return len(rows)

def loop(stop):
    from .db import SessionLocal
    while not stop.wait(120):
        try:
            with SessionLocal() as db: sweep(db)
        except Exception: log.exception("keyword sweep failed")      # next round tries again
