"""Bulk group invitations from a lead form (owner 28 Nov, Enterprise Ads spec §11; vlq — vibeloop6). Builds on lead_billing's
consented join (same target group/Town, same admin cap, same block and ban rules). Nobody is ever added without accepting.

Form owner (signed in, owns the form):
  POST   /lead-forms/{fid}/invites {responseIds?: [...], all?: true}   queue invitations, at most 1,000 per operation
         → {queued, skipped: {already_member, blocked, no_account, no_consent, duplicate, over_limit, full}}
  GET    /lead-forms/{fid}/invites                                    counts: pending / accepted / declined / expired / revoked / failed
  GET    /lead-forms/join-targets   PUT /lead-forms/{fid}/join {join}    the groups and Towns I run; which one this form leads to
  DELETE /lead-forms/{fid}/invites                                    revoke every pending invitation of this form
Invitee:
  GET    /me/group-invites                                            my pending invitations (who invites, to what, expiry)
  POST   /me/group-invites/{fid}/accept | decline                     accept = joins now (cap / block / ban re-checked)
Rules: only respondents who are signed-in VibeLoop users, whose lead is not invalid/withdrawn and who agreed to be contacted
(marketing opt-in) are invited; phone numbers are never shown to the group; one invitation per person per form; invitations
expire after 7 days; existing members count toward the group cap. Storage: KV ns "leadinv" key "<userId>:<formId>" (no migration)."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, String, literal_column
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from .ratelimit import write_limit

router = APIRouter(tags=["leads"])
NS = "leadinv"
MAX_PER_OP = 1000
TTL_MS = 7 * 86_400_000


def _key(uid: str, fid: str) -> str: return f"{uid}:{fid}"

def _form(db: Session, fid: str, u: M.User, need: bool = True):
    from .routes_leadforms import LeadForm
    f = db.get(LeadForm, fid)
    if not f or f.owner_id != u.id: raise HTTPException(404, "Form not found")
    j = (f.spec or {}).get("join")
    if need and not j: raise HTTPException(409, "This form has no group or Town to invite people to")
    return f, j

def _target_ok(db: Session, j: dict, uid: str) -> str | None:
    """None = may be invited / may join now; otherwise the reason."""
    from .v2common import blocked_between
    if j["kind"] == "group":
        c = db.get(M.Conv, j["refId"])
        if not c or not c.group: return "blocked"
        if uid in (c.members or []): return "already_member"
        from .routes_groups import may_join
        if not may_join(db, c, uid): return "blocked"   # a room: only for members of its group
        from .routes_groups import settings as gset
        g = gset(c)
        if any(x and blocked_between(db, x, uid) for x in [g["owner"], *g["admins"]]): return "blocked"
        return None
    t = db.get(M.Town, j["refId"])
    if not t or t.suspended or db.get(M.TownBan, (t.id, uid)): return "blocked"
    if db.get(M.TownMember, (t.id, uid)): return "already_member"
    owner = db.scalar(select(M.TownMember.user_id).where(M.TownMember.town_id == t.id, M.TownMember.role == "owner").limit(1))
    if owner and blocked_between(db, owner, uid): return "blocked"
    return None

def _room_left(db: Session, j: dict) -> int:
    from sqlalchemy import func
    from .lead_billing import settings
    cap = int(settings(db)["joinCaps"][j["kind"]])
    if j["kind"] == "group":
        c = db.get(M.Conv, j["refId"]); n = len(c.members or []) if c else cap
    else: n = db.scalar(select(func.count()).select_from(M.TownMember).where(M.TownMember.town_id == j["refId"])) or 0
    return max(0, cap - n)


@router.get("/lead-forms/join-targets")
def targets(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What lead_billing.validate_join accepts: only what this person runs."""
    from .routes_chat import my_convs
    from .routes_groups import role
    from .routes_leadforms import _on
    _on(db, u); out = [{"kind": "group", "refId": c.id, "title": c.title} for c in my_convs(db, u) if c.group and role(c, u.id) in ("owner", "admin")]
    q = select(M.Town).join(M.TownMember, M.TownMember.town_id == M.Town.id).where(M.TownMember.user_id == u.id, M.TownMember.role.in_(("owner", "admin")), M.Town.suspended.is_(False))
    return out + [{"kind": "town", "refId": t.id, "title": t.name} for t in db.scalars(q)]


class JoinIn(BaseModel): join: dict | None = None

