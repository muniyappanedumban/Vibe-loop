"""UX 49, 58 and 59 (admin): the one list of the staff's work queues. For each queue: its name, the admin page that shows it, the rights of its own
list and decisions, and how many wait. The same facts can be kept on every item: priority, who has it and when it is due (its age comes from the
queue itself); app feedback also gets a triage state. Staff notes only, people never see them, so there is no switch.
Kept in KV ns "work_meta", key "<queue>:<item id>"; the queues' own rows are never changed here. Every change is audited.
  GET /admin/work-meta/{queue}            {id: {priority, owner, dueAt, state, by, at}}
  PUT /admin/work-meta/{queue}/{item}     {priority?, owner?, dueAt?, state?}   owner "" = nobody, "me" = the one who asks
A new queue: one line in QUEUES, <WorkLine> (or MetaCells) on its rows in the admin (admin/test/workQueues.test.ts looks for both). The shop's desks
are queues too: "shop-<desk>", with the right of the desk's own area."""
import dataclasses
import importlib
from collections.abc import Callable
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import cast, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session, aliased
from . import models as M
from .db import get_db
from .kvutil import kv_lock
from .perms import STAFF_ROLES, perm, user_perms
from .security import audit

router = APIRouter(tags=["admin"])
NS = "work_meta"


# ---------------------------------------------------------------- how many wait: a count for the database, or a number when it can't be asked in one line
def _c(table, *where): return select(func.count()).select_from(table).where(*where)
def _is(col, v): return col.in_(v) if isinstance(v, tuple) else col == v
def _t(module: str, table: str, **is_):
    """How many rows of a table wait. Its module is loaded when somebody asks, not when this file is read."""
    def ask(db: Session):
        T = getattr(importlib.import_module(f"{__package__}.{module}"), table); return _c(T, *(_is(getattr(T, k), v) for k, v in is_.items()))
    return ask
def _kv(ns: str, field: str, v, key: str = ""):
    """The same for things kept in KV; "a.b" is a field inside a field."""
    return lambda db: _c(M.KV, M.KV.ns == ns, *([M.KV.key.like(key)] if key else []), _is(M.KV.value[tuple(field.split(".")) if "." in field else field].as_string(), v))

def _asks(**is_):
    """Requests that wait for a second person; the ones too old to decide are left out (they end by themselves)."""
    def ask(db: Session):
        from .makerchecker import ApprovalRequest as R, settings
        return _c(R, R.status == "pending", R.at >= M.now_ms() - settings(db)["expiryHours"] * 3_600_000, *(_is(getattr(R, k), v) for k, v in is_.items()))
    return ask
def _same_videos(db: Session):      # the card shows a pair only while both are public
    P = M.Post; pub = select(P.id).where(P.hidden.is_(False), P.audience == "public", P.publish_at.is_(None), P.media_kind == "video")
    return _c(M.KV, M.KV.ns == "same_video", M.KV.value["seen"].as_string().is_(None), M.KV.key.in_(pub), M.KV.value["like"].as_string().in_(pub))
def _id_signups(db: Session):
    from .signup_id import kinds, on
    from .trust_models import TrustDoc as D
    if not on(db, None): return 0
    return select(func.count()).select_from(D).join(M.User, M.User.id == D.user_id).where(D.status.in_(("added", "in_review")), D.kind.in_(kinds(db)), M.User.profile["idPending"].as_boolean().is_(True))
def _message_plans(db: Session) -> int:      # only those no colleague of the business can say yes to
    from .biz_plan import NS as P, _others
    asked = [(db.get(M.User, r.key.split(":")[0]), r.value) for r in db.scalars(select(M.KV).where(M.KV.ns == P, M.KV.value["state"].as_string() == "asked").limit(200))]
    return sum(1 for own, v in asked if own and not _others(db, own, v["askedBy"]))
def _offers(db: Session) -> int:
    rows = db.scalars(select(M.KV).where(M.KV.ns == "winback", M.KV.key.like("shop:%"), cast(M.KV.value, JSONB).contains({"items": [{"state": "review"}]})).limit(500))
    return sum(x.get("state") == "review" for r in rows for x in r.value.get("items") or [])
def _held_income(db: Session):
    from .income import IncomeEvent as E
    return _c(select(E.creator_id).where(E.state == "held").group_by(E.creator_id, E.source, E.day, E.ref, E.kind, E.why).subquery())
def _mismatches(db: Session) -> int:
    from .recon_exceptions import current
    return sum(r["status"] == "open" for r in current(db))
