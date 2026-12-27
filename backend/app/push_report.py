"""Delivery report of notices on phones (admin audit G9, 27 Dec). Reads only what push.py (push_sends) and deadletter.py (tries) already write; counts, never a name, a title or a text.
  GET /admin/push/report?days=     by kind, by day (India) and why some did not go out; how many wait for another try and how many were given up
"delivered" is what the phone's own notice service confirmed. It never means that somebody read it. A notice that was tried again counts once for each try."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .deadletter import DeadLetter
from .perms import perm
from .push import CATEGORY

router = APIRouter(tags=["push"])
DAY, IST = 86_400_000, 19_800_000
WORDS = {"no_device": "No phone is signed in", "account_unavailable": "Account closed or paused", "push_off": "The person switched phone notices off", "off": "The person muted the sender", "category_off": "The person switched this group off",
         "type_off": "The person switched this kind off", "quiet_hours": "Quiet hours", "paused": "The person paused notices", "focus": "Quiet mode", "digest": "Waits for the daily summary", "evening": "Waits for the evening",
         "hourly_limit": "The person's own hourly limit", "rules": "The person's own rules", "hush_off": "Hush notices are off", "module_off": "This part is off", "feature_off": "This part is off",
         "DeviceNotRegistered": "The app is no longer on that phone", "InvalidCredentials": "The key for phone notices is missing or wrong", "MessageRateExceeded": "Too many at once to one phone", "MessageTooBig": "The notice was too long",
         "MismatchSenderId": "The key belongs to another app"}
def why(status: str, error: str) -> str:
    """Plain words. Nothing of an unknown error is passed on: a held notice's line carries its title."""
    if status == "capped": return "The daily limit for one person"
    if status == "sandboxed": return "Test mode: nothing is sent"
    if error.startswith(("Expo unreachable", "HTTP ", "no answer")): return "The notice service did not answer"
    if error.startswith("FCM"): return "This phone's app is too old for our notices"
    return WORDS.get(error, "Another reason")

@router.get("/admin/push/report")
def report(days: int = Query(7, ge=1, le=30), a: M.User = Depends(perm("ops.read")), db: Session = Depends(get_db)):
    P, now = M.PushSend, M.now_ms(); first = (now + IST) // DAY - days + 1; since = first * DAY - IST
    kind = case((P.kind.startswith("c:"), "campaign"), else_=P.kind).label("k"); day = func.div(P.at + IST, DAY).label("d")
    state = {"sent": "waiting", "delivered": "delivered", "failed": "failed", "skipped": "skipped"}; new = lambda: {"waiting": 0, "delivered": 0, "failed": 0, "skipped": 0, "held": 0}  # noqa: E731
    kinds: dict = {}; by_day = {first + i: new() for i in range(days)}; reasons: dict = {}
    for k, d, s, n in db.execute(select(kind, day, P.status, func.count()).where(P.at >= since).group_by("k", "d", P.status)).all():
        col = state.get(s, "held"); row = kinds.setdefault(k, {"kind": k, "group": "marketing" if k == "campaign" else CATEGORY.get(k, "account"), **new()}); row[col] += n
        if int(d) in by_day: by_day[int(d)][col] += n
    # a held notice's error is its title: the title is never read here, so those are grouped by their state alone
    err = case((P.status.in_(("failed", "skipped")), P.error), else_="").label("e")
    for s, e, n in db.execute(select(P.status, err, func.count()).where(P.at >= since, P.status.notin_(("sent", "delivered"))).group_by(P.status, "e")).all():
        x = (("failed" if s == "failed" else "skipped" if s == "skipped" else "held"), why(s, e or "")); reasons[x] = reasons.get(x, 0) + n
    letters = dict(db.execute(select(DeadLetter.status, func.count()).where(DeadLetter.source == "push", (DeadLetter.status == "open") | (DeadLetter.at >= since)).group_by(DeadLetter.status)).all())
    return {"days": days, "since": since, "kinds": sorted(kinds.values(), key=lambda r: -sum(v for v in r.values() if isinstance(v, int))),
            "byDay": [{"at": d * DAY - IST, **v} for d, v in by_day.items()], "reasons": [{"state": s, "why": w, "count": n} for (s, w), n in sorted(reasons.items(), key=lambda i: -i[1])],
            "tries": {"open": letters.get("open", 0), "arrived": letters.get("done", 0), "givenUp": letters.get("dropped", 0)}}
