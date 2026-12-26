"""Child-safety launch gate and case workflow (vlq #355, vibeloop4, owner 28 Nov 2026).

The owner's rule: public launch stays blocked until child-safety safeguards are working and checked. This module:
  * GET  /admin/child-safety/readiness: every safeguard, with what is missing. `launchReady` is true only when all pass.
  * GET  /admin/child-safety/cases: the child-safety incidents (scanner flags, blocklisted uploads).
  * POST /admin/child-safety/cases/{id}/hold: evidence hold. The media is kept (not purged) for the legal period.
  * POST /admin/child-safety/cases/{id}/report: records the report made to the authority (NCMEC CyberTipline / India NCRP /
    police) and its reference. Staff file the report themselves on the authority's own site; nothing is sent from here.
  * POST /admin/child-safety/hashes/import: bulk SHA-256 list from a vendor or authority into the existing blocklist.
No vendor key lives here: the scanner and any hash-matching vendor are Plugs (routes_integrations), set by the owner.
"""
import re
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import and_, case, func, literal, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit
from .perms import perm
from .stepup import require_step_up
from .kvutil import kv_put, kv_lock

router = APIRouter()
STAFF = perm("moderation")
KINDS = ("csam", "blocked_hash")
AGENCIES = {"ncmec": "NCMEC CyberTipline", "ncrp": "India National Cyber Crime Reporting Portal", "police": "Local police / cyber cell"}
HOLD_DAYS = 90
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _kv(db: Session, ns: str, key: str) -> dict:
    r = db.get(M.KV, (ns, key))
    return dict(r.value) if r and isinstance(r.value, dict) else {}


def readiness(db: Session) -> dict:
    from .routes_integrations import get_config
    from .routes_trust import ua
    scanner = get_config(db, "scanner") or {}
    pol = _kv(db, "childsafety", "policy")
    hashes = db.scalar(select(func.count()).select_from(M.BlockedHash)) or 0
    checks = [
        {"key": "scanner", "label": "A media scanner is connected and switched on", "ok": bool(scanner.get("enabled"))},
        {"key": "hashBlocklist", "label": "Uploads are compared with the list of known bad files", "ok": bool(ua(db, "safety.hashBlocklist"))},
        {"key": "hashList", "label": "An official list of known abuse pictures is loaded", "ok": hashes > 0, "count": hashes},
        {"key": "reportingContact", "label": "A named staff contact files reports to the authority", "ok": bool(pol.get("contact"))},
        {"key": "agencyAccount", "label": "The reporting account with the authority (NCMEC / NCRP) is registered", "ok": bool(pol.get("agencyRegistered"))},
        {"key": "drill", "label": "A test case has been run end to end (hold + report recorded)", "ok": bool(pol.get("drillAt"))},
    ]
    return {"launchReady": all(c["ok"] for c in checks), "checks": checks, "missing": [c["label"] for c in checks if not c["ok"]],
            "policy": {"contact": pol.get("contact") or "", "agencyRegistered": bool(pol.get("agencyRegistered"))}}