def _faults(db: Session): return _c(M.KV, M.KV.ns == "fault", M.KV.value["solved"].as_string() == "false", M.KV.value["last"].as_float() >= M.now_ms() - 30 * 86_400_000)      # the 30 days the page opens with
def _notes(db: Session):      # feedback with words that nobody has looked at yet
    from .routes_app_feedback import NS as F, stale
    W = aliased(M.KV); seen = select(W.key).where(W.ns == NS, W.key == "feedback:" + M.KV.key, W.value["state"].as_string().in_(STATES[1:]))
    return _c(M.KV, M.KV.ns == F, ~stale(), M.KV.value["note"].as_string() != "", ~seen.exists())


@dataclasses.dataclass(frozen=True)
class Queue:
    name: str; page: str; look: str; change: str; waiting: Callable[[Session], object]
    own: bool = False      # the desk keeps priority, owner and due date itself: only counted here

def _q(area: str, page: str, name: str, waiting, change: str = "write", own: bool = False) -> Queue: return Queue(name, page, f"{area}.read", f"{area}.{change}", waiting, own)
from .support_desk import OPEN_STATES as TICKETS      # every state in which a ticket still needs somebody
STATES = ("new", "looking", "planned", "fixed", "wont_fix")
MOST = 5000
# In the order of the first page: people's safety, people, businesses, money, the app itself.
QUEUES: dict[str, Queue] = {
    "alerts": _q("moderation", "safetydesk", "Safety alerts", _kv("safety_alert", "status", "open")),
    "reports": _q("moderation", "moderation", "Open reports", _t("models", "Report", status=("open", "escalated"))),
    "incidents": _q("moderation", "incidents", "Active incidents", _t("models", "Incident", status=("open", "investigating"))),
    "breaches": _q("privacy", "breaches", "Data leaks to handle", _t("models", "Incident", kind="data_breach", status=("open", "investigating"))),
    "emergency": _q("users", "emergency", "Emergency details asked for", _t("emergency", "EmergencyRequest", status="pending")),
    "lawful": _q("security", "lawful", "Police and court requests", _kv("lawful", "status", ("logged", "approved"))),
    "scan": _q("moderation", "scan", "Files waiting for a safety check", _t("models", "MediaFile", scan_status="pending")),
    "spam": _q("moderation", "abuse", "Spam flags", _t("models", "SpamFlag", status="open")),
    "signups": _q("moderation", "safetytools", "New accounts that look odd", _kv("signupReview", "state", "open")),
    "appeals": _q("moderation", "appeals", "Appeals waiting", _t("models", "Appeal", status="open")),
    "privacy": _q("privacy", "privacy", "Open privacy requests", _t("models", "PrivacyRequest", status="pending")),
    "copyright": _q("moderation", "copyright", "Copyright notices", _t("routes_copyright", "CopyrightNotice", status=("open", "countered"))),
    "uploadrights": _q("rights", "uploadrights", "Upload rights to check", _t("rights_uploads", "UploadDeclaration", status=("PENDING_REVIEW", "APPEALED"))),
    "samevideos": _q("moderation", "scan", "Same videos to compare", _same_videos),
    "countedviews": _q("moderation", "scan", "Views waiting for a decision", _t("models_views", "ViewDay", state="held")),
    "sessions": _q("moderation", "workdesk", "Public sessions to check", _t("loop_sessions", "LoopSession", status="review", side="glow")),
    "loopposts": _q("moderation", "workdesk", "Public loop posts to check", _t("loop_posts", "LoopPost", status="review", side="glow")),
    "gifs": _q("content", "gifs", "GIFs to check", _kv("gifs", "shared", "pending")),
    "trust": _q("trust_docs", "trustdesk", "Documents to check", _t("trust_models", "TrustCheck", status="in_review")),
    "idsignups": _q("trust_docs", "trustdesk", "New accounts with an ID to read", _id_signups),
    "badges": _q("users", "badges", "Badges people asked for", _kv("badgeReq", "status", "pending")),
    "special": _q("users", "special", "Special accounts asked for", _kv("special", "state", "asked")),
    "access": _q("config", "accessdesk", "Features people asked for", _t("access_requests", "AccessRequest", status="pending")),
    "followers": _q("moderation", "openwork", "Follower checks creators asked for", _kv("audienceReview", "status", "requested")),
    "pros": _q("moderation", "workdesk", "Professional profiles to check", _kv("pro_verify", "status", "pending")),
    "jobs": _q("moderation", "workdesk", "Jobs to check", _t("models_hiring", "Job", status="pending_review")),
    "leadforms": _q("moderation", "workdesk", "Forms to check", _t("routes_leadforms", "LeadForm", status="held")),
    "orgs": _q("finance", "workdesk", "Companies to check", _kv("org", "verification.status", "pending")),
    "companies": _q("marketing", "enterprise", "Company panels asked for", _t("enterprise_models", "EntRequest", status="new")),
    "companysignin": _q("marketing", "enterprise", "Company sign-ins to approve", _kv("entSso", "status", "waiting")),
    "bizpages": _q("content", "publicwebsite", "Website pages of businesses", _kv("biz_web", "state", "waiting")),
    "colleges": _q("content", "campus", "Colleges that ask", _kv("institution", "state", "asked")),
    "learnplaces": _q("content", "learnroute", "Learning places to check", _kv("learnRoute", "status", "pending", "l:%")),
    "learncerts": _q("content", "learnroute", "Course certificates to check", _kv("learncert", "status", "waiting")),
    "places": _q("config", "travel", "Places people sent", _t("travel", "TravelSuggestion", state="new")),
    "vehicles": _q("config", "travel", "Rental vehicles to check", _t("shop_vehicles", "ShopVehicle", state="new")),
    "stays": _q("config", "travel", "Stays, tours and parking to check", _t("models_mobility", "TravelListing", state="new")),
    "sponsors": _q("marketing", "hooddesk", "Hood sponsors to start", _kv("hoodsponsor", "state", "accepted")),
    "briefs": _q("moderation", "creators", "Brand campaigns to check", _t("marketplace", "Brief", status="review")),
    "ads": _q("adreview", "adsdesk", "Ads to check", _t("models_ads", "Campaign", status="pending")),
    "adpictures": _q("adreview", "adsdesk", "Ad pictures and videos to check", _t("routes_ad_creatives", "AdCreative", status="pending")),
    "messageplans": _q("adreview", "rjiai", "Message plans of businesses", _message_plans),
    "offers": _q("adreview", "rjiai", "Come-back offers of shops", _offers),
    "payouts": _q("payouts", "payouts", "Payouts awaiting approval", _t("models", "Payout", status="pending_review"), "approve"),
    "refunds": _q("refunds", "refunds", "Refunds to send", _t("models_recon", "Refund", status="requested"), "approve"),
    "refundasks": _q("finance", "refunds", "Refunds people asked for", _t("models", "Ticket", category="refund", status="open")),
    "upi": _q("finance", "myupi", "UPI payments to check", _kv("utr_check", "state", "waiting")),
    "payproblems": _q("finance", "myupi", "Payment problems people reported", _kv("pay_problem", "state", "open")),
    "disputes": _q("finance", "disputes", "Payment disputes", _kv("disputes", "status", ("open", "unmatched"))),
    "approvals": _q("finance", "approvals", "Changes waiting for a second person", _asks()),
    "publish": _q("content", "announcements", "Posts and offers waiting for a second person", _asks(action="publish")),
    "settings": _q("config", "settingsapprovals", "Settings waiting for a second person", _asks(target="config.layer")),
    "kyc": _q("finance", "kyc", "Payout details to check", _t("payouts", "CreatorKyc", status="pending")),
    "mismatches": _q("finance", "openwork", "Payments that do not match", _mismatches),
    "adcharges": _q("finance", "openwork", "Ad charges that are disputed", _t("ad_outcomes", "AdBillingEvent", status="disputed")),
    "risk": _q("finance", "txmon", "Payments that look like fraud", _t("routes_risk", "RiskFlag", status="open")),
    "heldincome": _q("income_fraud", "creatorincome", "Views and rewards to look at", _held_income),
    "team": _q("staff_people", "team", "Leave and expenses of our team", _t("employees", "WorkRecord", kind=("leave", "expense"), state="open")),
    "tickets": _q("support", "speakup", "Support tickets open", _t("models", "Ticket", status=TICKETS), own=True),
    "ideas": _q("support", "ideas", "Ideas without an answer", _kv("idea", "status", "open")),
    "feedback": Queue("Feedback nobody looked at", "appfeedback", "analytics.read", "analytics.read", _notes),
    "faults": _q("ops", "health", "Faults in the app and the server", _faults),
    "undelivered": _q("ops", "openwork", "Messages that could not be delivered", _t("deadletter", "DeadLetter", status="open")),
}


