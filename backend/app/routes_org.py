from typing import Annotated
"""Organisation workspace (HGV2-04, vlq #154; owner decision 11: built on the Advertiser business account).

One business account (advertisers row) = one workspace. The workspace adds legal identity (CIN / Udyam / GSTIN, registered
address, evidence), members with roles and departments, authorised seats, and a staff verification desk. Membership is
always by invitation the person accepts — nobody is added silently. A member's seat (kv ns "org_seat", read by account modes
#152) is what lets them switch to Organisation mode; it is "verified" only while the organisation is verified.

  GET  /org                                   my workspace (as owner or member), my role
  PUT  /org/legal                             {legalName, cin?, udyam?, gstin?, address}       owner/admin
  PUT  /org/departments                       {departments: [...]}                              owner/admin
  POST /org/verify                            {evidence: [own private /media/ urls], note}       owner
  POST /org/members                           {handle, role, department?} → invitation          owner/admin
  PUT  /org/members/{uid}                     {role?, department?}                              owner/admin
  DELETE /org/members/{uid}                   remove (or leave: a member removing themselves)
  GET  /org/invites                           invitations for me · POST /org/invites/{orgId}/accept | /decline
  GET  /admin/orgs?status= · POST /admin/orgs/{orgId}/verify {decision, note} · PUT /admin/orgs/{orgId}/seats {seats}
State: kv ns "org" (key = advertiser id), "org_seat" (key = user id), "org_invite" (key = orgId:userId). No migration.
"""
import copy, re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, String, literal_column
from sqlalchemy.orm import Session
from .leaving import gone_for
from .db import get_db
from . import models as M
from . import models_ads as A
from .security import current_user, audit
from .perms import perm

router = APIRouter()
ROLES = ("admin", "manager", "member", "viewer", "campaign_manager", "creative_editor", "analyst", "lead_operator", "billing_manager", "read_only", "marketing_manager", "customer_support")   # the account owner is always "owner"
MANAGE = ("owner", "admin")
DEFAULT_SEATS = 5
CIN_RE = re.compile(r"^[LU]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6}$")
UDYAM_RE = re.compile(r"^UDYAM-[A-Z]{2}-\d{2}-\d{7}$")
GSTIN_RE = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
_GST_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def gstin_ok(g: str) -> bool:
    """Format + the GSTN check character (mod-36 weighted)."""
    if not GSTIN_RE.match(g): return False
    total = 0
    for i, ch in enumerate(g[:14]):
        v = _GST_CHARS.index(ch) * (2 if i % 2 else 1)
        total += v // 36 + v % 36
    return _GST_CHARS[(36 - total % 36) % 36] == g[14]


def _kv(db: Session, ns: str, key: str): return db.get(M.KV, (ns, key))

def default_seats(db: Session) -> int:
    """Seats a new organisation starts with: admin setting limits.orgDefaultSeats (falls back to DEFAULT_SEATS)."""
    from .user_app import limit
    return limit(db, "limits.orgDefaultSeats", DEFAULT_SEATS, 1, 10_000)

def _org(db: Session, oid: str) -> dict:
    r = db.get(M.KV, ("org", oid), populate_existing=True)   # fresh from the database, and a deep copy: nested dicts are mutated before _save
    return copy.deepcopy(r.value) if r else {"members": {}, "departments": [], "seats": default_seats(db), "legal": {}, "verification": {"status": "none"}}

def lock(db: Session, oid: str):
    """Before a read that leads to a write: the workspace is one value (members, departments, seats, legal), two writers may not overwrite each other."""
    from .kvutil import kv_lock
    kv_lock(db, "org_lock", oid)

def _save(db: Session, oid: str, val: dict):
    from .kvutil import kv_put
    kv_put(db, "org", oid, val)   # race-safe