@router.get("/admin/child-safety/readiness")
def get_readiness(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return readiness(db)


class Policy(BaseModel):
    contact: str = Field("", max_length=120)
    agencyRegistered: bool = False
    reason: str = Field(min_length=3, max_length=300)


@router.put("/admin/child-safety/policy")
def put_policy(b: Policy, a: M.User = Depends(STAFF), _s=Depends(require_step_up("admin_change")), db: Session = Depends(get_db)):
    cur = _kv(db, "childsafety", "policy")
    cur.update({"contact": b.contact.strip(), "agencyRegistered": b.agencyRegistered})
    kv_put(db, "childsafety", "policy", cur)
    audit(db, a.handle, "childsafety.policy", f"contact={'set' if b.contact else 'none'} agency={b.agencyRegistered} · {b.reason}")
    db.commit(); return readiness(db)


def _case(db: Session, i: M.Incident) -> dict:
    st = _kv(db, "childsafety", f"case:{i.id}")
    return {"id": i.id, "kind": i.kind, "severity": i.severity, "title": i.title, "status": i.status, "userId": i.user_id, "at": i.at,
            "hold": st.get("hold"), "reports": st.get("reports", [])}


@router.get("/admin/child-safety/cases")
def cases(offset: int = Query(0, ge=0), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Not reported yet: first of all, the worst kind and the oldest on top. Then the reported ones, the newest first."""
    I = M.Incident; todo = func.coalesce(M.KV.value["reports"].as_string(), "[]") == "[]"
    q = select(I).outerjoin(M.KV, and_(M.KV.ns == "childsafety", M.KV.key == literal("case:") + I.id)).where(I.kind.in_(KINDS)); n = lambda *w: db.scalar(select(func.count()).select_from(q.where(*w).subquery())) or 0      # noqa: E731
    rows = db.scalars(q.order_by(case((todo, 0), else_=1), case((todo, case((I.kind == "csam", 0), else_=1)), else_=0), case((todo, I.at), else_=-I.at), I.id).offset(offset).limit(200)).all()
    return {"items": [_case(db, i) for i in rows], "agencies": AGENCIES, "total": n(), "notReported": n(todo)}


def reported(db: Session, uids) -> set[str]:
    """Those of them with a report to the authority on record."""
    rows = db.execute(select(M.Incident.id, M.Incident.user_id).where(M.Incident.kind.in_(KINDS), M.Incident.user_id.in_(list(uids)))).all()
    return {u for i, u in rows if _kv(db, "childsafety", f"case:{i}").get("reports")}

def _get(db: Session, cid: str) -> M.Incident:
    i = db.get(M.Incident, cid)
    if not i or i.kind not in KINDS: raise HTTPException(404, "Case not found")
    return i


class Hold(BaseModel):
    reason: str = Field(min_length=3, max_length=300)


@router.post("/admin/child-safety/cases/{cid}/hold")
def hold(cid: str, b: Hold, a: M.User = Depends(STAFF), _s=Depends(require_step_up("admin_change")), db: Session = Depends(get_db)):
    i = _get(db, cid); row = kv_lock(db, "childsafety", f"case:{cid}"); db.refresh(i); st = dict(row.value or {})      # two staff at once: both are kept
    until = M.now_ms() + HOLD_DAYS * 86400_000
    st["hold"] = {"by": a.handle, "at": M.now_ms(), "until": until, "reason": b.reason}
    row.value = st
    # Purge jobs check this list: media in a held case is not deleted until the hold ends.
    m = re.search(r"media=(\S+)", i.detail or "")
    if m:
        held = kv_lock(db, "childsafety", "mediaHolds"); held.value = {**(held.value or {}), m.group(1): until}
    i.status = "investigating"; i.timeline = [*(i.timeline or []), {"at": M.now_ms(), "by": a.handle, "note": f"evidence hold {HOLD_DAYS} days"}]
    audit(db, a.handle, "childsafety.hold", f"{cid} · {b.reason}"); db.commit(); return _case(db, i)


def media_on_hold(db: Session, media_id: str) -> bool:
    """For purge/retention jobs: True while a child-safety evidence hold covers this media."""
    return int(_kv(db, "childsafety", "mediaHolds").get(media_id, 0)) > M.now_ms()


class Report(BaseModel):
    agency: str
    reference: str = Field(min_length=3, max_length=80)
    reason: str = Field(min_length=3, max_length=300)


@router.post("/admin/child-safety/cases/{cid}/report")
def report(cid: str, b: Report, a: M.User = Depends(STAFF), _s=Depends(require_step_up("admin_change")), db: Session = Depends(get_db)):
    if b.agency not in AGENCIES: raise HTTPException(400, "Unknown agency")
    i = _get(db, cid); row = kv_lock(db, "childsafety", f"case:{cid}"); db.refresh(i); st = dict(row.value or {})      # two staff at once: both are kept
    if not st.get("hold"): raise HTTPException(409, "Put the evidence on hold before recording the report")
    st["reports"] = [*st.get("reports", []), {"agency": b.agency, "reference": b.reference.strip(), "by": a.handle, "at": M.now_ms()}]
    row.value = st
    i.timeline = [*(i.timeline or []), {"at": M.now_ms(), "by": a.handle, "note": f"reported to {AGENCIES[b.agency]}"}]
    u = db.get(M.User, i.user_id) if i.user_id else None
    from .perms import STAFF_ROLES
    if u and u.role in STAFF_ROLES and a.role != "owner":      # the report is kept; an owner suspends staff, as everywhere
        for o in db.scalars(select(M.User.id).where(M.User.role == "owner", M.User.id != u.id)):
            db.add(M.Notice(user_id=o, kind="security", title="A child-safety report about a staff account", body=f"Case {cid}. The account isn't suspended: only an owner can do that.", route="Notifications"))
    elif u:   # a reported case suspends the account
        from .routes_speakup import mark_suspended; mark_suspended(db, u)   # sets suspendedAt
        u.suspended = True; u.token_version = (u.token_version or 0) + 1
        from .session_end import drop_tokens; drop_tokens(db, u.id)
        from .routes_orbit import end_for; end_for(db, u.id)      # as every other suspension (test_orbit_minors)
    audit(db, a.handle, "childsafety.report", f"{cid} {b.agency} ref={b.reference.strip()} · {b.reason}"); db.commit(); return _case(db, i)


class Drill(BaseModel):
    reason: str = Field(min_length=3, max_length=300)


@router.post("/admin/child-safety/drill")
def drill(b: Drill, a: M.User = Depends(STAFF), _s=Depends(require_step_up("admin_change")), db: Session = Depends(get_db)):
    """Marks the end-to-end drill as run. Only allowed once a case has both a hold and a recorded report."""
    rows = db.scalars(select(M.Incident).where(M.Incident.kind.in_(KINDS))).all()
    if not any(_kv(db, "childsafety", f"case:{i.id}").get("reports") for i in rows):
        raise HTTPException(409, "Run a test case first: hold it and record a report")
    pol = _kv(db, "childsafety", "policy"); pol["drillAt"] = M.now_ms(); pol["drillBy"] = a.handle
    kv_put(db, "childsafety", "policy", pol); audit(db, a.handle, "childsafety.drill", b.reason); db.commit(); return readiness(db)


class Hashes(BaseModel):
    hashes: list[str] = Field(min_length=1, max_length=50000)
    source: str = Field(min_length=2, max_length=60)
    reason: str = Field(min_length=3, max_length=300)


@router.post("/admin/child-safety/hashes/import")
def import_hashes(b: Hashes, a: M.User = Depends(STAFF), _s=Depends(require_step_up("admin_change")), db: Session = Depends(get_db)):
    norm = [h.strip().lower() for h in b.hashes]
    good = {h for h in norm if HEX64.match(h)}; bad = sum(1 for h in norm if not HEX64.match(h))
    have = set(db.scalars(select(M.BlockedHash.sha256).where(M.BlockedHash.sha256.in_(good)))) if good else set()
    for h in good - have: db.add(M.BlockedHash(sha256=h, label=f"list: {b.source}"[:120], added_by=a.handle))
    audit(db, a.handle, "childsafety.hashes", f"+{len(good - have)} from {b.source} (skipped {bad} invalid) · {b.reason}"); db.commit()
    return {"added": len(good - have), "alreadyPresent": len(have), "invalid": bad}
