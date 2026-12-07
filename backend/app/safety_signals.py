"""Signals for staff, never a punishment. features.safetySignals, OFF.

1. An adult who writes first to many people under 18 who aren't their friends gets one flag in Admin → Spam (safety.minorContacts in 7 days).
   The flag holds a number: no names, no message text. Its kind is neutral because a person's data export lists the kinds of their flags.
2. Reports from new accounts (spam.newAccountHours) don't hide a post by themselves. When as many new accounts report one post as it takes to hide it,
   staff get one incident. The reports themselves stay in the queue. Reports about children or sexual content always count, whoever sends them.
Not full cover: a first contact by a call, or by adding somebody to a group, isn't counted."""
import hashlib, re
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M

HOUR, DAYS = 3_600_000, 7
CHILDREN = re.compile(r"child|minor|under.?age|under.?18|kid|teen|sex|nud|porn|intimate|csam|csae|pocso|grooming", re.I)
KIND, COUNTING, WAVE = "new_contacts", "counting", "report_wave"


def first_message(db: Session, u: M.User, c: M.Conv) -> None:
    """Before a message is stored. The count is kept in the caller's transaction, so a refused message isn't counted."""
    if c.group or c.last_at is not None: return          # last_at: something was delivered here before, so this isn't a first message
    from .adult import is_known_adult, is_minor
    from .realtime import feature
    from .user_app import setting
    from .v2common import are_friends
    other = next((i for i in c.members if i != u.id), None)
    if not other or not is_known_adult(u) or not is_minor(db.get(M.User, other)) or are_friends(db, u.id, other): return
    if not feature(db, u, "safetySignals") or not (limit := setting(db, "safety.minorContacts")): return
    db.execute(select(M.User.id).where(M.User.id == u.id).with_for_update(key_share=True))     # two first messages at once count as two
    db.flush()      # the session doesn't by itself: what this transaction counted before is seen, and not read over
    now = M.now_ms(); since = now - DAYS * 24 * HOUR
    rows = db.scalars(select(M.SpamFlag).where(M.SpamFlag.user_id == u.id, M.SpamFlag.kind == KIND).order_by(M.SpamFlag.id.desc()).execution_options(populate_existing=True)).all()
    if any(r.status != COUNTING and r.at > since for r in rows): return          # staff have it already, or cleared it this week
    row = next((r for r in rows if r.status == COUNTING), None)
    # "<hour>.<chat>" for each, so that a planned message (checked when planned and when sent) counts once
    seen = [x for x in (row.detail.split() if row else []) if int(x.split(".")[0]) * HOUR > since]
    chat = hashlib.sha256(c.id.encode()).hexdigest()[:6]
    if chat in {x.split(".")[1] for x in seen}: return
    seen.append(f"{now // HOUR}.{chat}")
    if not row: row = M.SpamFlag(user_id=u.id, kind=KIND, status=COUNTING); db.add(row)
    row.at = now
    if len(seen) >= limit: row.status, row.detail = "open", f"Adult who wrote first to {len(seen)} people under 18 in {DAYS} days, none of them friends"
    else: row.detail = " ".join(seen)


def reporters(db: Session, u: M.User, post: M.Post, limit: int, since: int = 0) -> int:
    """How many different people's reports count towards hiding this post. since: staff looked and kept it then; earlier reports don't count again."""
    from .realtime import feature
    from .user_app import setting
    q = select(func.count(func.distinct(M.Report.reporter_id))).where(M.Report.target == post.id, M.Report.at > since)
    hours = setting(db, "spam.newAccountHours")
    if not hours or not feature(db, u, "safetySignals"): return db.scalar(q) or 0
    if any(CHILDREN.search(x or "") for x in db.scalars(select(M.Report.reason).where(M.Report.target == post.id, M.Report.at > since).distinct().limit(200))): return db.scalar(q) or 0
    now = M.now_ms()
    old = db.scalar(q.join(M.User, M.User.id == M.Report.reporter_id).where(M.User.created_at <= now - hours * HOUR)) or 0
    new = (db.scalar(q) or 0) - old
    if new >= limit > old and not db.scalar(select(M.Incident.id).where(M.Incident.kind == WAVE, M.Incident.at > now - DAYS * 24 * HOUR, M.Incident.detail.like(f"{post.id} %")).limit(1)):
        from .routes_trust import incident
        incident(db, "Many new accounts reported one post", "medium", WAVE, f"{post.id} reported by {new} new accounts. It is not hidden: check the post and the reports.", post.author_id)
    return old
