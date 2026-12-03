"""Old job applications go with the retention run: those to a job that closed cvAfterJobCloseDays ago, with the note and the contact details (the applicant's own file stays theirs).
Deleted only while features.jobApplicationsExpire is ON (OFF by default); the dry run counts them either way. Kept while a complaint is open: about the job, or by the applicant about the one who posted
it, or the other way round. A complaint that doesn't say about whom, or about something that is gone, counts as one about the other. They go with the next run after it is closed."""
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE, resolve
from .feature_registry import META

BASE["features"].setdefault("jobApplicationsExpire", False); META["jobApplicationsExpire"] = ("core", "vibeloop2", "privacy", [])
OWNER = ("author_id", "user_id", "owner_id", "creator_id", "sender")

def _about(db: Session, target: str) -> str | None:
    """Whose it is, or None: not known."""
    from .report_target import _kinds
    kind, sep, i = target.partition(":"); kinds = _kinds()
    for m in ([kinds[kind]] if sep and kind in kinds else [] if sep else [M.User, M.Post, M.Spark, M.Comment]):
        if (x := db.get(m, i if sep else target)) is not None: return x.id if m is M.User else next((v for f in OWNER if (v := getattr(x, f, None))), None)
    return None

def _complaints(db: Session, people: set[str], jobs: set[str]) -> tuple[set[tuple[str, str | None]], set[str]]:
    from .report_target import GENERAL
    from .routes_speakup import CATEGORIES, DONE, target_info
    pairs, held = set(), set(); T, R = M.Ticket, M.Report
    for t in db.scalars(select(T).where(T.status.not_in(DONE), T.reporter_id.in_(people), T.category.in_(CATEGORIES))): pairs.add((t.reporter_id, (target_info(db, t) or {}).get("userId")))
    for r in db.scalars(select(R).where(R.status == "open", R.reporter_id.in_(people), R.target != GENERAL)): pairs.add((r.reporter_id, _about(db, r.target)))      # a general one has a ticket
    held |= {t.removeprefix("job:") for t in db.scalars(select(R.target).where(R.status == "open", R.target.in_([f"job:{j}" for j in jobs])))}
    held |= set(db.scalars(select(T.target_id).where(T.status.not_in(DONE), T.target_type == "job", T.target_id.in_(jobs)))); return pairs, held

def run(db: Session, dry: bool, now: int, days: int) -> int:
    """How many go (dry: would go). Caller commits."""
    if not days or (not dry and resolve(db, None)["features"].get("jobApplicationsExpire") is not True): return 0
    A, J = M.JobApplication, M.JobPost; n, last = 0, ""
    while rows := db.execute(select(A.id, A.applicant_id, J.owner_id, J.id).join(J, J.id == A.job_id).where(J.status == "closed", J.closed_at < now - days * 86_400_000, A.id > last).order_by(A.id).limit(500)).all():
        last = rows[-1][0]; pairs, held = _complaints(db, {x for r in rows for x in r[1:3]}, {r[3] for r in rows})
        go = [i for i, a, o, j in rows if j not in held and not {(a, o), (o, a), (a, None), (o, None)} & pairs]; n += len(go)
        if go and not dry: db.execute(delete(A).where(A.id.in_(go)).execution_options(synchronize_session=False))
    return n
