"""R71 area 2 (vibeloop2): spam and scam score for PUBLIC Glow comments. Above the bar the comment is HELD — the existing hold the
author already reviews (commentGuard): nothing is deleted, the writer isn't told, the author can let it through.
- Hush: no content is read or trained on (owner rule). In Hush this model has no mode; scam-link warnings there stay on the device.
- Training (comments on PUBLIC posts of non-private accounts only): comments staff removed after a spam/scam report, or that 2+ different people reported as spam/scam (positive), vs
  comments 7+ days old with no report and no hold (negative). Rows are source="glow_comment" → ai.no_hush checks them.
- Same small model as the sign-up check (hashed 3-grams, naive Bayes, JSON, a few KB, < 1 ms). OFF / missing / broken → the rules.
- Switch: features.ai_spam (OFF)."""
from __future__ import annotations
import re, zlib
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, ai
from . import ai_signup as NB   # the shared tiny classifier (grams / train / score)

NAME, BAR, DAY = "spam", 0.8, 86_400_000
RULES = ((re.compile(r"(t\.me/|wa\.me/|bit\.ly/|tinyurl\.|telegram\.me|chat\.whatsapp)"), 0.4, "a chat or short link"),
         (re.compile(r"(?<![a-z])(otp|kyc|upi pin|lottery|jackpot|double your money|guaranteed returns?|investment plan|work from home|earn \S*\s?(daily|per day))(?![a-z])"), 0.5, "money-scam words"),
         (re.compile(r"(?<!\d)(\+?91[\s-]?)?[6-9](?:[ -]?\d){9}(?!\d)"), 0.3, "a phone number"),      # also written in groups: 98765 43210, 98765-43210
         (re.compile(r"(?<![a-z])(dm me|check my (bio|profile)|follow back|f4f|free followers)(?![a-z])"), 0.4, "asks people to go elsewhere"),
         (re.compile(r"(.)\1{7,}"), 0.2, "the same character again and again"))


def rule(x: dict) -> dict:
    s = str(x.get("text") or "").lower()[:1000]; why = []; sc = 0.0
    for rx, w, words in RULES:
        if rx.search(s): why.append(words); sc += w
    return {"score": round(min(1.0, sc), 2), "why": why, "by": "rules"}


def _x(t: str) -> dict: return {"handle": "", "name": t[:200]}   # the shared classifier reads handle + name; a comment rides as the name


def build(db: Session) -> tuple[list, list]:
    tgt = func.substr(M.Report.target, 9)   # "comment:<id>"
    rep = select(tgt.label("cid")).where(M.Report.target.like("comment:%"), M.Report.reason_code.in_(("spam", "scam")))
    upheld = set(db.scalars(rep.where(M.Report.status.in_(("removed", "actioned")))).all())   # staff took it down; "resolved" can mean dismissed
    many = set(db.scalars(select(tgt).where(M.Report.target.like("comment:%"), M.Report.reason_code.in_(("spam", "scam")))
                          .group_by(tgt).having(func.count(func.distinct(M.Report.reporter_id)) >= 2)).all())
    bad_ids = list(upheld | many)[:5000]
    anyrep = select(tgt).where(M.Report.target.like("comment:%"))
    pub = (select(M.Comment.text, M.User.social, M.Comment.by).join(M.Post, M.Post.id == M.Comment.post_id).join(M.User, M.User.id == M.Post.author_id)
           .where(M.Post.audience == "public"))                            # PUBLIC posts only: never a circle / "only me" / private account's
    def public(rs):      # and only comments whose writer is an adult with AI features on
        ok = ai.agreeing(db, [by for _, _, by in rs]); return [t for t, soc, by in rs if by in ok and not (((soc or {}).get("privacy") or {}).get("privateAccount"))]
    bad = public(db.execute(pub.where(M.Comment.id.in_(bad_ids))).all()) if bad_ids else []
    good = public(db.execute(pub.where(M.Comment.at < M.now_ms() - 7 * DAY, M.Comment.held == False,   # noqa: E712
                                       M.Comment.id.not_in(anyrep)).limit(20000)).all())
    rows = [{"source": "glow_comment", "module": "glow", "x": _x(t), "y": 1} for t in bad] + [{"source": "glow_comment", "module": "glow", "x": _x(t), "y": 0} for t in good]
    ai.no_hush(rows)
    rows.sort(key=lambda r: zlib.crc32(NB.text(r["x"]).encode()))
    return [r for i, r in enumerate(rows) if i % 5], [r for i, r in enumerate(rows) if i % 5 == 0]


def predict(blob: bytes, x: dict) -> dict:
    p = NB.prob(blob, NB.text(_x(str(x.get("text") or "")))); r = rule(x)
    return {"score": round(max(p, r["score"]), 2), "why": r["why"] or (["looks like comments people reported"] if p >= BAR else []), "by": "model"}


def score(blob: bytes, held: list) -> float:
    if not held: return 0.0
    hit = [[0, 0], [0, 0]]
    for r in held: hit[r["y"]][int(predict(blob, {"text": r["x"]["name"]})["score"] >= BAR) == r["y"]] += 1
    return round(sum(hit[k][1] / max(1, sum(hit[k])) for k in (0, 1)) / 2, 3)


ai.register(ai.Spec(NAME, ("glow",), 0.7, rule, build, NB.train, predict, score))


def should_hold(db: Session, author: M.User | None, text: str) -> bool:   # not signup_proof.hold (the address lock): a spam verdict for a comment
    """Called while a comment is written. True = hold it for the author's review. OFF / any error → False (never blocks a comment)."""
    try:
        with db.begin_nested():
            if not ai.on(db, author, NAME, "glow"): return False
            return ai.answer(db, NAME, "glow", {"text": text}, author)["score"] >= BAR
    except Exception as e:
        ai.log.warning("spam check skipped: %s", type(e).__name__); return False
