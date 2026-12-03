"""What staff may do with a person's privacy request. An erasure can't be undone, so under the person's row lock it is asked again whether it still stands: the newest open deletion
request, the dates it set still in the account (a cancelled one has none), the promised time over, and two different people of the staff, neither of them the person."""
from fastapi import HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .security import audit

OPEN, NS, NS_START, NS_REJECT, WAIT_MS = ("pending", "scheduled"), "privacy_erase", "privacy_start", "privacy_reject", 72 * 3_600_000
STARTED = "Your account is going to be deleted"


def _refuse(db: Session, a: M.User, rid: str, action: str, why: str):
    """Nothing is changed; the try itself is written down."""
    who = a.handle; db.rollback(); audit(db, who, f"privacy.{action}_refused", f"{rid}: {why}"[:200]); db.commit()
    raise HTTPException(409, why + " Nothing was done.")

def _own_dates(db: Session, r: M.PrivacyRequest, u: M.User) -> bool:
    """Do the dates in the account belong to this very request?"""
    st = u.settings or {}; at, asked = st.get("deleteAt"), st.get("deleteRequestedAt")
    if not isinstance(at, int) or not isinstance(asked, int): return False
    newest = db.scalar(select(M.PrivacyRequest.id).where(M.PrivacyRequest.user_id == u.id, M.PrivacyRequest.kind == "deletion", M.PrivacyRequest.status.in_(OPEN)).order_by(M.PrivacyRequest.at.desc(), M.PrivacyRequest.id.desc()).limit(1))
    k = db.get(M.KV, (NS_START, r.id), populate_existing=True)
    if k is not None and isinstance(k.value, dict) and k.value.get("started") == asked: return True      # staff started the time for this one
    return newest == r.id and r.status == "scheduled" and asked - 60_000 <= (r.at or 0) <= asked + 60_000

def _why_not(db: Session, r: M.PrivacyRequest, u: M.User) -> str | None:
    s = u.settings or {}; at = s.get("deleteAt")
    if s.get("deletedAt"): return "This account is erased already."
    if not isinstance(at, int) or not isinstance(s.get("deleteRequestedAt"), int): return "This person has no deletion running (cancelled, or never started in the app)."
    if not _own_dates(db, r, u): return "The deletion that is running belongs to another request of this person."
    if u.suspended: return "This person is suspended and can't sign in to change their mind. It is held until they can."
    if at > M.now_ms(): return "The person was promised time to change their mind and it isn't over yet."
    return None

def _staff(db: Session, b: M.User | None) -> bool:
    """Is the first one still somebody who may say it? Asked again when the second one does."""
    from .perms import STAFF_ROLES, user_perms
    return bool(b) and not b.suspended and not (b.settings or {}).get("deletedAt") and (b.role == "owner" or b.role in STAFF_ROLES and "privacy.write" in user_perms(db, b))

def _same(a: M.User, b: M.User) -> bool: return a.id == b.id or (a.email or "").lower() == (b.email or "").lower()

def _second(db: Session, r: M.PrivacyRequest, u: M.User, a: M.User, action: str, ns: str, k, reason: str = ""):
    """The other member of the staff who said the same in the last 72 hours; or the answer that one is needed, and this one's word is kept."""
    rid = r.id
    if _same(a, u): _refuse(db, a, rid, action, "Nobody does this for their own account.")
    v = k.value if k and isinstance(k.value, dict) and isinstance(k.value.get("at"), int) and k.value["at"] > M.now_ms() - WAIT_MS else {}
    b = db.get(M.User, v["by"]) if v.get("by") else None
    ok = _staff(db, b)
    if ok and not _same(a, b): return b
    if not ok: db.merge(M.KV(ns=ns, key=rid, value={"by": a.id, "at": M.now_ms(), **({"reason": reason} if reason else {})}))
    audit(db, a.handle, f"privacy.{action}_first", rid); db.commit()
    return JSONResponse(status_code=202, content={"ok": False, "secondPerson": True, "message": "A different member of the privacy staff must confirm this within 72 hours."})

