"""Owner, 4 Dec: an AI help box on the landing website. features.landingHelpAsk, OFF.

It answers only from our own published help articles and their FAQ items, like Saathi: no paid service, no outside model,
nothing invented. A question in English, Hinglish or Tanglish goes through Saathi's word map (ai_saathi.expand), then our
own small ranking model picks the best FAQ answer or article summary. No match: it says so and points to the contact page.
Signed out, nothing stored about the asker: a miss keeps at most 6 plain words, with emails, @IDs, links and anything with a digit removed, 500 texts a month at most (help_center.record_miss), limited per IP.
Behind the landing proxy the backend needs TRUST_PROXY=1 to see each visitor's address; without it all visitors share one per-IP budget.

  GET /public/help/ask/status   → {on, langs} (langs only when on) langs = admin list (config landingHelpAskSettings.langs), only known codes
  POST /public/help/ask/vote {slug, helpful} → {ok}   counts askHelpful / askUnhelpful in helpStats (admin /admin/help/stats); no user id, per-IP limit
  GET /public/help/ask?q=…&lang=en|hi|ta|hinglish
                                → {answer, source: {slug, title}, more: [{slug, title}], sources: [{slug, title}], automated: true}
                                  | {answer: null, sources: [], contact: true}
                                  sources = source then more: the simple contract RAJI (vibeloop10) calls. Ask LoopVib, decision 9, 13 Dec.
                                   404 while the switch is off."""
from __future__ import annotations
import math, re
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from .db import get_db
from .ratelimit import ip_limit

router = APIRouter(tags=["public-help"])
NAME = "landingHelpAsk"
WORD = re.compile(r"[a-z0-9ऀ-ॿ஀-௿]{2,}")
STOP = {"the", "a", "an", "is", "are", "i", "my", "me", "to", "of", "in", "on", "for", "and", "or", "it", "do", "does", "can", "how", "what", "why",
        "when", "where", "you", "your", "be", "with", "this", "that", "not", "no", "yes", "please", "hai", "ka", "ki", "ke", "se", "ko", "mera", "meri"}
MIN_SCORE = 0.35      # below this the best piece shares too little with the question: better "not sure" than a wrong answer


def on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, NAME) is True


def words(s: str) -> list[str]:
    """Lower case, no little words, a plain English plural made singular ("refunds" finds "refund")."""
    return [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in WORD.findall((s or "").lower()) if w not in STOP]


def pieces(articles: list[dict]) -> list[dict]:
    """What may be given as an answer: each FAQ item's answer (its question is the strongest match), else the article's summary."""
    out = []
    for a in articles:
        for i in a.get("items") or []:
            if i.get("q") and i.get("a"): out.append({"slug": a["slug"], "title": a["title"], "ask": i["q"], "text": i["a"], "body": i["a"]})
        if a.get("summary"): out.append({"slug": a["slug"], "title": a["title"], "ask": a["title"], "text": a["summary"], "body": a.get("body", "")})
    return out


def rank(q: str, ps: list[dict]) -> list[tuple[float, dict]]:
    """Our own model: words weighted by how rare they are across our help (idf), the asked question and title counting most.
    Score 0..1 = the share of the question's weight that the piece covers."""
    qs = set(words(q))
    if not qs or not ps: return []
    docs = [(set(words(p["ask"])), set(words(p["title"])), set(words(p["text"] + " " + p["body"]))) for p in ps]
    n = len(ps); df = {w: sum(1 for d in docs if w in d[0] or w in d[1] or w in d[2]) for w in qs}
    qs = {w for w in qs if df[w]}            # words our help never uses ("kab", names) neither help nor hurt
    if not qs: return []
    idf = {w: math.log(1 + n / df[w]) for w in qs}; total = sum(idf.values())
    out = []
    for p, (ask, title, rest) in zip(ps, docs):
        got = sum(idf[w] * (1.0 if w in ask else 0.8 if w in title else 0.5 if w in rest else 0.0) for w in qs)
        if got: out.append((round(got / total, 4), p))
    out.sort(key=lambda x: (-x[0], x[1]["title"], x[1]["ask"]))
    return out


def answer(q: str, articles: list[dict]) -> dict:
    from .ai_saathi import expand
    r = rank(expand(q), pieces(articles)); asked = set(words(expand(q)))
    def fits(p) -> bool:      # "How do I add money?" was answered from a long page about stored data that holds both words in passing: the title, the question or the text shown must fit
        said = set(words(p["ask"] + " " + p["title"])); return bool(asked & said) or asked <= set(words(p["text"]))
    good = [x for x in r if x[0] >= MIN_SCORE and fits(x[1])]
    if not good: return {"answer": None, "sources": [], "contact": True, "automated": True}
    best = good[0][1]; more = []
    for _, p in r:
        if p["slug"] != best["slug"] and all(m["slug"] != p["slug"] for m in more): more.append({"slug": p["slug"], "title": p["title"]})
        if len(more) == 3: break
    src = {"slug": best["slug"], "title": best["title"]}
    return {"answer": best["text"][:800], "source": src, "more": more, "sources": [src, *more], "automated": True}


@router.get("/public/help/ask/status")
def status(db: Session = Depends(get_db)): return {"on": True, "langs": langs(db)} if on(db) else {"on": False}


LANGS = ("en", "hi", "ta", "hinglish")


def langs(db: Session) -> list[str]:
    from .config_resolver import resolve
    want = ((resolve(db, None) or {}).get("landingHelpAskSettings") or {}).get("langs")
    got = [l for l in dict.fromkeys(want) if l in LANGS] if isinstance(want, list) else []
    return got or list(LANGS)


class VoteIn(BaseModel):
    slug: str = Field(..., min_length=1, max_length=120, pattern=r"^[a-z0-9][a-z0-9-]*$")
    helpful: bool


@router.post("/public/help/ask/vote", dependencies=[Depends(ip_limit("help_vote"))])
def vote(b: VoteIn, db: Session = Depends(get_db)):
    """Was this helpful? Only for a published help article; nothing about the visitor is kept."""
    if not on(db): raise HTTPException(404, "Not found")
    from .help_center import _articles, _ctx, _bump
    if all(a["slug"] != b.slug for a in _articles(db, _ctx(None, "web", None, None, None, None, None))): raise HTTPException(404, "No such help article")
    _bump(db, "helpStats", b.slug, "askHelpful" if b.helpful else "askUnhelpful"); db.commit()
    return {"ok": True}


@router.get("/public/help/ask", dependencies=[Depends(ip_limit("help_search"))])
def ask(q: str = Query(..., min_length=2, max_length=200), lang: str = Query("en", pattern="^(en|hi|ta|hinglish)$"), db: Session = Depends(get_db)):
    if not on(db): raise HTTPException(404, "Not found")
    from .help_center import _articles, _ctx, record_miss
    from .raji_care import level, words as care
    if (how := level(q)): said = care(db, q, "hi-Latn" if lang == "hinglish" else lang)[0]
    out = answer(q, _articles(db, _ctx(None, "web", None, "en" if lang == "hinglish" else lang, None, None, None)))
    if how: return {**out, "answer": said if how == "care" or not out["answer"] else f"{said}\n\n{out['answer']}"}      # nothing of it is kept
    if out["answer"] is None: record_miss(db, q); db.commit()      # scrubbed and capped (vibeloop2 MED)
    return out