def _need(queue: str) -> tuple[str, str]:
    """(to look, to change). A desk of the shop: the right of its own area."""
    if queue.startswith("shop-"):
        from .shop_admin import DESKS, WORK
        if queue[5:] in WORK and (d := DESKS.get(queue[5:])): return f"{d.area}.read", f"{d.area}.write"
    elif (q := QUEUES.get(queue)) and not q.own: return q.look, q.change
    raise HTTPException(404, "Unknown queue")

def _may(db: Session, a: M.User, queue: str, change: bool) -> None:
    need = _need(queue)[1 if change else 0]
    if a.role != "owner" and need not in user_perms(db, a): raise HTTPException(403, f"Requires permission: {need}")


def home(db: Session, a: M.User) -> list[dict]:
    """UX 58, for the first page: every queue this person may open and how many wait in it, in the order of QUEUES, the shop's desks last."""
    from .shop_admin import waiting as shop
    from .report_desk import seen_by
    mine = user_perms(db, a); qs = {k: q for k, q in QUEUES.items() if a.role == "owner" or q.look in mine}
    n = {k: q.waiting(db) for k, q in qs.items()}
    if "reports" in n: n["reports"] = _c(M.Report, M.Report.status.in_(("open", "escalated")), *seen_by(db, a))      # as in their own list
    ask = {k: v for k, v in n.items() if not isinstance(v, int)}      # all in one question to the database
    if ask: n |= dict(zip(ask, db.execute(select(*(v.scalar_subquery() for v in ask.values()))).one(), strict=True))
    return [{"key": k, "name": q.name, "page": q.page, "n": n[k] or 0} for k, q in qs.items()] + shop(db, a)