def _start(db: Session, r: M.PrivacyRequest, u: M.User | None, a: M.User):
    """A deletion asked for by the form sets no date, and the law gives the person the right to it: two of the staff start the same waiting time the app's own request starts, from now.
    The person is told, stays signed in, and can cancel it like any other."""
    from .perms import STAFF_ROLES
    from .routes_trust import notify, sec_event, ua
    s = dict((u.settings if u else None) or {})
    if not u or s.get("deletedAt"): _refuse(db, a, r.id, "start", "This account is erased already.")
    if r.kind != "deletion": _refuse(db, a, r.id, "start", "Only a deletion has a waiting time.")
    if u.role in STAFF_ROLES or u.role == "owner": _refuse(db, a, r.id, "start", "Staff accounts are removed by another owner in the admin panel.")
    if s.get("deleteAt"): _refuse(db, a, r.id, "start", "The waiting time of a deletion is running already.")
    k = db.get(M.KV, (NS_START, r.id), with_for_update=True, populate_existing=True)
    b = _second(db, r, u, a, "start", NS_START, k)
    if not isinstance(b, M.User): return b
    now, days = M.now_ms(), max(1, int(ua(db, "privacy.deletionGraceDays") or 0))   # never at once: the person didn't confirm it in the app
    u.settings = {**s, "deleteRequestedAt": now, "deleteAt": now + days * 86_400_000}; r.status = "scheduled"
    from .v2common import forget_pending_deletion; forget_pending_deletion(db)   # hidden from now on
    from .routes_orbit import end_for; end_for(db, u.id)
    k = db.get(M.KV, (NS_START, r.id)); k.value = {"started": now, "by": b.id, "and": a.id}
    for x in db.scalars(select(M.PrivacyRequest).where(M.PrivacyRequest.user_id == u.id, M.PrivacyRequest.kind == "deletion", M.PrivacyRequest.status.in_(OPEN), M.PrivacyRequest.id != r.id)): x.status = "merged"
    from .erasure_hold import held      # ERASURE_HOLD: no date is promised while erasing waits for a review
    body = ("You asked for it. You are signed out and your account is hidden from everyone; it is fully erased after a review, within the period the law allows. You can cancel until then: Privacy & Safety, Delete account."
            if held() else f"You asked for it. On the day {days} days from now everything is erased. You can cancel until then: Privacy & Safety, Delete account.")
    db.add(M.Notice(user_id=u.id, kind="system", title=STARTED, body=body, route="AccountStanding")); sec_event(db, u, "deletion_scheduled", f"in {days} days, by staff on the person's request")
    audit(db, a.handle, "privacy.start", f"{r.id} with {b.handle}, {days}d"); uid = u.id; db.commit()
    notify(uid, STARTED, body); return {"ok": True, "deleteAt": now + days * 86_400_000}

def open_infos(db: Session, rows: list) -> list[dict]:
    """For the staff's list [(request, user)]: is it late, is there a waiting time at all, who has said the first word? Three questions to the database, however long the list is."""
    from .routes_retention import policy
    now, due = M.now_ms(), policy(db)["dsarDueDays"] * 86_400_000
    words = {NS: "fulfil", NS_START: "start", NS_REJECT: "reject"}; ids = [r.id for r, _ in rows if r.status in OPEN]; first: dict = {}
    for k in db.scalars(select(M.KV).where(M.KV.ns.in_(words), M.KV.key.in_(ids))) if ids else ():
        v = k.value if isinstance(k.value, dict) else {}
        if v.get("by") and isinstance(v.get("at"), int) and v["at"] > now - WAIT_MS: first[k.key] = {"action": words[k.ns], "by": v["by"], "until": v["at"] + WAIT_MS, "reason": v.get("reason")}
    who = {i: h for i, h in db.execute(select(M.User.id, M.User.handle).where(M.User.id.in_({f["by"] for f in first.values()})))} if first else {}
    from .leaving import NS as WAIT
    people = {r.user_id for r, _ in rows if r.kind == "deletion"}
    waits = {k.key: k.value for k in db.scalars(select(M.KV).where(M.KV.ns == WAIT, M.KV.key.in_(people))) if isinstance(k.value, dict)} if people else {}
    out = []
    for r, u in rows:
        live, s = r.status in OPEN, (u.settings if u else None) or {}; f = first.get(r.id)
        d = {"overdue": live and now > (r.at or 0) + due, "first": {**f, "by": who[f["by"]]} if f and f["by"] in who else None}
        if r.kind == "deletion":
            d |= {"undated": live and not s.get("deleteAt") and not s.get("deletedAt"), "deleteAt": s.get("deleteAt") if live else None}
            if live and u and u.suspended and isinstance(s.get("deleteAt"), int) and s["deleteAt"] <= now: d |= {"held": True, "heldSince": max(s["deleteAt"], s["suspendedAt"] if isinstance(s.get("suspendedAt"), int) else 0)}
            if live and u and r.user_id in waits: d |= {"moneySince": waits[r.user_id].get("since"), "money": waits[r.user_id].get("reasons")}
        out.append(d)
    return out

BACK_MS = 7 * 86_400_000
LATER = ("Your account is going to be deleted", "You asked for this before your account was suspended. Because you couldn't sign in, you have seven more days: you can cancel in Privacy & Safety, Delete account.")

