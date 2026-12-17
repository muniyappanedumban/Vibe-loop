"""Monetization eligibility (EM-13-115): clear, admin-set criteria a creator must meet before earning on Glow
(tips/Props, Kiosk sales, Backstage Pass, paid Loops, payouts).

Criteria live in KV monetization/eligibility and are edited in Admin (finance.write). Each rule returns pass/fail and
a plain reason, so the app can say exactly what is missing — never a black box, never a paid shortcut ("no purchased
verification outcome"). Adult-only is fixed (paid/professional features are 18+, owner rule) and cannot be switched off.
Payouts additionally need KYC (payouts.kyc_ok) — that stays where it is.

`eligible(db, user)` is the one hook for the money routes (owned by vibeloop3, #400/#405); this module does not edit
them. Posts flagged "experimental – do not monetize" (PRD-071, vibeloop2) are a per-post choice, read through
`post_monetizable()` when that module exists.
"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .adult import is_known_adult
from . import models as M
from .db import get_db
from .perms import perm
from .security import audit, current_user

router = APIRouter()
DAY = 86_400_000
# Off until the owner approves thresholds (the numbers below are proposals); off = existing rule: not a teen, not suspended.
DEFAULTS = {"enabled": False, "minAccountDays": 30, "minFollowers": 100, "minPosts": 5, "maxCopyrightStrikes": 0, "requireVerifiedEmailOrPhone": True, "minViews30": 0}      # minViews30: views of their posts in the last 30 days; 0 = no such rule


def criteria(db: Session) -> dict:
    r = db.get(M.KV, ("monetization", "eligibility")); v = (r.value if r else None) or {}
    return {**DEFAULTS, **{k: v[k] for k in v if k in DEFAULTS}}


def _strikes(db: Session, uid: str) -> int:
    try:
        from .routes_copyright import CopyrightNotice
        return db.scalar(select(func.count()).select_from(CopyrightNotice).where(CopyrightNotice.author_id == uid, CopyrightNotice.status == "taken_down")) or 0
    except Exception:  # module absent on an older branch
        return 0


def check(db: Session, u: M.User) -> dict:
    c = criteria(db); prof = u.profile or {}
    followers = db.scalar(select(func.count()).select_from(M.Edge).where(M.Edge.kind == "follow", M.Edge.target == u.id)) or 0
    posts = db.scalar(select(func.count()).select_from(M.Post).where(M.Post.author_id == u.id, M.Post.hidden == False)) or 0  # noqa: E712
    days = max(0, (M.now_ms() - (u.created_at or M.now_ms())) // DAY)
    strikes = _strikes(db, u.id)
    adult = is_known_adult(u)  # same rule as business ads: a known adult
    rules = [
        {"id": "adult", "ok": adult, "need": "18 or older", "have": "adult" if adult else ("under 18" if prof.get("teen") else "birth date not set"),
         "fix": "Add your date of birth in Edit profile." if not prof.get("teen") else "Earning features open when you turn 18."},
        {"id": "good_standing", "ok": not u.suspended, "need": "account in good standing", "have": "suspended" if u.suspended else "ok", "fix": "Resolve the account restriction with support."},
        {"id": "account_age", "ok": days >= c["minAccountDays"], "need": f"account at least {c['minAccountDays']} days old", "have": f"{days} days", "fix": "Keep posting — this unlocks with time."},
        {"id": "followers", "ok": followers >= c["minFollowers"], "need": f"{c['minFollowers']} followers", "have": str(followers), "fix": "Grow your audience with original posts."},
        {"id": "posts", "ok": posts >= c["minPosts"], "need": f"{c['minPosts']} visible posts", "have": str(posts), "fix": "Share more original posts."},
        {"id": "copyright", "ok": strikes <= c["maxCopyrightStrikes"], "need": f"at most {c['maxCopyrightStrikes']} copyright takedowns", "have": str(strikes), "fix": "Only post content you own or have rights to; appeal mistaken takedowns."},
    ]
    if c["requireVerifiedEmailOrPhone"]:
        v = bool(getattr(u, "email_verified", False) or getattr(u, "phone_verified", False))
        rules.append({"id": "verified_contact", "ok": v, "need": "verified email or phone", "have": "verified" if v else "not verified", "fix": "Verify your email or phone in Settings."})
    if c["minViews30"]:
        from .activity import today
        from .models_signals import PostView as V
        n = db.scalar(select(func.count()).select_from(V).join(M.Post, M.Post.id == V.post_id).where(M.Post.author_id == u.id, M.Post.hidden == False, V.day >= today(M.now_ms() - 30 * DAY))) or 0  # noqa: E712
        rules.append({"id": "views", "ok": n >= c["minViews30"], "need": f"{c['minViews30']} views in the last 30 days", "have": str(n), "fix": "Share posts and videos people want to watch."})
    ok = all(r["ok"] for r in rules) if c["enabled"] else (not prof.get("teen") and not u.suspended)
    return {"eligible": ok, "rulesOn": c["enabled"], "rules": rules,
            "note": "Criteria are the same for everyone and can't be bought. Payouts also need identity (KYC) verification."}


def eligible(db: Session, u: M.User) -> bool:
    """Hook for creator-side money routes: True when this person may earn."""
    return check(db, u)["eligible"]


def post_monetizable(db: Session, post_id: str) -> bool:
    """False for posts the creator marked "experimental – do not monetize" (PRD-071), once that module is present."""
    try:
        from .routes_creator_tools import is_experimental  # type: ignore  # vibeloop2 PRD-071
        return not is_experimental(db, post_id)
    except Exception:
        return True


@router.get("/me/monetization/eligibility")
def my_eligibility(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return check(db, u)


class CriteriaIn(BaseModel):
    enabled: bool = True
    minAccountDays: int = Field(ge=0, le=3650); minFollowers: int = Field(ge=0, le=10_000_000); minPosts: int = Field(ge=0, le=100_000)
    maxCopyrightStrikes: int = Field(ge=0, le=100); requireVerifiedEmailOrPhone: bool = True; minViews30: int | None = Field(None, ge=0, le=1_000_000_000)      # not sent: stays as it is
    reason: str = Field(min_length=3, max_length=200)


@router.get("/admin/monetization/eligibility")
def get_criteria(a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    return {**criteria(db), "adultOnly": True}


@router.put("/admin/monetization/eligibility")
def put_criteria(b: CriteriaIn, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    before = criteria(db); new = {**before, **b.model_dump(exclude={"reason"}, exclude_none=True)}
    db.merge(M.KV(ns="monetization", key="eligibility", value=new))
    audit(db, a.handle, "monetization.eligibility", f"{before} -> {new} · {b.reason}"); db.commit()
    return {**criteria(db), "adultOnly": True}