def _seat(db: Session, uid: str, oid: str | None, verified: bool = False):
    r = _kv(db, "org_seat", uid)
    if oid is None:
        if r: db.delete(r)
        return
    val = {"orgId": oid, "active": True, "verified": verified}
    from .kvutil import kv_put
    kv_put(db, "org_seat", uid, val)

def _resync_seats(db: Session, oid: str, org: dict, owner_id: str):
    verified = org["verification"].get("status") == "verified"
    for uid in [owner_id, *org["members"]]: _seat(db, uid, oid, verified)

def my_org(db: Session, u: M.User, write: bool = False) -> tuple[A.Advertiser, dict, str]:
    """(advertiser, org, my role) — as owner or accepted member — else 404. write=True takes the workspace lock before the read."""
    adv = db.scalar(select(A.Advertiser).where(A.Advertiser.owner_id == u.id))
    if adv and write: lock(db, adv.id)
    if adv: return adv, _org(db, adv.id), "owner"
    seat = _kv(db, "org_seat", u.id)
    if seat and (oid := (seat.value or {}).get("orgId")) and (adv := db.get(A.Advertiser, oid)):
        if u.id in _org(db, oid)["members"]:            # vibeloop2: confirm membership BEFORE taking the lock, so a stale seat can't hold it
            if write: lock(db, oid)
            org = _org(db, oid)                         # fresh read under the lock
            if u.id in org["members"]:
                from .enterprise import limited
                if limited(db, adv.id, u.id, role := org["members"][u.id]["role"]): raise HTTPException(403, "You work on part of this company. Open the company panel instead")
                return adv, org, role
    raise HTTPException(404, "You're not part of an organisation workspace — create a business account first")

LEAVE_FIRST = "Leave your current workspace first: in the app, open Account mode, then Workspaces"

def member_of(db: Session, uid: str) -> A.Advertiser | None:
    """The other business whose workspace this person is in. A seat left over from one they are no longer in doesn't count."""
    seat = _kv(db, "org_seat", uid); oid = (seat.value or {}).get("orgId") if seat else None
    return db.get(A.Advertiser, oid) if oid and uid in _org(db, oid)["members"] else None

def seats(db: Session, adv: A.Advertiser, org: dict) -> int:
    from .business_plans import limit
    return limit(db, adv, "business_team", org["seats"])

def _need(role: str, allowed=MANAGE):
    if role not in allowed: raise HTTPException(403, "Only the workspace owner or an admin can do that")

def _view(db: Session, adv: A.Advertiser, org: dict, role: str) -> dict:
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_([adv.owner_id, *org["members"]])))}
    owner = users.get(adv.owner_id)
    members = [{"userId": adv.owner_id, "handle": owner.handle if owner else None, "name": owner.name if owner else None, "role": "owner", "department": None}]
    members += [{"userId": k, "handle": users[k].handle if k in users else None, "name": users[k].name if k in users else None, **v} for k, v in org["members"].items()]
    pending = [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == "org_invite", M.KV.key.startswith(f"{adv.id}:", autoescape=True)))] if role in MANAGE else []
    return {"orgId": adv.id, "name": adv.business_name, "businessStatus": adv.status, "myRole": role, "legal": org["legal"], "departments": org["departments"],
            "seats": seats(db, adv, org), "seatsUsed": 1 + len(org["members"]) + len(pending), "members": members, "invites": pending,
            "verification": {k: v for k, v in org["verification"].items() if k != "evidence" or role in MANAGE}}