@router.put("/lead-forms/{fid}/join")
def set_join(fid: str, b: JoinIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """For people who answer or are invited from now on. Invitations already sent keep the group they named."""
    from . import lead_billing as LB
    from .routes_leadforms import _on, _own
    _on(db, u); f = _own(db, fid, u); f.spec = {**(f.spec or {}), "join": LB.validate_join(db, u, b.join)}
    audit(db, u.handle, "leadform.join", f"{fid} {f.spec['join']}"); db.commit(); return {"join": f.spec["join"]}


class InviteIn(BaseModel):
    responseIds: list[str] | None = Field(default=None, max_length=MAX_PER_OP + 1)
    all: bool = False


@router.post("/lead-forms/{fid}/invites")
def invite(fid: str, b: InviteIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .routes_leadforms import LeadResponse
    f, j = _form(db, fid, u)
    q = select(LeadResponse).where(LeadResponse.form_id == fid)
    if not b.all:
        if not b.responseIds: raise HTTPException(400, "Pick responses, or all: true")
        if len(b.responseIds) > MAX_PER_OP: raise HTTPException(400, f"At most {MAX_PER_OP:,} people per invitation batch")
        q = q.where(LeadResponse.id.in_(b.responseIds))
    rows = db.scalars(q.order_by(LeadResponse.at)).all()
    skipped = {k: 0 for k in ("already_member", "blocked", "no_account", "no_consent", "duplicate", "over_limit", "full")}
    room = _room_left(db, j); queued = 0; seen: set[str] = set(); now = M.now_ms()
    group_title = (db.get(M.Conv, j["refId"]).title if j["kind"] == "group" and db.get(M.Conv, j["refId"]) else
                   (db.get(M.Town, j["refId"]).name if j["kind"] == "town" and db.get(M.Town, j["refId"]) else "a group"))
    for r in rows:
        if not r.user_id: skipped["no_account"] += 1; continue
        if r.status in ("invalid", "disputed") or not r.marketing_opt_in: skipped["no_consent"] += 1; continue
        if r.user_id in seen or (db.get(M.KV, (NS, _key(r.user_id, fid))) and (db.get(M.KV, (NS, _key(r.user_id, fid))).value or {}).get("status") in ("pending", "accepted")):
            skipped["duplicate"] += 1; continue
        if queued >= MAX_PER_OP: skipped["over_limit"] += 1; continue
        if (why := _target_ok(db, j, r.user_id)): skipped[why] += 1; continue
        if queued >= room: skipped["full"] += 1; continue
        seen.add(r.user_id); queued += 1
        db.merge(M.KV(ns=NS, key=_key(r.user_id, fid), value={"form": fid, "kind": j["kind"], "ref": j["refId"], "from": u.id, "title": group_title,
                                                                "status": "pending", "at": now, "exp": now + TTL_MS}))
        db.add(M.Notice(user_id=r.user_id, kind="system", title=f"You're invited to join {group_title}"[:120],
                        body=f"{u.name} invited you after you answered their form. Accept or decline in Invitations — nothing changes until you choose.",
                        route="GroupInvites"))
    audit(db, u.handle, "leadform.invites", f"{fid} queued={queued} skipped={skipped}"[:300]); db.commit()
    return {"queued": queued, "skipped": skipped, "roomLeft": max(0, room - queued), "maxPerOperation": MAX_PER_OP}


def _form_rows(db: Session, fid: str):
    return db.scalars(select(M.KV).where(literal_column("kv.ns = 'leadinv'"), literal_column("(kv.value ->> 'form')", String) == fid)).all()      # constants, as the index has them (b2d4f6a8c0e3); kvutil.kv_by when that is folded

def _status(v: dict) -> str:
    return "expired" if v.get("status") == "pending" and v.get("exp", 0) < M.now_ms() else v.get("status", "pending")

@router.get("/lead-forms/{fid}/invites")
def counts(fid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _form(db, fid, u, need=False)
    out = {k: 0 for k in ("pending", "accepted", "declined", "expired", "revoked", "failed")}
    for r in _form_rows(db, fid): out[_status(r.value)] = out.get(_status(r.value), 0) + 1
    return out

@router.delete("/lead-forms/{fid}/invites")
def revoke(fid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _form(db, fid, u, need=False); n = 0      # open invitations can be taken back after the form's group was removed
    for r in _form_rows(db, fid):
        if _status(r.value) == "pending": r.value = {**r.value, "status": "revoked"}; n += 1
    audit(db, u.handle, "leadform.invites_revoke", f"{fid} {n}"); db.commit(); return {"revoked": n}


@router.get("/me/group-invites")
def my_invites(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    out = []      # stays open when the section is off: a person must see what they can decline (only accepting is switched)
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(f"{u.id}:", autoescape=True))):
        v = r.value or {}
        if _status(v) == "pending": out.append({"formId": v["form"], "kind": v["kind"], "title": v.get("title"), "expiresAt": v["exp"], "at": v["at"]})
    return out


@router.post("/me/group-invites/{fid}/{action}")
def answer(fid: str, action: Literal["accept", "decline"], u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if action == "accept": from .realtime import section_on; section_on(db, u, "groupInvites")      # declining always works
    r = db.get(M.KV, (NS, _key(u.id, fid)), with_for_update=True)
    if not r or _status(r.value) != "pending": raise HTTPException(404, "No open invitation")
    v = dict(r.value)
    if action == "decline":
        r.value = {**v, "status": "declined", "answeredAt": M.now_ms()}; db.commit(); return {"status": "declined"}
    j = {"kind": v["kind"], "refId": v["ref"]}
    if (why := _target_ok(db, j, u.id)):
        r.value = {**v, "status": "accepted" if why == "already_member" else "failed", "result": why}; db.commit()
        if why == "already_member": return {"status": "accepted", "result": "already"}
        raise HTTPException(409, "You can't join this group")
    if _room_left(db, j) <= 0: r.value = {**v, "status": "failed", "result": "full"}; db.commit(); raise HTTPException(409, "This group is full")
    from .routes_leadforms import LeadForm
    from .lead_billing import do_join
    res = do_join(db, db.get(LeadForm, fid), u, True, j)   # the group they were invited to; the same join path (cap, blocks, bans) as a consented join on the form
    r.value = {**v, "status": "accepted" if res in ("joined", "already") else "failed", "result": res, "answeredAt": M.now_ms()}
    audit(db, u.handle, "leadform.invite_accept", f"{fid} {res}"); db.commit()
    if res not in ("joined", "already"): raise HTTPException(409, "You can't join this group")
    return {"status": "accepted", "result": res}


# ---------------------------------------------------------------- owner 12 Dec, leads part B: chat with a lead, a group per form
# features.leadChat (OFF). Only people who said yes to being contacted (lead form: marketing opt-in; ad lead: consent) and who
# are signed-in VibeLoop users. The chat is the normal one-per-pair chat (open_dm): a stranger gets it as a message request,
# and blocks win. The group is a normal Hush group the form owner runs; people still join only by saying yes (do_join, invites).
class ChatIn(BaseModel):
    module: Literal["hush", "glow"] = "hush"


def _chat_on(db: Session, u: M.User):
    from .realtime import feature
    if feature(db, u, "leadChat") is not True: raise HTTPException(404, "Not available")


def _open_lead_chat(db: Session, me: M.User, uid: str | None, module: str) -> dict:
    t = db.get(M.User, uid) if uid else None
    if not t or getattr(t, "deleted", False): raise HTTPException(409, "This lead has no VibeLoop account to chat with")
    if t.id == me.id: raise HTTPException(400, "That's you")
    from .routes_chat import open_dm
    c = open_dm(db, me, t, module); return {"convId": c.id, "module": module}


@router.post("/lead-forms/{fid}/responses/{rid}/chat")
def chat_form_lead(fid: str, rid: str, b: ChatIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .routes_leadforms import LeadResponse, _on, _own
    _on(db, u); _chat_on(db, u); f = _own(db, fid, u)
    r = db.get(LeadResponse, rid)
    if not r or r.form_id != f.id: raise HTTPException(404, "Lead not found")
    if r.status in ("invalid", "withdrawn") or not r.marketing_opt_in: raise HTTPException(403, "This person didn't agree to be contacted")
    out = _open_lead_chat(db, u, r.user_id, b.module)
    if r.status == "new": r.status = "contacted"
    audit(db, u.handle, "leadform.chat", f"{fid} {rid}"); db.commit(); return out


@router.post("/business/leads/{lid}/chat")
def chat_ad_lead(lid: str, b: ChatIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    _chat_on(db, u)
    from .routes_ad_creatives import AdLead
    from .routes_advertisers import my_adv
    a = my_adv(db, u); x = db.get(AdLead, lid)
    if not x or x.advertiser_id != a.id: raise HTTPException(404, "Lead not found")
    if not x.consent: raise HTTPException(403, "This person didn't agree to be contacted")
    out = _open_lead_chat(db, u, x.user_id, b.module)
    if not x.stage: x.stage = "contacted"
    audit(db, u.handle, "leads.chat", lid); db.commit(); return out


@router.post("/lead-forms/{fid}/auto-group")
def auto_group(fid: str, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    """A Hush group for this form, run by its owner, made once; the form then leads there. Its size limit is the admin's
    leads joinCaps.group (1,000 by default), checked on every join."""
    from .routes_leadforms import _on, _own
    from .routes_groups import G, need_parent
    from . import lead_billing as LB
    _on(db, u); _chat_on(db, u); f = _own(db, fid, u)
    j = (f.spec or {}).get("join") or {}
    if j.get("auto") and (c := db.get(M.Conv, j.get("refId") or "")) and c.group:
        need_parent(db, c, u.id)                                              # R44: a ban from the group it made still holds
        return {"join": j, "convId": c.id, "made": False, "cap": int(LB.settings(db)["joinCaps"]["group"])}
    c = M.Conv(title=(" ".join(f.name.split()) or "Leads")[:80], group=True, members=[u.id], created_by=u.id,
               state={u.id: {}, G: {"owner": u.id, "admins": [], "onlyAdminsPost": False}})
    db.add(c); db.flush(); need_parent(db, c, u.id)                           # R44: same ban check as every other way in
    j = {"kind": "group", "refId": c.id, "auto": True}; f.spec = {**(f.spec or {}), "join": j}
    audit(db, u.handle, "leadform.auto_group", f"{fid} {c.id}"); db.commit()
    return {"join": j, "convId": c.id, "made": True, "cap": int(LB.settings(db)["joinCaps"]["group"])}
