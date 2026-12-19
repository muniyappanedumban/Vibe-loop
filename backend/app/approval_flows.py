"""Approval steps (owner 20 Dec audit: two-person approval existed, no way to build longer approval chains; features.approvalFlows, OFF).
Extends makerchecker, it does not replace it: for each kind of request (makerchecker.ACTIONS) the owner can put up to three EARLIER
steps in front of the usual final approval, each step needing one permission (for example "ops.write" then "finance.write").
Every step is a different person, never the one who asked, and the final approver must also be someone new. While the switch is
OFF, or a kind has no steps, makerchecker works exactly as before. Steps live in KV "approvalflow"; what each request collected is
kept under its request id."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm, user_perms
from .security import audit

KEY, NS, MAX_STEPS = "approvalFlows", "approvalflow", 3
router = APIRouter(tags=["approvals"])


def on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "approvalFlows") is True


def _kv(db: Session, k: str, empty):
    r = db.get(M.KV, (NS, k)); return r.value if r and isinstance(r.value, type(empty)) else empty


def steps_for(db: Session, action: str) -> list[str]: return list(_kv(db, "steps", {}).get(action) or [])
def steps_done(db: Session, rid: str) -> list[dict]: return list(_kv(db, "r:" + rid, []))


def wait_step(db: Session, r, approver: M.User) -> bool:
    """Called by makerchecker.decide on an approval. True: a step was recorded and the request stays pending."""
    if not on(db): return False
    want, got = steps_for(db, r.action), steps_done(db, r.id)
    if any(d["by"] == approver.handle for d in got): raise HTTPException(409, "You approved an earlier step; someone else must take this one")
    if len(got) >= len(want): return False                       # all steps done: the usual final approval runs
    need = want[len(got)]
    if approver.role != "owner" and need not in user_perms(db, approver): raise HTTPException(403, f"This step needs permission: {need}")
    db.merge(M.KV(ns=NS, key="r:" + r.id, value=[*got, {"by": approver.handle, "perm": need, "at": M.now_ms()}]))
    audit(db, approver.handle, "approval.step", f"{r.id} {len(got) + 1}/{len(want)} {need}"); db.commit(); return True


class FlowsIn(BaseModel): steps: dict[str, list[str]] = Field(default_factory=dict)


@router.get("/admin/approvals/flows")
def get_flows(a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    if not on(db): raise HTTPException(404, "Not found")
    from .makerchecker import ACTIONS
    return {"actions": list(ACTIONS), "steps": _kv(db, "steps", {})}


@router.put("/admin/approvals/flows")
def put_flows(b: FlowsIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    if not on(db): raise HTTPException(404, "Not found")
    if a.role != "owner": raise HTTPException(403, "Only the owner sets approval steps")
    from .makerchecker import ACTIONS
    from .perms import ALL as ALL_PERMS
    for k, v in b.steps.items():
        if k not in ACTIONS: raise HTTPException(400, f"Unknown kind: {k}")
        if len(v) > MAX_STEPS or any(p not in ALL_PERMS for p in v): raise HTTPException(400, f"{k}: up to {MAX_STEPS} steps, each a known permission")
    clean = {k: v for k, v in b.steps.items() if v}
    db.merge(M.KV(ns=NS, key="steps", value=clean)); audit(db, a.handle, "approval.flows", str(clean)); db.commit(); return {"steps": clean}


@router.get("/admin/approvals/requests/{rid}/steps")
def request_steps(rid: str, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    if not on(db): raise HTTPException(404, "Not found")
    from .makerchecker import ApprovalRequest
    r = db.get(ApprovalRequest, rid)
    if not r: raise HTTPException(404, "Request not found")
    return {"steps": steps_for(db, r.action), "done": steps_done(db, rid)}