def critical(db: Session, a: M.User) -> dict[str, int]:
    """What can't wait, for the red notice on the first page. Only what this person may open, only numbers above 0."""
    mine = user_perms(db, a); may = lambda p: a.role == "owner" or p in mine      # noqa: E731
    out: dict[str, int] = {}
    if may("moderation.read"):
        out |= {"incidentsSerious": db.scalar(_c(M.Incident, M.Incident.status.in_(("open", "investigating")), M.Incident.severity.in_(("high", "critical")))),
                "alertsUrgent": db.scalar(_c(M.KV, M.KV.ns == "safety_alert", M.KV.value["status"].as_string() == "open", M.KV.value["urgent"].as_string() == "true"))}
    if may("support.read"): out["ticketsUrgent"] = db.scalar(_c(M.Ticket, M.Ticket.status.in_(TICKETS), M.Ticket.priority == "urgent"))
    if may("privacy.read"):
        from .breaches import board_overdue
        from .routes_retention import DAY, policy
        out |= {"privacyLate": db.scalar(_c(M.PrivacyRequest, M.PrivacyRequest.status == "pending", M.PrivacyRequest.at < M.now_ms() - policy(db)["dsarDueDays"] * DAY)), "breachesLate": len(board_overdue(db, 72))}
    if may("shop_help.read"):
        from . import help_now, shop_drivers_desk
        out["inDanger"] = len(help_now._open(db)) + len(shop_drivers_desk._open(db))
    return {k: v for k, v in out.items() if v}


@router.get("/admin/work-meta/{queue}")
def read(queue: str, a: M.User = Depends(perm()), db: Session = Depends(get_db)):
    """The newest notes first: a queue that ran for years doesn't push today's out."""
    _may(db, a, queue, False)
    rows = db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(f"{queue}:", autoescape=True)).order_by(M.KV.value["at"].as_float().desc().nulls_last()).limit(MOST)).all()
    return {r.key.split(":", 1)[1]: r.value for r in rows}


class MetaIn(BaseModel):
    priority: Literal["urgent", "high", "normal", "low"] | None = None
    owner: str | None = Field(default=None, max_length=40)
    dueAt: int | None = Field(default=None, ge=0)
    clearDue: bool = False
    state: Literal["new", "looking", "planned", "fixed", "wont_fix"] | None = None


@router.put("/admin/work-meta/{queue}/{item}")
def write(queue: str, item: str, b: MetaIn, a: M.User = Depends(perm()), db: Session = Depends(get_db)):
    _may(db, a, queue, True)
    if not item or len(item) > 120: raise HTTPException(400, "Unknown item")
    row = kv_lock(db, NS, f"{queue}:{item}"); v = dict(row.value or {}); before = dict(v)
    if b.priority: v["priority"] = b.priority
    if b.state: v["state"] = b.state
    if b.clearDue: v.pop("dueAt", None)
    elif b.dueAt is not None: v["dueAt"] = b.dueAt
    if b.owner is not None:
        h = a.handle if b.owner == "me" else b.owner.strip()
        if h and not db.scalar(select(M.User.id).where(M.User.handle == h, M.User.role.in_(STAFF_ROLES))): raise HTTPException(400, "No staff member with that handle")
        if h: v["owner"] = h
        else: v.pop("owner", None)
    v["by"], v["at"] = a.handle, M.now_ms(); row.value = v
    changed = {k: v.get(k) for k in ("priority", "owner", "dueAt", "state") if before.get(k) != v.get(k)}
    audit(db, a.handle, "work_meta.set", f"{queue} {item}: {changed}"[:300]); db.commit()
    return {"id": item, **v}
