"""R71 area 3 (vibeloop2): abuse and bullying in PUBLIC Glow comments are folded, not removed — the viewer sees "may be hurtful, tap to
see" and the text is still there on tap (owner: "hides abuse; the user can still see it on tap"). OFF by default (features.ai_abuse).
- Decided when comments are READ (no stored flag): works on old comments too, and turning the switch off undoes it at once.
  The writer always sees their own comment unfolded. Nothing is deleted, nobody is told, reports work as before.
- Rules: word lists per language (English, Hindi/Hinglish, Tamil/Tanglish) — named reason; whole words only.
- Learned: comments staff removed after a harassment report, or 2+ different people reported for harassment, on public posts of
  non-private accounts (positive) vs 7-day-old public comments never reported or held (negative). Same tiny classifier as ai_spam.
- Hush: never read, never trained on."""
from __future__ import annotations
import re, zlib
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, ai
from . import ai_signup as NB

NAME, BAR, DAY = "abuse", 0.8, 86_400_000
# STRONG: slurs and self-harm taunts — one is enough. WEAK: everyday rude words — common in banter, so two are needed (vibeloop5).
# Latin-script (romanised) whole words only; Devanagari/Tamil script isn't matched by the rules (the model can learn it).
STRONG = ("retard", "kill yourself", "kys", "go die", "chutiya", "chutiye", "bhosdi", "madarchod", "behenchod", "randi", "harami",
          "thevidiya", "koothi", "punda", "otha")
WEAK = ("idiot", "stupid", "moron", "loser", "ugly", "fatso", "shut up", "worthless", "dumb", "kutta", "kutte", "kamina", "kamine", "gadha",
        "bewakoof", "pagal", "saala", "loosu", "lusu", "naaye", "naai", "porukki", "erumai", "panni")
def _re(ws): return re.compile(r"(?<![a-z])(" + "|".join(sorted({re.escape(w) for w in ws}, key=len, reverse=True)) + r")(?![a-z])")
RE_S, RE_W = _re(STRONG), _re(WEAK)


def rule(x: dict) -> dict:
    t = str(x.get("text") or "").lower()[:1000]
    s, w = set(RE_S.findall(t)), set(RE_W.findall(t))
    sc = 0.85 if s else 0.0
    sc = min(1.0, sc + 0.45 * len(w))
    return {"score": round(sc, 2), "why": ["hurtful words"] if sc >= BAR else [], "by": "rules"}


def _x(t: str) -> dict: return {"handle": "", "name": t[:200]}


def build(db: Session) -> tuple[list, list]:
    from .ai_spam import DAY as _D  # noqa: F401  same windows as the spam builder
    tgt = func.substr(M.Report.target, 9); rc = ("harassment", "bullying", "hate", "abuse")
    upheld = set(db.scalars(select(tgt).where(M.Report.target.like("comment:%"), M.Report.reason_code.in_(rc), M.Report.status.in_(("removed", "actioned")))).all())
    many = set(db.scalars(select(tgt).where(M.Report.target.like("comment:%"), M.Report.reason_code.in_(rc)).group_by(tgt)
                          .having(func.count(func.distinct(M.Report.reporter_id)) >= 2)).all())
    bad_ids = list(upheld | many)[:5000]; anyrep = select(tgt).where(M.Report.target.like("comment:%"))
    pub = (select(M.Comment.text, M.User.social, M.Comment.by).join(M.Post, M.Post.id == M.Comment.post_id).join(M.User, M.User.id == M.Post.author_id)
           .where(M.Post.audience == "public"))
    def public(rs):      # and only comments whose writer is an adult with AI features on
        ok = ai.agreeing(db, [by for _, _, by in rs]); return [t for t, soc, by in rs if by in ok and not (((soc or {}).get("privacy") or {}).get("privateAccount"))]
    bad = public(db.execute(pub.where(M.Comment.id.in_(bad_ids))).all()) if bad_ids else []
    good = public(db.execute(pub.where(M.Comment.at < M.now_ms() - 7 * DAY, M.Comment.held == False, M.Comment.id.not_in(anyrep)).limit(20000)).all())   # noqa: E712
    rows = [{"source": "glow_comment", "module": "glow", "x": _x(t), "y": 1} for t in bad] + [{"source": "glow_comment", "module": "glow", "x": _x(t), "y": 0} for t in good]
    ai.no_hush(rows); rows.sort(key=lambda r: zlib.crc32(NB.text(r["x"]).encode()))
    return [r for i, r in enumerate(rows) if i % 5], [r for i, r in enumerate(rows) if i % 5 == 0]


def predict(blob: bytes, x: dict) -> dict:
    p = NB.prob(blob, NB.text(_x(str(x.get("text") or "")))); r = rule(x)
    return {"score": round(max(p, r["score"]), 2), "why": r["why"] or (["looks like comments people reported as hurtful"] if p >= BAR else []), "by": "model"}


def score(blob: bytes, held: list) -> float:
    if not held: return 0.0
    hit = [[0, 0], [0, 0]]
    for r in held: hit[r["y"]][int(predict(blob, {"text": r["x"]["name"]})["score"] >= BAR) == r["y"]] += 1
    return round(sum(hit[k][1] / max(1, sum(hit[k])) for k in (0, 1)) / 2, 3)


ai.register(ai.Spec(NAME, ("glow",), 0.7, rule, build, NB.train, predict, score))


from .config_resolver import BASE as _BASE
_BASE["features"].setdefault("kindNudge", False)


def kind_nudge(db: Session, u: M.User, text: str) -> str | None:
    """Before a comment is posted: a gentle question when the words look hurtful (one strong word or two everyday rude ones).
    The person can still post it — the app resends with confirmed=true. Rules only (fast, no model, no storage). OFF by default."""
    try:
        from .realtime import feature
        if not feature(db, u, "kindNudge"): return None
        return "This might come across as hurtful. Post it anyway?" if rule({"text": text})["score"] >= BAR else None
    except Exception: return None


def fold(db: Session, me: M.User, c: M.Comment) -> dict | None:
    """For comment_json: {"reason": ...} when this viewer should see the comment folded; None otherwise. Never raises."""
    try:
        if c.by == me.id or not c.text or not ai.on(db, me, NAME, "glow"): return None
        a = ai.answer(db, NAME, "glow", {"text": c.text}, me)
        return {"reason": "May be hurtful"} if a["score"] >= BAR else None
    except Exception as e:
        ai.log.warning("abuse fold skipped: %s", type(e).__name__); return None
