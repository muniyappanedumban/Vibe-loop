"""EM-02-029 · Compliance overview: one read-only page over the records each desk already keeps. Nothing new is stored.

  GET /admin/compliance/overview   (privacy.read or security.read)
    privacy   DPDP data requests: pending, overdue (> 30 days), by kind; retention policy + last automatic run
    grievance IT Rules 2021 tickets: open, ack overdue (24 h), resolve overdue; grievance officer page published?
    consent   current legal versions + people who accepted the current terms / privacy / marketing version
    money     last reconciliation run: errors, journal balanced; GST on/off
    security  staff with two-factor vs without; step-up switch; audit log is append-only (DB-enforced)
    legal     which legal pages exist and are published (terms, privacy, house rules, grievance officer)
Each section says where to act. Figures are counts only, never individual people."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .perms import perm, user_perms, STAFF_ROLES

router = APIRouter()
DAY = 86_400_000
LEGAL_PAGES = ("terms", "privacy", "house-rules", "grievance-officer")


def _need(db: Session, a: M.User):
    if a.role == "owner": return
    p = user_perms(db, a)
    if "privacy.read" not in p and "security.read" not in p: raise HTTPException(403, "Requires permission: privacy.read or security.read")

@router.get("/admin/compliance/overview")
def overview(a: M.User = Depends(perm()), db: Session = Depends(get_db)):
    _need(db, a); now = M.now_ms(); out: dict = {}
    pr = db.execute(select(M.PrivacyRequest.kind, M.PrivacyRequest.status, M.PrivacyRequest.at)).all()
    pend = [r for r in pr if r.status == "pending"]
    from .routes_retention import policy as ret_policy
    out["privacy"] = {"pending": len(pend), "overdue": sum(1 for r in pend if now - r.at > 30 * DAY), "byKind": {k: sum(1 for r in pend if r.kind == k) for k in {r.kind for r in pend}},
                      "retentionPolicy": ret_policy(db), "retentionLastRun": ((db.get(M.KV, ("privacy", "retention_last")) or M.KV(value={})).value or {}).get("day"),
                      "act": "Admin → Privacy Desk / Retention"}
    from .routes_speakup import DONE, may_be_late, overdue, sla
    late = {"ackOverdue": 0, "resolveOverdue": 0, "overdue": 0}
    for t in db.scalars(select(M.Ticket).where(*may_be_late(now)).execution_options(yield_per=1000)):
        x = sla(t, now); late["ackOverdue"] += x["ackOverdue"]; late["resolveOverdue"] += x["resolveOverdue"]; late["overdue"] += overdue(t, now)
    gp = db.get(M.Page, "grievance-officer")
    out["grievance"] = {"open": db.scalar(select(func.count()).select_from(M.Ticket).where(M.Ticket.status.not_in(DONE))) or 0, **late, "officerPublished": bool(gp and gp.published), "act": "Admin → Grievance Desk"}
    from .consents import versions, ConsentRecord
    v = versions(db); cons = {}
    for doc, ver in v.items():
        last = select(ConsentRecord.user_id, func.max(ConsentRecord.id).label("mid")).where(ConsentRecord.document == doc).group_by(ConsentRecord.user_id).subquery()
        cons[doc] = {"version": ver, "accepted": db.scalar(select(func.count()).select_from(ConsentRecord).join(last, ConsentRecord.id == last.c.mid)
                                                           .where(ConsentRecord.accepted.is_(True), ConsentRecord.version == ver)) or 0}
    out["consent"] = {"documents": cons, "act": "Admin → Privacy Desk → Consents"}
    from .models_recon import ReconRun
    rr = db.scalar(select(ReconRun).order_by(ReconRun.at.desc()).limit(1))
    from . import gst
    out["money"] = {"lastRecon": {"at": rr.at, "errors": (rr.summary or {}).get("errors"), "journalBalanced": (rr.summary or {}).get("journalBalanced")} if rr else None,
                    "gstOn": gst.on(db), "act": "Admin → Money → Reconciliation"}
    staff = db.scalars(select(M.User).where(M.User.role.in_([*STAFF_ROLES, "owner"]), M.User.suspended.is_(False))).all()
    from .user_app import setting
    out["security"] = {"staff": len(staff), "staffWith2fa": sum(1 for x in staff if x.totp_secret), "staffWithout2fa": sum(1 for x in staff if not x.totp_secret),
                       "staffMfaRequired": bool(setting(db, "security.staffMfaRequired", None)), "stepUp": bool(setting(db, "security.stepUp", None)),
                       "auditLogAppendOnly": True, "act": "Admin → Security"}
    from . import legal_rules
    out["legalRules"] = {"on": legal_rules.on(db), "rules": legal_rules.rules(db), "act": "Admin → Compliance → Legal rules"}
    pages = {p.slug: p for p in db.scalars(select(M.Page).where(M.Page.slug.in_(LEGAL_PAGES)))}
    out["legal"] = {s_: {"exists": s_ in pages, "published": bool(s_ in pages and pages[s_].published), "updatedAt": pages[s_].updated_at if s_ in pages else None} for s_ in LEGAL_PAGES}
    out["legal"]["act"] = "Admin → Page Studio (legal text comes from the owner)"
    flags = []
    if out["privacy"]["overdue"]: flags.append(f"{out['privacy']['overdue']} data requests older than 30 days")
    if out["grievance"]["overdue"]: flags.append(f"{out['grievance']['overdue']} grievance tickets past their legal deadline")
    if not out["grievance"]["officerPublished"]: flags.append("Grievance officer page not published (IT Rules 2021 Rule 3(2))")
    if out["security"]["staffWithout2fa"]: flags.append(f"{out['security']['staffWithout2fa']} staff accounts without two-factor")
    if rr and (rr.summary or {}).get("errors"): flags.append("Last reconciliation has errors")
    if any(not x["published"] for k, x in out["legal"].items() if k != "act"): flags.append("A legal page is missing or unpublished")
    out["attention"] = flags
    return out
