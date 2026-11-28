"""CAT10K M100.A01 Important digest (vibeloop4): the wellbeing preference digest = "daily" was stored but never sent.
Now, once a day at 20:00 local time (wellbeing tzOffset, IST by default), people who chose it get ONE notice that sums up
what they haven't read in the last 24 hours — "3 comments, 2 follows, 1 meeting" — instead of a stream of pings.
  GET /me/digest/preview   what tonight's digest would say (for the settings screen)
Nothing is sent when there's nothing unread. The digest notice itself is kind "digest" and never counted in the next one.
"""
import datetime as dt
from collections import Counter
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db, SessionLocal
from . import models as M
from .security import current_user
from . import catalog10k as K

router = APIRouter()
ITEM = K.item_id(100, 1, 2)
HOUR = 20
LABEL = {"comment": "comment", "reaction": "reaction", "follow": "new follower", "mention": "mention", "meeting": "meeting update",
         "message": "message", "system": "update", "social": "activity"}


def summary(db: Session, uid: str, now_ms: int) -> tuple[int, str]:
    rows = db.scalars(select(M.Notice.kind).where(M.Notice.user_id == uid, M.Notice.read == False, M.Notice.kind != "digest",  # noqa: E712
                                                 M.Notice.at > now_ms - 86_400_000)).all()
    c = Counter(rows)
    parts = [f"{n} {LABEL.get(k, k)}{'s' if n != 1 else ''}" for k, n in c.most_common(4)]
    return sum(c.values()), ", ".join(parts)

@router.get("/me/digest/preview")
def preview(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    K.require_on(db, ITEM, "glow")
    from .routes_wellbeing import prefs_of
    n, text = summary(db, u.id, M.now_ms())
    return {"on": prefs_of(db, u.id)["digest"] == "daily", "hourLocal": HOUR, "unread": n, "text": text or "Nothing new"}

def send_digests(db: Session, now_ms: int | None = None) -> int:
    if not K.enabled(K.state(db), ITEM, "glow"): return 0
    from .routes_wellbeing import WellbeingPrefs, DEFAULTS
    now_ms = now_ms or M.now_ms(); sent = 0
    for row in db.scalars(select(WellbeingPrefs)):
        p = {**DEFAULTS, **(row.prefs or {})}
        if p.get("digest") != "daily": continue
        local = dt.datetime.fromtimestamp(now_ms / 1000, dt.timezone.utc) + dt.timedelta(minutes=p["tzOffset"])
        day = local.strftime("%Y-%m-%d")
        if local.hour != HOUR or p.get("digestLast") == day: continue
        n, text = summary(db, row.user_id, now_ms)
        if K.enabled(K.state(db), K.item_id(83, 8, 1), "hush"):      # CAT10K M083.A08: fold Hood activity into the same evening notice
            from .routes_hood_discovery import hood_activity
            u = db.get(M.User, row.user_id); hoods = hood_activity(db, u, now_ms - 86_400_000) if u else []
            if hoods:
                n += len(hoods); text = ", ".join(x for x in (text, f"activity in {len(hoods)} Hood{'s' if len(hoods) != 1 else ''} ({hoods[0]['name']}…)") if x)
        row.prefs = {**p, "digestLast": day}
        if n:
            db.add(M.Notice(user_id=row.user_id, kind="digest", title=f"Today: {n} thing{'s' if n != 1 else ''} you haven't seen", body=text, route="Notifications", params={}))
            sent += 1
    db.commit(); return sent

def digest_loop(stop, every_sec: float = 600):
    import logging
    while not stop.wait(every_sec):
        db = SessionLocal()
        try:
            send_digests(db)
            from .routes_pref_tools import backup_reminders; backup_reminders(db)   # CAT10K M095.A08
        except Exception: logging.getLogger("vibeloop").exception("digest failed"); db.rollback()
        finally: db.close()
