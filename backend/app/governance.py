"""Super Admin governance (owner 20 Dec; AUDIT20 A4-03, A4-04, A4-05, A4-16). features.adminGovernance, OFF: while off these routes answer 404.
Reads only what is kept elsewhere; changes nothing.

  GET /admin/governance/waiting       everything waiting for a decision, by kind, with the page that decides it (only kinds the caller may read)
  GET /admin/governance/roles         who can do what: every role × the owner's verbs (view, create, edit, approve, reject, suspend, refund, export, configure)
  GET /admin/governance/health        one row per module: main switch, waiting approvals, late orders and rides (ops desk), last change
  GET /admin/governance/refused-ads   ad events the server did not count or charge, per campaign and reason (campaign_reports.record_invalid)

The verb map (owner's spec) on the existing permissions, nothing new granted:
  view = <area>.read   create, edit = <area>.write   approve, reject = <area>.approve   suspend = users.suspend
  refund = refunds.approve   export = <area>.export   configure = config.write
People who are not staff (Vendor, Driver, Advertiser, Customer) hold no admin verb: their own apps check their own records."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import AREAS, DEFAULT_MATRIX, EDITABLE_ROLES, perm, role_perms, user_perms

BASE["features"].setdefault("adminGovernance", False); META["adminGovernance"] = ("both", "vibeloop4", "normal", [])
router = APIRouter(tags=["governance"])
VERBS = ("view", "create", "edit", "approve", "reject", "suspend", "refund", "export", "configure")
SPEC = {"Super Admin": "owner", "Platform Admin": "super_admin", "Operations Admin": "ops_admin", "Moderator": "moderator", "Security Admin": "security_admin",
        "Finance Admin": "finance_admin", "Finance Approver": "finance_approver", "Refund Operator": "refund_operator", "Support Agent": "support",
        "Support Manager": "support_manager", "Ads Manager": "ads_manager", "Campaign Reviewer": "campaign_reviewer", "Analyst": "analyst", "Auditor": "auditor",
        "Read-only": "read_only", "Vendor": None, "Driver": None, "Advertiser": None, "Customer": None}


def _need(db: Session) -> None:
    from .realtime import feature
    if feature(db, None, "adminGovernance") is not True: raise HTTPException(404, "Not found")

def verbs(p: set[str], area: str) -> dict[str, bool]:
    """The nine verbs for one area, from a set of permissions."""
    return {"view": f"{area}.read" in p, "create": f"{area}.write" in p, "edit": f"{area}.write" in p, "approve": f"{area}.approve" in p, "reject": f"{area}.approve" in p,
            "suspend": area == "users" and "users.suspend" in p, "refund": area == "refunds" and "refunds.approve" in p, "export": f"{area}.export" in p,
            "configure": area == "config" and "config.write" in p}

def role_map(db: Session) -> dict:
    out = {}
    for name, role in SPEC.items():
        p = role_perms(db, role) if role else set()
        out[name] = {"role": role, "areas": {a: [v for v, ok in verbs(p, a).items() if ok] for a in AREAS if any(verbs(p, a).values())}}
    return out

@router.get("/admin/governance/roles")
def roles(a: M.User = Depends(perm("roles")), db: Session = Depends(get_db)):
    _need(db)
    return {"verbs": VERBS, "areas": AREAS, "roles": role_map(db), "otherRoles": sorted(set(EDITABLE_ROLES) - set(SPEC.values()) - {"custom"}),
            "note": "A person with a custom role holds what that role names (Roles page). The owner holds everything."}


def _waiting(db: Session, mine: set[str], owner: bool) -> list[dict]:
    from . import makerchecker as MC, models_ads as A
    from .access_requests import AccessRequest
    may = lambda k: owner or k in mine  # noqa: E731
    rows = []
    if may("finance.read") or may("config.read") or may("audit.read"):
        for act, n in db.execute(select(MC.ApprovalRequest.action, func.count()).where(MC.ApprovalRequest.status == "pending").group_by(MC.ApprovalRequest.action)).all():
            rows.append({"kind": f"second approval: {act}", "count": int(n), "page": "#/approvals"})
    if may("adreview.read"): rows.append({"kind": "ads waiting for review", "count": int(db.scalar(select(func.count()).select_from(A.Campaign).where(A.Campaign.status == "pending")) or 0), "page": "#/adsdesk"})
    if may("users.read") or may("security.read"): rows.append({"kind": "staff access requests", "count": int(db.scalar(select(func.count()).select_from(AccessRequest).where(AccessRequest.status == "pending")) or 0), "page": "#/accessdesk"})
    if may("privacy.read"): rows.append({"kind": "privacy requests", "count": int(db.scalar(select(func.count()).select_from(M.PrivacyRequest).where(M.PrivacyRequest.status == "pending")) or 0), "page": "#/privacy"})
    if may("moderation.read"): rows.append({"kind": "open reports", "count": int(db.scalar(select(func.count()).select_from(M.Report).where(M.Report.status.in_(("open", "escalated")))) or 0), "page": "#/moderation"})
    return rows

@router.get("/admin/governance/waiting")
def waiting(a: M.User = Depends(perm()), db: Session = Depends(get_db)):
    _need(db); rows = _waiting(db, user_perms(db, a), a.role == "owner")
    return {"rows": rows, "total": sum(r["count"] for r in rows)}


@router.get("/admin/governance/health")
def health(a: M.User = Depends(perm("ops.read")), db: Session = Depends(get_db)):
    _need(db)
    from . import main_switches as MS, makerchecker as MC
    mods = [{"key": r["key"], "name": r["label"], "on": bool(r["on"])} for r in MS._rows(db)]
    waiting_n = int(db.scalar(select(func.count()).select_from(MC.ApprovalRequest).where(MC.ApprovalRequest.status == "pending")) or 0)
    late = None
    from .realtime import feature
    if feature(db, None, "opsDesk") is True:
        from .ops_desk import late as _late
        late = _late(a, db)["count"]
    for m in mods:
        r = db.scalar(select(M.Audit).where(M.Audit.action == "main.switch", M.Audit.detail.like(f"{m['key']} %")).order_by(M.Audit.at.desc()).limit(1))
        m["lastChange"] = {"at": r.at, "by": r.actor} if r is not None else None
    return {"modules": mods, "waitingApprovals": waiting_n, "lateOrdersAndRides": late}


@router.get("/admin/governance/refused-ads")
def refused_ads(campaign: str = Query("", max_length=40), a: M.User = Depends(perm("adreview.read")), db: Session = Depends(get_db)):
    _need(db)
    from . import models_ads as A
    q = select(A.AdEvent.campaign_id, A.AdEvent.session, func.count()).where(A.AdEvent.kind == "invalid").group_by(A.AdEvent.campaign_id, A.AdEvent.session)
    if campaign: q = q.where(A.AdEvent.campaign_id == campaign)
    out: dict[str, dict] = {}
    for cid, why, n in db.execute(q).all(): out.setdefault(cid, {})[why] = int(n)
    return {"campaigns": [{"id": k, "reasons": v, "total": sum(v.values())} for k, v in sorted(out.items(), key=lambda kv: -sum(kv[1].values()))][:200],
            "words": {"token": "no or expired view ticket", "duplicate": "counted once already", "session_cap": "too many for one visit", "no_impression": "a click without a view",
                      "no_view": "not on screen long enough", "inactive": "campaign not running", "budget": "budget used up", "funds": "wallet empty", "daily_cap": "day's limit reached"}}

_ = DEFAULT_MATRIX      # the defaults the roles start from (perms.py); the test checks the map against them