def after_suspension(db: Session, u: M.User) -> bool:
    """A suspension has just ended (under the person's lock, settings read anew). A deletion whose date passed meanwhile, or is nearly there, gets seven days from now: they couldn't sign in
    to cancel it. True: they are told (the caller sends the push after its commit: told_later). The request stays the same one (it is known by when it was asked)."""
    s = dict(u.settings or {}); at, until = s.get("deleteAt"), M.now_ms() + BACK_MS
    if s.get("deletedAt") or not isinstance(at, int) or at >= until: return False
    u.settings = {**s, "deleteAt": until, "deleteMovedAt": M.now_ms()}
    db.add(M.Notice(user_id=u.id, kind="system", title=LATER[0], body=LATER[1], route="AccountStanding"))
    audit(db, "system", "privacy.delete_later", f"{u.id} until {until}"); return True

def told_later(moved: bool, uid: str) -> None:
    if moved:
        from .routes_trust import notify
        notify(uid, *LATER)

def _reject(db: Session, r: M.PrivacyRequest, u: M.User | None, a: M.User, reason: str):
    """With a reason the person reads. A deletion: two people, and only what belongs to this very request: a deletion asked for elsewhere runs on."""
    reason, rid = " ".join(str(reason or "").split())[:300], r.id
    if len(reason) < 10: _refuse(db, a, rid, "reject", "Write the reason in a sentence: the person reads it.")
    erased = bool(u and (u.settings or {}).get("deletedAt")); ran = False
    if r.kind == "deletion" and u and not erased:
        k = db.get(M.KV, (NS_REJECT, rid), with_for_update=True, populate_existing=True); b = _second(db, r, u, a, "reject", NS_REJECT, k, reason)
        if not isinstance(b, M.User): return b
        if ran := _own_dates(db, r, u): s = dict(u.settings); s.pop("deleteAt"); s.pop("deleteRequestedAt"); s.pop("deleteMovedAt", None); u.settings = s; __import__("app.v2common", fromlist=["x"]).forget_pending_deletion(db)
        body = ("Your account won't be deleted on the date you were given. " if ran else "") + f"Why: {reason} You can ask again in Privacy & Safety, or write to us in Speak Up."
        db.add(M.Notice(user_id=u.id, kind="system", title="Your deletion request wasn't carried out", body=body, route="AccountStanding"))
    elif u and not erased: db.add(M.Notice(user_id=u.id, kind="system", title="Your data request wasn't carried out", body=f"Why: {reason} You can ask again, or write to us in Speak Up.", route="AccountStanding"))
    r.status = "rejected"
    for ns in (NS, NS_START, NS_REJECT):
        if x := db.get(M.KV, (ns, rid)): db.delete(x)
    audit(db, a.handle, "privacy.reject", f"{rid}: {reason}"[:300]); uid = u.id if u else None; db.commit()
    if ran:
        from .leaving import end_sharing
        end_sharing(db, uid); db.commit()      # after the commit: the person isn't held any more
    return {"ok": True, "deletionStopped": ran}

def act(db: Session, rid: str, action: str, a: M.User, reason: str = ""):
    r = db.get(M.PrivacyRequest, rid)
    if not r or action not in ("fulfil", "reject", "start"): raise HTTPException(400, "Invalid")
    u = db.get(M.User, r.user_id, with_for_update=True, populate_existing=True)   # the person first, then their rows: as the hourly purge does
    db.refresh(r)   # under the lock: the person may have cancelled, or somebody else decided, while this one waited
    if r.status not in OPEN: _refuse(db, a, rid, action, f"This request is {r.status} already.")
    if action == "reject": return _reject(db, r, u, a, reason)
    if action == "start": return _start(db, r, u, a)
    if r.kind == "deletion":
        if not u: _refuse(db, a, rid, action, "This account doesn't exist.")
        if why := _why_not(db, r, u): _refuse(db, a, rid, action, why)
        from .erasure_hold import held
        if held(): _refuse(db, a, rid, action, "Erasing accounts is paused on this server.")   # before the second person is asked
        k = db.get(M.KV, (NS, rid), with_for_update=True, populate_existing=True)
        from . import leaving as LV
        if why := LV.reasons(db, u.id): _refuse(db, a, rid, action, f"Money isn't settled: {', '.join(why)[:120]}.")      # the row is ours FOR UPDATE: nothing begins after this
        b = _second(db, r, u, a, "fulfil", NS, k)
        if not isinstance(b, M.User): return b
        from .routes_trust import purge_user
        r.status = "fulfilled"
        for ns in (NS, NS_START, NS_REJECT):
            if x := db.get(M.KV, (ns, rid)): db.delete(x)
        purge_user(db, u, a.handle)
        audit(db, a.handle, "privacy.fulfil", f"{rid} with {b.handle}"); db.commit(); return {"ok": True}
    r.status = "fulfilled"; audit(db, a.handle, "privacy.fulfil", rid); db.commit(); return {"ok": True}