@router.get("/org")
def get_org(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    adv, org, role = my_org(db, u); return _view(db, adv, org, role)


class LegalIn(BaseModel):
    legalName: str = Field(min_length=2, max_length=160); address: Annotated[__import__("app.india_types", fromlist=["INAddress"]).INAddress, Field(min_length=10)]
    cin: str | None = Field(default=None, max_length=21); udyam: str | None = Field(default=None, max_length=19); gstin: str | None = Field(default=None, max_length=15)

def _area(db: Session, address: str) -> str | None:
    """The state a "line, city, State PIN" address is in, as its GST code: the state's name at the end, else the PIN."""
    from .geo_india import STATES, GeoPin
    at = address.lower()[:300].rstrip()
    if len(at) >= 6 and at[-6:].isdigit(): at = at[:-6]       # the PIN at the end, without a regex (CodeQL ReDoS)
    at = at.rstrip(" \t\n,-")
    if st := next((gst for _, name, _, gst in STATES if re.search(rf"(^|[\s,]){re.escape(name.lower())}$", at)), None): return st
    pin = db.get(GeoPin, address[-6:]); return next((gst for code, _, _, gst in STATES if pin and code == pin.state_code), None)

@router.put("/org/legal")
def put_legal(b: LegalIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    adv, org, role = my_org(db, u, write=True); _need(role)
    cin, udyam, gstin = (b.cin or "").strip().upper() or None, (b.udyam or "").strip().upper() or None, (b.gstin or "").strip().upper() or None
    if cin and not CIN_RE.match(cin): raise HTTPException(400, "CIN must look like U72900TN2020PTC123456")
    if udyam and not UDYAM_RE.match(udyam): raise HTTPException(400, "Udyam number must look like UDYAM-TN-01-0000001")
    if gstin and not gstin_ok(gstin): raise HTTPException(400, "GSTIN is not valid (format or check digit)")
    legal = {"legalName": b.legalName.strip(), "address": b.address.strip(), "cin": cin, "udyam": udyam, "gstin": gstin}      # none of the three is ever required
    if legal != {k: v for k, v in org["legal"].items() if k != "area"} and org["verification"].get("status") == "verified":
        org["verification"] = {"status": "none", "note": "Legal details changed — verify again"}   # a verified badge never outlives the data it vouched for
    org["legal"] = {**legal, "area": _area(db, legal["address"])}; _save(db, adv.id, org); _resync_seats(db, adv.id, org, adv.owner_id)
    audit(db, u.handle, "org.legal", f"{adv.id} cin={bool(cin)} udyam={bool(udyam)} gstin={bool(gstin)}"); db.commit()
    return _view(db, adv, org, role)

class DeptIn(BaseModel): departments: list[str] = Field(max_length=50)

@router.put("/org/departments")
def put_departments(b: DeptIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    adv, org, role = my_org(db, u, write=True); _need(role)
    depts = []
    for d in b.departments:
        d = " ".join(d.split())[:60]
        if d and d.lower() not in {x.lower() for x in depts}: depts.append(d)
    for m in org["members"].values():
        if m.get("department") and m["department"] not in depts: m["department"] = None
    org["departments"] = depts; _save(db, adv.id, org); audit(db, u.handle, "org.departments", f"{adv.id} {len(depts)}"); db.commit()
    return _view(db, adv, org, role)

class VerifyIn(BaseModel):
    evidence: list[str] = Field(default=[], max_length=8); note: str = Field(default="", max_length=1000)
    orderId: str | None = Field(default=None, max_length=40)   # the paid review order (price book), needed while fees.companyReviewFee is on

FEE_CODE = "verification.company_verification_review"
REVIEW_SLA_DAYS = 14

def _locked(db: Session, oid: str) -> dict:
    """The workspace as it is now, its row held: a decision, a withdrawal and the expiry never write over each other."""
    lock(db, oid)
    return _org(db, oid)

def _paid_review_order(db: Session, u: M.User, oid: str | None) -> str:
    """One paid review order buys one review, whatever came of it."""
    from .price_book import OrderLine
    from .models_recon import Refund
    o = db.scalar(select(M.Order).where(M.Order.id == (oid or "")).with_for_update())
    if not o or o.user_id != u.id or o.status != "paid":
        from .user_app import setting
        raise HTTPException(402, str(setting(db, "fees.companyReviewRefundText", u) or "Pay the company review fee first"))   # owner decision 1: the admin's words
    if not db.scalar(select(OrderLine.id).where(OrderLine.order_id == o.id, OrderLine.code == FEE_CODE, OrderLine.status == "paid")):
        raise HTTPException(402, "That order doesn't include the company verification review")
    if any(o.id in ((r.value or {}).get("reviewOrders") or []) for r in db.scalars(select(M.KV).where(M.KV.ns == "org"))):
        raise HTTPException(409, "That payment was already used for a review")
    if db.scalar(select(Refund.id).where(Refund.order_id == o.id, Refund.status != "failed").limit(1)): raise HTTPException(409, "That payment is being refunded")
    return o.id

def close_unreviewed(db: Session, oid: str, org: dict, reason: str, by: str) -> dict | None:
    """A pending request closed WITHOUT a review: the fee, if one was paid, is asked back (finance returns it). Never for verified or rejected:
    payment buys no approval. The caller holds the workspace (_locked) and commits."""
    from .price_book import refund_unreviewed
    v = org["verification"]; refund = refund_unreviewed(db, v["orderId"], reason) if v.get("orderId") else None
    org["verification"] = {**v, "status": "closed_unreviewed", "decidedAt": M.now_ms(), "decidedBy": by, "note": reason, "refund": refund}
    _save(db, oid, org); return refund

def expire_unreviewed(db: Session, now: int | None = None) -> int:
    """Paid requests nobody reviewed in time close, with the fee asked back. Free ones wait as before."""
    now = now or M.now_ms(); n = 0
    late = lambda org: (v := org.get("verification") or {}).get("status") == "pending" and v.get("orderId") and now - int(v.get("at") or now) > REVIEW_SLA_DAYS * 86_400_000
    for oid in [r.key for r in db.scalars(select(M.KV).where(M.KV.ns == "org")) if late(r.value or {})]:
        org = _locked(db, oid)
        if not late(org): db.commit(); continue      # decided or withdrawn meanwhile
        refund = close_unreviewed(db, oid, org, f"not reviewed within {REVIEW_SLA_DAYS} days", "system")
        if adv := db.get(A.Advertiser, oid):
            db.add(M.Notice(user_id=adv.owner_id, kind="business", title="Verification not reviewed", body=f"We couldn't review your request within {REVIEW_SLA_DAYS} days." + (" Your review fee is being refunded." if refund else ""), route="Business"))
        audit(db, "system", "org.verify_expired", f"{oid} refund={refund and refund['refundId']}"); db.commit(); n += 1
    return n

def expiry_loop(stop, every_sec: float = 3600):
    import logging
    from .db import SessionLocal
    while not stop.wait(every_sec):
        with SessionLocal() as db:
            try: expire_unreviewed(db)
            except Exception: db.rollback(); logging.getLogger("vibeloop").exception("org review expiry failed")
            for mod, name in (("business_site", "sweep"), ("biz_webpage", "sweep"), ("biz_extra", "forget_gone"), ("special_accounts", "remind")):
                try: getattr(__import__(f"app.{mod}", fromlist=[name]), name)(db)
                except Exception: db.rollback(); logging.getLogger("vibeloop").exception("business pages clean-up failed")

@router.post("/org/verify")
def request_verify(b: VerifyIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    adv, org, role = my_org(db, u, write=True); _need(role, ("owner",))
    if not org["legal"]: raise HTTPException(400, "Add the legal details first")
    if not b.evidence and len(b.note.strip()) < 10: raise HTTPException(400, "Add a file, or tell the reviewer what to check")      # any proof will do
    if org["verification"].get("status") == "pending": raise HTTPException(409, "Already being reviewed")
    from .routes_uploads import media_for
    for url in b.evidence:
        mf = media_for(db, url)
        if not mf or mf.owner_id != u.id or mf.public: raise HTTPException(400, "Evidence must be your own private uploads")
    from .user_app import setting
    org = _locked(db, adv.id)
    if org["verification"].get("status") == "pending": raise HTTPException(409, "Already being reviewed")      # asked again: two requests at once
    order = _paid_review_order(db, u, b.orderId) if setting(db, "fees.companyReviewFee", u) else None
    org["verification"] = {"status": "pending", "evidence": b.evidence, "note": b.note, "at": M.now_ms(), **({"orderId": order} if order else {})}
    if order: org["reviewOrders"] = [*(org.get("reviewOrders") or []), order]
    _save(db, adv.id, org); audit(db, u.handle, "org.verify_request", adv.id); db.commit()
    return _view(db, adv, org, role)

@router.post("/org/verify/withdraw")
def withdraw_verify(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    adv, _, role = my_org(db, u, write=True); _need(role, ("owner",)); org = _locked(db, adv.id)
    if org["verification"].get("status") != "pending": raise HTTPException(409, "No request is waiting for review")
    refund = close_unreviewed(db, adv.id, org, "withdrawn before review", u.handle)
    audit(db, u.handle, "org.verify_withdraw", f"{adv.id} refund={refund and refund['refundId']}"); db.commit()
    return {**_view(db, adv, org, role), "refund": refund}


class MemberIn(BaseModel):
    handle: str = Field(min_length=2, max_length=60); role: str = Field(default="member", pattern="^(admin|manager|member|viewer|campaign_manager|creative_editor|analyst|lead_operator|billing_manager|read_only|marketing_manager|customer_support)$"); department: str | None = Field(default=None, max_length=60)


def new_role_ok(db: Session, role: str | None) -> None:
    """R169 §9: Marketing Manager and Customer Support are given only while features.partnerHubRoles is on (OFF); one given earlier keeps working."""
    from .biz_access import NEW_ROLES
    from .realtime import feature
    if role in NEW_ROLES and feature(db, None, "partnerHubRoles") is not True: raise HTTPException(400, "This role isn't available yet")

@router.post("/org/members")
def invite(b: MemberIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    adv, org, role = my_org(db, u, write=True); _need(role)
    if b.role == "admin" and role != "owner": raise HTTPException(403, "Only the owner can add admins")
    new_role_ok(db, b.role)
    from .v2common import find_by_handle
    t = find_by_handle(db, b.handle)
    if gone_for(u, t): raise HTTPException(404, "No such account")
    if t.id == adv.owner_id or t.id in org["members"]: raise HTTPException(409, "Already in this workspace")
    from .adult import is_known_adult
    if not is_known_adult(t): raise HTTPException(400, "Organisation seats are for adults (this account has no confirmed age of 18 or more)")
    if b.department and b.department not in org["departments"]: raise HTTPException(400, "Unknown department")
    pending = db.scalars(select(M.KV).where(M.KV.ns == "org_invite", M.KV.key.startswith(f"{adv.id}:", autoescape=True))).all()
    if 1 + len(org["members"]) + len(pending) >= (n := seats(db, adv, org)): raise HTTPException(409, f"All {n} seats are used — remove someone or ask for more seats")
    key = f"{adv.id}:{t.id}"
    if _kv(db, "org_invite", key): raise HTTPException(409, "Already invited")
    db.add(M.KV(ns="org_invite", key=key, value={"orgId": adv.id, "orgName": adv.business_name, "userId": t.id, "handle": t.handle, "role": b.role,
                                                  "department": b.department, "by": u.handle, "at": M.now_ms()}))
    db.add(M.Notice(user_id=t.id, kind="system", title=f"{adv.business_name} invited you to its workspace", body=f"Role: {b.role}. Accept or decline it in the app.", route="OrgInvites"))
    audit(db, u.handle, "org.invite", f"{adv.id} {t.handle} {b.role}"); db.commit()
    return _view(db, adv, org, role)

@router.get("/org/invites")
def my_invites(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return {"items": [r.value for r in db.scalars(select(M.KV).where(literal_column("kv.ns = 'org_invite'"), literal_column("(kv.value ->> 'userId')", String) == u.id))]}

@router.post("/org/invites/{oid}/{action}")
def answer_invite(oid: str, action: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if action not in ("accept", "decline"): raise HTTPException(404, "Not found")
    lock(db, oid)   # two answers at once: the member list is one value, neither may overwrite the other
    r = _kv(db, "org_invite", f"{oid}:{u.id}"); adv = db.get(A.Advertiser, oid)
    if not r or not adv: raise HTTPException(404, "Invitation not found")
    inv = dict(r.value); db.delete(r)
    if action == "accept":
        from .adult import is_known_adult
        if not is_known_adult(u): raise HTTPException(403, "Organisation seats are for adults. Add your date of birth first")
        db.get(M.User, u.id, with_for_update=True)      # opening their own business at the same moment waits (create_account)
        if db.scalar(select(A.Advertiser.id).where(A.Advertiser.owner_id == u.id)):      # my_org() always opens their own: they could neither see nor leave this one
            raise HTTPException(409, "You have your own business account, so you can't join another workspace with this account")
        seat = _kv(db, "org_seat", u.id)
        if seat and (seat.value or {}).get("orgId") not in (None, oid): raise HTTPException(409, LEAVE_FIRST)
        org = _org(db, oid)
        org["members"][u.id] = {"role": inv["role"], "department": inv.get("department"), "addedAt": M.now_ms(), "invitedBy": inv["by"]}
        _save(db, oid, org); _seat(db, u.id, oid, org["verification"].get("status") == "verified")
    audit(db, u.handle, f"org.invite_{action}", oid); db.commit()
    return {"orgId": oid, "status": "accepted" if action == "accept" else "declined"}

class MemberPatch(BaseModel):
    role: str | None = Field(default=None, pattern="^(admin|manager|member|viewer|campaign_manager|creative_editor|analyst|lead_operator|billing_manager|read_only|marketing_manager|customer_support)$"); department: str | None = Field(default=None, max_length=60)

@router.put("/org/members/{uid}")
def patch_member(uid: str, b: MemberPatch, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    adv, org, role = my_org(db, u, write=True); _need(role)
    m = org["members"].get(uid)
    if not m: raise HTTPException(404, "Not a member")
    if (b.role == "admin" or m["role"] == "admin") and role != "owner": raise HTTPException(403, "Only the owner can change admins")
    if b.role:
        new_role_ok(db, b.role)
        if "admin" in (b.role, m["role"]) and b.role != m["role"]: from .enterprise import drop_scope; drop_scope(db, adv.id, uid)
        m["role"] = b.role
    if b.department is not None:
        if b.department and b.department not in org["departments"]: raise HTTPException(400, "Unknown department")
        m["department"] = b.department or None
    _save(db, adv.id, org); audit(db, u.handle, "org.member_update", f"{adv.id} {uid} {b.model_dump(exclude_none=True)}"); db.commit()
    return _view(db, adv, org, role)

@router.delete("/org/members/{uid}")
def remove_member(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if uid == u.id and (adv := member_of(db, uid)):      # leaving: also for somebody who has a business of their own
        lock(db, adv.id); org, role = _org(db, adv.id), ""
    else: adv, org, role = my_org(db, u, write=True)
    m = org["members"].get(uid)
    if not m: raise HTTPException(404, "Not a member")
    if uid != u.id:
        _need(role)
        if m["role"] == "admin" and role != "owner": raise HTTPException(403, "Only the owner can remove admins")
    del org["members"][uid]; _save(db, adv.id, org); _seat(db, uid, None); __import__("app.enterprise", fromlist=["x"]).drop_scope(db, adv.id, uid)
    st = _kv(db, "acct_mode", uid)   # drop them out of Organisation mode (account modes #152)
    if st and (st.value or {}).get("mode") == "organisation": st.value = {**st.value, "mode": "general", "context": "personal"}
    if uid != u.id: db.add(M.Notice(user_id=uid, kind="system", title=f"You were removed from {adv.business_name}", body="Your work seat there has ended."))
    audit(db, u.handle, "org.member_remove" if uid != u.id else "org.leave", f"{adv.id} {uid}"); db.commit()
    return {"removed": uid}


# ---------- staff desk ----------
STAFF = perm("finance")

@router.get("/admin/orgs")
def admin_orgs(status: str = "pending", a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from .business_page import page, taken
    out = []
    rows = [(r.key, r.value or {}) for r in db.scalars(select(M.KV).where(M.KV.ns == "org"))]
    if status == "all": rows += [(k, {}) for k in set(db.scalars(select(M.KV.key).where(M.KV.ns == "biz_prof"))) - {k for k, _ in rows}]      # a page needs no papers, so no workspace record either
    for key, org in rows:
        v = org.get("verification") or {}
        if status != "all" and v.get("status") != status: continue
        adv = db.get(A.Advertiser, key)
        if adv: out.append({"orgId": adv.id, "name": adv.business_name, "businessStatus": adv.status, "legal": org.get("legal"), "seats": org.get("seats"),
                            "members": len(org.get("members") or {}), "verification": v, "page": {k: pg.get(k) for k in ("handle", "about", "live", "removed")} | {"taken": taken(db, adv.id)} if (pg := page(db, adv.id)) else None})
    return {"items": sorted(out, key=lambda x: x["verification"].get("at") or 0)}

class DecideIn(BaseModel):
    decision: str = Field(pattern="^(verified|rejected|unable)$"); note: str = Field(min_length=3, max_length=500)

@router.post("/admin/orgs/{oid}/verify")
def admin_verify(oid: str, b: DecideIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    adv = db.get(A.Advertiser, oid)
    if adv: lock(db, oid)
    org = _org(db, oid)
    if not adv or org["verification"].get("status") != "pending": raise HTTPException(404, "No pending request")
    if adv.owner_id == a.id or a.id in org["members"]: raise HTTPException(403, "You can't verify your own organisation")
    if b.decision == "unable":      # no review was done
        refund = close_unreviewed(db, oid, org, f"staff unable to review: {b.note}", a.handle)
        db.add(M.Notice(user_id=adv.owner_id, kind="business", title="Verification couldn't be reviewed", body=b.note + (" Your review fee is being refunded." if refund else ""), route="Business"))
        audit(db, a.handle, "admin.org_verify", f"{oid} unable refund={refund and refund['refundId']}"); db.commit()
        return {"orgId": oid, "status": "closed_unreviewed", "refund": refund}
    org["verification"] = {**org["verification"], "status": b.decision, "decidedAt": M.now_ms(), "decidedBy": a.handle, "note": b.note}
    _save(db, oid, org); _resync_seats(db, oid, org, adv.owner_id)
    db.add(M.Notice(user_id=adv.owner_id, kind="business", title=f"Organisation {b.decision}", body=b.note, route="Business"))
    audit(db, a.handle, "admin.org_verify", f"{oid} {b.decision} · {b.note[:120]}"); db.commit()
    return {"orgId": oid, "status": b.decision}

class SeatsIn(BaseModel): seats: int = Field(ge=1, le=10_000); reason: str = Field(min_length=3, max_length=300)

@router.put("/admin/orgs/{oid}/seats")
def admin_seats(oid: str, b: SeatsIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    adv = db.get(A.Advertiser, oid)
    if not adv: raise HTTPException(404, "Organisation not found")
    lock(db, oid); org = _org(db, oid)
    if b.seats < 1 + len(org["members"]): raise HTTPException(409, "Fewer seats than current members — remove members first")
    org["seats"] = b.seats; _save(db, oid, org)
    audit(db, a.handle, "admin.org_seats", f"{oid} {b.seats} · {b.reason[:120]}"); db.commit()
    return {"orgId": oid, "seats": b.seats}

from .business_page import router as _pages  # noqa: E402
router.include_router(_pages)      # R153 business profile
