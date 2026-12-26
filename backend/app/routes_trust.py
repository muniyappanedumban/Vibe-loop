"""Trust & safety, privacy and reliability (P0 steps 2–7):

2. Account deletion with a grace period + purge job; "Your data" export.
3. Age protection: birth date at sign-up, minimum age, teen-safe defaults (hooks used by routes_identity.register).
4. Appeals: bans, removed posts, blocked media and spam restrictions; admin decision queue.
5. Anti-spam: new-account limits, bulk same-text detection, auto-restrict, spam flags + suspicion score for staff.
6. Content scanning: hash blocklist, uploads held until a scanner (Scanner plug) or a moderator clears them.
7. Incident log (auto + manual) for security / safety / outage response.

Every behaviour has an admin switch in User App Settings (privacy.*, safety.*, spam.*).
"""
import hashlib, logging, os, threading
from datetime import date, datetime
from .resilience import http as httpx  # EM-21-032 circuit breaker per provider host
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select, func, or_, and_
from sqlalchemy.orm import Session
from .db import get_db, SessionLocal
from . import models as M
from .security import current_user, current_user_any, require, audit
from .stepup import require_step_up
from .ratelimit import client_ip

log = logging.getLogger("vibeloop.trust")
router = APIRouter()
from . import consents as _CONS  # noqa: E402  ENT-11 consent records
from . import compliance as _COMP  # noqa: E402  EM-02-029 compliance overview
router.include_router(_COMP.router)
router.include_router(_CONS.router)
from . import routes_retention as _RT  # noqa: E402  ADMIN-9 retention + staff DSAR export
router.include_router(_RT.router)
from .perms import perm, STAFF_ROLES
STAFF = perm("moderation")
HOUR, DAY = 3_600_000, 86_400_000
from .config_resolver import BASE as _BASE  # noqa: E402
from .feature_registry import META as _META  # noqa: E402
_BASE["features"].setdefault("standingWhatWorks", False); _META["standingWhatWorks"] = ("core", "vibeloop8", "normal", [])      # 26 Dec UX gap 11: what still works on a limited or suspended account

def ua(db: Session, path: str, user=None):
    from .user_app import setting
    return setting(db, path, user)

def sec_event(db: Session, u: M.User, kind: str, detail: str = "", req: Request | None = None):
    from .routes_security import event
    event(db, u, kind, detail, client_ip(req) if req else "")

def st(u: M.User) -> dict: return dict(u.settings or {})

def incident(db: Session, title: str, severity: str = "medium", kind: str = "auto", detail: str = "", user_id: str | None = None) -> M.Incident:
    i = M.Incident(title=title[:200], severity=severity, kind=kind, detail=detail, user_id=user_id, timeline=[{"at": M.now_ms(), "by": "system", "note": "opened"}])
    db.add(i); log.warning("incident %s [%s] %s", kind, severity, title)
    return i

def notify(uid: str, title: str, body: str, route: str = "AccountStanding"):
    try:
        from .push import queue
        queue(uid, "security", title, body, {"route": route}, force=True)
    except Exception: pass

# =====================================================================
# 2 · deletion + export
# =====================================================================
class DeleteIn(BaseModel): confirm: str = Field(min_length=2, max_length=60)

def deletion_json(u: M.User) -> dict:
    s = st(u); return {"scheduled": bool(s.get("deleteAt")), "deleteAt": s.get("deleteAt"), "requestedAt": s.get("deleteRequestedAt")}

@router.post("/me/delete")
def request_delete(b: DeleteIn, req: Request, u: M.User = Depends(current_user_any), db: Session = Depends(get_db)):
    if not ua(db, "privacy.selfDelete"): raise HTTPException(403, "Account deletion from the app is turned off — contact support")
    if b.confirm.strip().lstrip("@").lower() != u.handle.lstrip("@").lower(): raise HTTPException(400, f"Type your @ID ({u.handle}) to confirm")
    if u.role in STAFF_ROLES: raise HTTPException(409, "Staff accounts are removed by another owner in the admin panel")
    grace = ua(db, "privacy.deletionGraceDays"); now = M.now_ms()
    from .private_account import fresh_settings; fresh_settings(db, u, whole=grace == 0)
    if st(u).get("deleteAt"): db.rollback(); return deletion_json(u)   # asked twice at once: the first date stays
    s = st(u); s.update(deleteRequestedAt=now, deleteAt=now + grace * DAY); u.settings = s
    from .v2common import forget_pending_deletion; forget_pending_deletion(db)
    db.add(M.PrivacyRequest(user_id=u.id, kind="deletion", status="scheduled"))
    from .erasure_hold import held
    if grace or held(): sec_event(db, u, "deletion_scheduled", f"in {grace} days" if grace else "waits: erasing is on hold", req)
    from .routes_orbit import end_for; end_for(db, u.id)
    audit(db, u.handle, "privacy.self_delete", f"grace={grace}d")
    from . import leaving as LV
    db.flush()
    if grace == 0 and not held() and not LV.may_erase(db, u):   # held: scheduled for now, and erased when the hold ends
        from .session_end import drop_tokens; drop_tokens(db, u.id, tell=True, words="deleted")
        purge_user(db, u, "self"); db.commit(); return {"deleted": True}
    # sign out every device: coming back and signing in is how you cancel
    from .session_end import end; end(db, u.id, words="deleting")   # someone else may have asked for it, also with a copied sign-in of one of these phones: all are told
    u.token_version = (u.token_version or 0) + 1
    waits = LV.words(LV.reasons(db, u.id))
    db.commit(); return {**deletion_json(u), "waits": waits}

@router.get("/me/deletion")
def my_deletion(u: M.User = Depends(current_user_any), db: Session = Depends(get_db)):
    """asked: the newest request of the form that was never scheduled (it waits, or staff answered it)."""
    q = db.scalar(select(M.PrivacyRequest).where(M.PrivacyRequest.user_id == u.id, M.PrivacyRequest.kind == "deletion", M.PrivacyRequest.status.not_in(("scheduled", "cancelled", "merged"))).order_by(M.PrivacyRequest.at.desc(), M.PrivacyRequest.id.desc()).limit(1))
    from . import leaving as LV
    from .erasure_hold import held
    return {**deletion_json(u), "waits": LV.words(LV.reasons(db, u.id)), "graceDays": ua(db, "privacy.deletionGraceDays"), "erasureHeld": held(), "allowed": bool(ua(db, "privacy.selfDelete")) and u.role not in STAFF_ROLES and u.role != "owner", "asked": {"status": q.status, "at": q.at} if q else None, "movedAt": st(u).get("deleteMovedAt")}

@router.post("/me/deletion/cancel")
def cancel_delete(req: Request, u: M.User = Depends(current_user_any), db: Session = Depends(get_db)):
    from .private_account import fresh_settings; fresh_settings(db, u)
    s = st(u)
    mine = db.scalars(select(M.PrivacyRequest).where(M.PrivacyRequest.user_id == u.id, M.PrivacyRequest.kind == "deletion", M.PrivacyRequest.status.in_(("scheduled", "pending")))).all()
    if not s.get("deleteAt") and not mine: db.rollback(); return deletion_json(u)
    s.pop("deleteAt", None); s.pop("deleteRequestedAt", None); s.pop("deleteMovedAt", None); u.settings = s
    from . import leaving as LV; LV.forget(db, u.id); LV.end_sharing(db, u.id)   # right only while the person is held NO KEY UPDATE here, never FOR UPDATE (Orbit's start() holds share rows and then points at the person)
    for r in mine: r.status = "cancelled"   # "I keep my account" means every open one, also the form's without a date
    from .v2common import forget_pending_deletion; forget_pending_deletion(db)   # visible again
    sec_event(db, u, "deletion_cancelled", "", req); audit(db, u.handle, "privacy.delete_cancel"); db.commit()
    return deletion_json(u)

# Rows that are only about this person and can go entirely. Money records (orders, payouts, txns, subscriptions, store)
# are kept for tax/accounting law but point at the anonymised record. Chat messages stay with the other people in the
# chat (like any messenger) and show "Deleted account".
PURGE_DELETE = [("push_tokens", "user_id"), ("device_keys", "user_id"), ("edges", "user_id"), ("follow_requests", "from_id"), ("follow_requests", "to_id"),
                ("friend_requests", "from_id"), ("friend_requests", "to_id"), ("friends", "user_id"), ("friends", "friend_id"), ("statuses", "user_id"),
                ("post_reactions", "user_id"), ("spark_views", "viewer_id"), ("town_members", "user_id"), ("notices", "user_id"), ("handle_changes", "user_id"),
                ("upload_sessions", "owner_id"), ("message_receipts", "user_id"), ("collections", "owner_id"), ("auth_sessions", "user_id"),
                ("recovery_codes", "user_id"), ("comments", "by"), ("sparks", "author_id"), ("reviews", "author_id"),
                # analytics + account history: purge keeps an anonymised users row, so FK cascades never fire — list them here
                ("active_days", "user_id"), ("post_views", "viewer_id"), ("usage_days", "user_id"), ("search_history", "user_id"), ("content_prefs", "user_id"), ("search_feedback", "user_id"), ("user_interests", "user_id"),
                ("security_events", "user_id"), ("status_views", "viewer_id"), ("wellbeing_prefs", "user_id"),
                ("hush_channel_reactions", "user_id"), ("hush_channel_subs", "user_id"), ("hush_channels", "owner_id")]  # owned channels: posts/subs cascade

# Tables that reference a user but are KEPT on erasure (the users row itself is anonymised, so the link points at
# "Deleted account"). Every other table with a foreign key to users is purged automatically — a new table is erased
# by default unless it is added here with a reason. (R-ENT-10, vlq #126)
PURGE_KEEP = {
    "lift_vehicles": "lift: orders point at it; lift.erase ends it and empties name, plate and photos", "lift_trips": "lift: orders point at it; lift.erase empties the places",
    "shop_stores": "shop: buyers' orders and bills point at it; shop_erase closes it and empties its address, words and contact",
    "shop_orders": "shop: money record; shop_erase empties the address and the place", "shop_order_parts": "shop: money record of the sale; shop_erase empties the codes",
    "shop_problems": "shop: complaint about a sale; shop_erase empties the buyer's words and photos",
    "shop_banners": "shop: money record of a booked place; shop_erase empties the picture and words", "shop_plan_uses": "shop: money record", "shop_wallet_lines": "shop: money record", "shop_cases": "shop: record of a decision about a penalty",
    "trust_consents": "R123: pseudonymised by trust.erase (user_id/doc_id NULL; random subject_ref, check id, notice version, times) and kept until keep_until as proof of consent",
    "posts": "hidden + detached above (others' comments/reactions point at them)",
    "media_files": "files deleted from disk above; row kept as 'blocked' so links 404",
    "orders": "money record (tax/accounting law)", "txns": "money record", "payouts": "money record",
    "subscriptions": "money record", "creator_monetization": "monetization decision record (finance audit)",
    "advertisers": "billing record (GST invoices)",
    "speakup_tickets": "IT Rules 2021: complaint records preserved", "appeals": "moderation decision record",
    "privacy_requests": "proof the erasure request was fulfilled", "spam_flags": "safety record", "reports": "moderation record",
    "calls": "the other person's call log", "towns": "Hood owned by the user — other members stay; ownership handled by staff",
    "loops": "creator series others reacted to", "sounds": "other people's posts use the sound",
    "store_products": "deactivated above; buyers' claims/reviews reference it", "store_claims": "seller's sales record",
    "approval_tokens": "security audit of signed approvals",
    "ui_layouts": "the app's own screens, made at work: erasing the staff member who made one must not change the app",
    "competition_entries": "competitions.erase takes the person out and overwrites the name; others' brackets point at it",
}
# Somebody else's row that only names the person: the name goes, the row stays. (table, column) -> the status it had because of them, and the one it goes back to.
DETACH = {("travel_requests", "user_id"): None,      # mobility.erase empties the words; the business keeps its day
          ("shop_bookings", "user_id"): None, ("shop_prints", "user_id"): None, ("shop_proofs", "by_id"): None,      # the store's day and its counts stay without the person
          ("lift_orders", "person_id"): None, ("lift_orders", "driver_id"): None, ("lift_fees", "who_id"): None, ("lift_tips", "person_id"): None, ("lift_tips", "driver_id"): None, ("lift_stars", "by_id"): None,      # money records and the other side's history stay without the person
          ("shop_jobs", "sender_id"): None, ("shop_jobs", "buyer_id"): None, ("shop_jobs", "driver_id"): None,
          ("special_days", "by_id"): None, ("pantry_moves", "by_id"): None, ("supplier_papers", "by_id"): None,      # the store's days, stock and supplier papers are the store's: only who typed them goes
          ("agreements", "person_id"): None, ("agreements", "made_by"): None, ("agreements", "approved_by"): None, ("agreements", "accepted_by"): None,      # what two sides agreed stays, without the person
          ("brought", "by_id"): None, ("brought", "user_id"): None,      # the other one's row: the count stays
          ("loop_posts", "chosen_id"): ("agreed", "open"), ("b5_office_slots", "booked_by"): ("booked", "open"),
          ("loop_session_items", "user_id"): None,      # the host's task, given to them: nobody does it now
          ("biz_api_keys", "created_by"): None,      # the key is the business's: the row stays without the maker's name, and opens nothing once the owner is gone (biz_api.api_key)
          ("install_events", "user_id"): None}      # R170: the install record stays, the person is taken off it
def _clear_sql(t: str, c: str) -> tuple[str, dict]:
    if (t, c) not in DETACH: return f'DELETE FROM "{t}" WHERE "{c}" = :u', {}
    if not DETACH[(t, c)]: return f'UPDATE "{t}" SET "{c}" = NULL WHERE "{c}" = :u', {}
    was, now = DETACH[(t, c)]
    return f'UPDATE "{t}" SET "{c}" = NULL, status = CASE WHEN status = :was THEN :now ELSE status END WHERE "{c}" = :u', {"was": was, "now": now}
def _tell_owners(db: Session, uid: str):
    """Who was counting on them hears it, without their name. Only notices: this runs inside the erasure, which may still be undone."""
    from .addons.routes_addons_b5 import OfficeSlot
    from .loop_posts import LoopPost
    from .loop_sessions import host_left
    host_left(db, uid)
    for p in db.scalars(select(LoopPost).where(LoopPost.chosen_id == uid, LoopPost.status == "agreed")): db.add(M.Notice(user_id=p.owner_id, kind="addon", title="The person you chose can't do it", body=p.title, route="LoopPost", params={"id": p.id}))
    for s in db.scalars(select(OfficeSlot).where(OfficeSlot.booked_by == uid, OfficeSlot.status == "booked", OfficeSlot.starts_at > M.now_ms())): db.add(M.Notice(user_id=s.creator_id, kind="addon", title="A booked slot is free again", body=s.topic, route="OfficeHours"))
# Columns without a foreign key that still hold a user id (erased by name).
PURGE_EXTRA = [("otp_requests", "user_id"), ("ad_events", "user_id"), ("ad_leads", "user_id"),
               ("product_access", "user_id"), ("product_revocations", "user_id"),  # HGV2-23 paid files
               ("marketplace_offers", "by_id"), ("marketplace_ratings", "by_id"), ("marketplace_applications", "creator_id"),  # #180 pitches are personal; the payment order is kept
               ]

def _user_fk_columns() -> list[tuple[str, str]]:
    from .db import Base
    out = []
    for t in reversed(Base.metadata.sorted_tables):  # children before parents
        for c in t.columns:
            if any(fk.column.table.name == "users" and fk.column.name == "id" for fk in c.foreign_keys): out.append((t.name, c.name))
    return out

# Export (DPDP right of access): everything else that references the user, table by table, so new modules are covered
# automatically. Secret material is never exported (hashes, encrypted fields, tokens, keys, codes).
EXPORT_SKIP_TABLES = {"posts", "comments", "media_files", "security_events", "auth_sessions", "appeals", "push_tokens", "device_keys",
                      "recovery_codes", "approval_tokens", "otp_requests"}  # exported above, or secret-only
EXPORT_SECRET_COLS = ("hash", "_enc", "secret", "token", "password", "public_key", "sig", "otp")
EXPORT_ROW_LIMIT = 1000

# Rows that are the person's own but hold their id without a foreign key (export_tables covers foreign-key tables only):
# table -> (user-id column, the columns they get). The other party's id/handle is never given.
EXPORT_EXTRA = {"product_access": ("user_id", "product_id mode at"),            # HGV2-23 paid files: your opens / downloads
                "product_revocations": ("user_id", "product_id reason at"),     # HGV2-23: access removed from you, and why
                "marketplace_applications": ("creator_id", "brief_id pitch status post_id order_id invited agreement at updated_at"), "marketplace_offers": ("by_id", "application_id n amount what until at"), "marketplace_ratings": ("by_id", "application_id stars words at"),
                "wallet_entries": ("user_id", "kind amount new_balance category expires_at at"),                 # credits, not money
                "access_grants": ("subject_id", "feature mode start_at end_at at revoked_at"),                   # what staff opened for you (who and why stays with staff)
                "glow_asks": ("author_id", "kind text status answer_post_id at"), "glow_trails": ("owner_id", "kind title about category items visibility status at"),
                "sticker_answers": ("user_id", "sticker_id value at")}  # #180 your pitches

LEFT = "(a person who left)"

def export_other_tables(db: Session, uid: str) -> tuple[dict, list]:
    """(rows by table, what is missing). export_tables says what each side of a row may have; a table it doesn't know is left out and named."""
    from sqlalchemy import select as _select
    from .db import Base
    from . import export_tables as X
    out: dict = {}; missing: list = []
    from .leaving import Leaving
    lv = Leaving(db, but=uid)      # a row that names somebody who is leaving (a friend, a follower, ...) keeps the person's own data, with "(a person who left)" in their place
    extra = [(n, c, cols.split()) for n, (c, cols) in EXPORT_EXTRA.items()]
    for name, col, given in [*((n, c, None) for n, c in _user_fk_columns()), *extra]:
        if name in EXPORT_SKIP_TABLES or name == "users": continue
        table = Base.metadata.tables.get(name)
        if table is None: missing.append(name); continue
        cols = X.columns(table, col) if given is None else [c for c in given if c in table.c]
        if cols is None: missing.append(name); continue
        if not cols: continue
        sp = db.begin_nested()
        try: rows = db.execute(_select(*[table.c[c] for c in cols]).where(table.c[col] == uid, *([table.c.status != "counting"] if name == "spam_flags" else [])).limit(EXPORT_ROW_LIMIT + 1)).mappings().all(); sp.commit()
        except Exception as e: sp.rollback(); missing.append(name); log.warning("export: %s missing (%s)", name, type(e).__name__); continue
        if len(rows) > EXPORT_ROW_LIMIT: missing.append(f"{name}: first {EXPORT_ROW_LIMIT} rows only")
        rows = [dict(r) for r in rows[:EXPORT_ROW_LIMIT]]
        others = lambda r: {v for k, v in r.items() if k != col and isinstance(v, str) and 0 < len(v) <= 40}   # noqa: E731  ids are at most 40 characters
        lv.load(set().union(*map(others, rows)) if rows else ())          # one indexed lookup per table, only for the ids in hand
        rows = [{k: (LEFT if k != col and isinstance(v, str) and v in lv else v) for k, v in r.items()} for r in rows]      # their own row stays; who left is not named
        if rows: out.setdefault(name, []).extend(rows)
    return out, sorted(set(missing))

def erase_steps(db: Session, uid: str) -> list[str]:
    """Deletes what is only about this person, step by step, each on its own. Returns the steps that failed. Safe to run again."""
    from sqlalchemy import text
    from . import erase_extra
    from .safe_arrival import forget_first
    left = [] if forget_first(db, uid) else ["safe arrival watchers"]   # first, and in its own transaction
    if not erase_extra._try(db, "institutions", lambda: __import__("app.institutions", fromlist=["erase"]).erase(db, uid)): left.append("institutions")
    if not erase_extra._try(db, "bills of an employee", lambda: __import__("app.employees", fromlist=["erase"]).erase(db, uid)): left.append("bills of an employee")      # the pictures before the rows that name them
    if not erase_extra._try(db, "trust vault", lambda: __import__("app.trust", fromlist=["erase"]).erase(db, uid)): left.append("trust vault")   # R123: blobs before the rows that name them
    if not erase_extra._try(db, "telling the others", lambda: _tell_owners(db, uid)): left.append("telling the others")   # before the rows go
    kept = []      # before the rows are unlinked: both find them by the person. What fails keeps its links, so the next try still finds them
    for part, file in (("lift", "lift"), ("shop", "shop_erase"), ("travel_requests", "mobility"), ("money", "money_book")):
        if not erase_extra._try(db, part, lambda: __import__(f"app.{file}", fromlist=["erase"]).erase(db, uid)): left.append(part); kept.append(part + "_")      # noqa: B023
    done = {t for t, _ in PURGE_DELETE}
    todo = [*PURGE_DELETE, *PURGE_EXTRA, *((t, c) for t, c in _user_fk_columns() if t not in done and t not in PURGE_KEEP and t != "users")]
    todo = [(t, c) for t, c in todo if not t.startswith(tuple(kept))]
    for _ in range(2):   # twice: a row another of these tables still pointed at can be deleted once that one is gone
        todo = [(t, c) for t, c in todo if not erase_extra._try(db, f"{t}.{c}", lambda: db.execute(text(_clear_sql(t, c)[0]), {"u": uid, **_clear_sql(t, c)[1]}))]
    left += [f"{t}.{c}" for t, c in todo]
    return left + erase_extra.run(db, uid)

def erase_again(db: Session, uid: str) -> list[str]:
    from . import erase_extra
    return erase_steps(db, uid) + erase_extra.files_left(db, uid, again=True)

def purge_user(db: Session, u: M.User, by: str):
    """Erase personal data now. Idempotent. Content that others may reference is hidden + detached rather than deleted."""
    from .erasure_hold import held
    if held(): raise HTTPException(503, "Erasing accounts is paused. Nothing was erased.")   # the last stop, for every caller; before anything is touched
    uid = u.id
    from . import erase_extra
    db.flush()   # what the caller has set on u (the deletion dates) must not be lost by reading it again
    db.refresh(u, with_for_update=True)   # the person's row first, as everything else takes it: deleting the rest first would be a circle with a block or a Safe Arrival
    from . import leaving as LV; LV.forget(db, uid)
    from .look_recipe import forget
    forget(db, list(db.scalars(select(M.Spark.id).where(M.Spark.author_id == uid)))); db.flush()   # words on Blinks (KV by Blink id)
    left = erase_steps(db, uid)   # every step that can fail on its own; what failed is tried again (purge_due)
    for pr in db.scalars(select(M.Product).where(M.Product.creator_id == uid)): pr.active = False

    names = []
    from .child_safety import media_on_hold
    from .sticker_store import published_art
    keep = published_art(db)       # L199: art of a live sticker pack or a live VibeMark stays (drafts go with the person)
    for mf in db.scalars(select(M.MediaFile).where(M.MediaFile.owner_id == uid)):
        if mf.id in keep: continue
        mf.scan_status = "blocked"; mf.scan_note = "owner deleted"
        if media_on_hold(db, mf.id): mf.scan_note = "child-safety evidence hold"; continue   # kept for the authority (vlq #355)
        names.append(media_name(mf))
    from . import storage
    storage.erase(names, db)   # local files, and in s3 mode the objects; an S3 delete that fails is queued and retried
    left += erase_extra.files_left(db, uid)
    short = uid[-8:]
    u.email = f"deleted+{short}@invalid"; u.handle = f"@deleted_{short}"; u.name = "Deleted account"; u.password_hash = "!deleted"
    for attr in ("city", "cover", "pronouns", "state", "links", "phone"):
        if hasattr(u, attr): setattr(u, attr, [] if isinstance(getattr(u, attr), list) else None if attr in ("cover", "phone") else "")
    for attr in ("bio", "avatar_social", "avatar_chat"):
        if hasattr(u, attr): setattr(u, attr, None if attr.startswith("avatar") else "")
    for attr in ("profile", "social"):
        if hasattr(u, attr): setattr(u, attr, {})
    u.totp_secret = None; u.mfa_required = False; u.suspended = True; u.verified = False
    u.token_version = (u.token_version or 0) + 1; u.settings = {"deletedAt": M.now_ms(), "deletedBy": by}
    for r in db.scalars(select(M.PrivacyRequest).where(M.PrivacyRequest.user_id == uid, M.PrivacyRequest.kind == "deletion", M.PrivacyRequest.status.in_(["scheduled", "pending"]))): r.status = "fulfilled"
    audit(db, by, "privacy.purged", uid)
    erase_extra.remember(db, uid, left, by)

def _media_dir() -> str:
    from .routes_media import MEDIA_DIR
    return MEDIA_DIR

def purge_due(db: Session) -> int:
    """Accounts whose date has passed, then steps that failed earlier. One account's trouble never stops the others: each is its own transaction."""
    from .leaving import repair   # the list of leaving accounts (and their ended location sharing) is reconciled even while erasing is on hold: it erases nothing (vibeloop3 R-a)
    try: repair(db)
    except Exception as e: db.rollback(); log.error("the list of leaving accounts wasn't repaired (%s)", type(e).__name__)
    from .erasure_hold import held
    if held(): log.warning("erasing accounts is on hold (ERASURE_HOLD)"); return 0   # later steps of earlier erasures wait too
    from . import erase_extra
    from .leaving import may_erase
    now = M.now_ms(); n = 0
    from .leaving import _dated
    due = [i for i, s in _dated(db) if s["deleteAt"] and not s.get("deletedAt") and s["deleteAt"] <= now]      # the database finds them: never every account in memory
    for uid in due:
        try:
            u = db.get(M.User, uid, with_for_update=True, populate_existing=True); at = (u.settings or {}).get("deleteAt") if u else None
            if at and not u.settings.get("deletedAt") and at <= now and not u.suspended and not may_erase(db, u): purge_user(db, u, "system"); n += 1   # asked again: it may have been cancelled meanwhile. Suspended: they can't sign in to cancel, so it is held and staff see it
            db.commit()
        except Exception as e: db.rollback(); log.error("erasing an account failed (%s); tried again next time", type(e).__name__)
    erase_extra.retry(db, erase_again)
    return n

def purge_loop(stop: threading.Event, every_sec: int = 3600):
    from .leaving import repair
    db = SessionLocal()      # at once: who was leaving before this version came is hidden now, not in an hour
    try: repair(db)
    except Exception: db.rollback(); log.exception("the list of leaving accounts wasn't repaired")
    finally: db.close()
    while not stop.wait(every_sec):
        db = SessionLocal()
        def erase(db):
            if (n := purge_due(db)): log.warning("erased %d accounts past their deletion date", n)
        def moods(db):
            from .routes_chat import purge_moods
            if (m := purge_moods(db)): log.info("purged %d expired Moods", m)
        def places(db):      # location shares that have to end although nobody calls
            from . import routes_orbit
            if (o := routes_orbit.sweep(db)): log.info("ended %d location shares", o)
        def uploads(db):
            from .routes_uploads import cleanup_abandoned; cleanup_abandoned()
        from . import jobs, ai_feed, ai_search, ai_suggest, assistant, chat_games, chat_privacy, game_play, local_ai, push, trust
        try:      # each on its own: an erasure that fails never keeps a location shared, an ID picture or a message past its time
            jobs.each(db, erase, chat_privacy.sweep_all, __import__("app.engine_friends", fromlist=["x"]).sweep, __import__("app.live_home", fromlist=["x"]).sweep, __import__("app.social_extras", fromlist=["x"]).purge, __import__("app.more_glow", fromlist=["x"]).run_empty, __import__("app.chat_story_extras", fromlist=["x"]).purge, __import__("app.photo_paper_extras", fromlist=["x"]).purge, chat_games.sweep, game_play.sweep, ai_search.sweep, ai_feed.sweep, ai_suggest.sweep, local_ai.sweep, assistant.purge, __import__("app.near_copies", fromlist=["x"]).same_pass, __import__("app.view_quality", fromlist=["x"]).close_day, __import__("app.ads_plan", fromlist=["x"]).stop_ended, moods, places, trust.sweep_all, uploads, push.sweep_caps)
        finally: db.close()

@router.get("/admin/privacy/purge-left")
def admin_purge_left(a: M.User = Depends(perm("privacy")), db: Session = Depends(get_db)):
    """Accounts whose erasure isn't complete: which steps failed, since when, and the next try. Oldest first."""
    from .erase_extra import left_list
    return {"items": left_list(db)}

@router.post("/admin/privacy/purge-due/privacy")  # ADMIN-9: privacy staff can run it too
def admin_purge_due_priv(a: M.User = Depends(perm("privacy")), db: Session = Depends(get_db)): return admin_purge_due(a, db)
@router.post("/admin/privacy/purge-due")  # erases people: privacy staff only, not every moderator
def admin_purge_due(a: M.User = Depends(perm("privacy")), db: Session = Depends(get_db)):
    n = purge_due(db); audit(db, a.handle, "privacy.purge_due", str(n)); db.commit(); return {"erased": n}

@router.get("/me/export")
def export_me(req: Request, u: M.User = Depends(current_user_any), db: Session = Depends(get_db), _s=Depends(require_step_up("export"))):
    if not ua(db, "privacy.selfExport"): raise HTTPException(403, "Data download is turned off — contact support")
    from .ratelimit import enforce
    enforce("export", u.id, ip=client_ip(req))
    return build_export(db, u, req, by=u.handle)

def build_export(db: Session, u: M.User, req: Request | None, by: str, own_only: bool = False, no_chats: str = "", reason: str = "") -> dict:
    """The full personal-data export (self-service, or a staff DSAR export with by=staff handle)."""
    rows = lambda q: db.scalars(q).all()  # noqa: E731
    posts = rows(select(M.Post).where(M.Post.author_id == u.id).order_by(M.Post.at.desc()).limit(5000))
    comments = rows(select(M.Comment).where(M.Comment.by == u.id).limit(5000))
    media = rows(select(M.MediaFile).where(M.MediaFile.owner_id == u.id).limit(5000))
    events = rows(select(M.SecurityEvent).where(M.SecurityEvent.user_id == u.id).order_by(M.SecurityEvent.at.desc()).limit(500))
    sessions = rows(select(M.AuthSession).where(M.AuthSession.user_id == u.id).order_by(M.AuthSession.created_at.desc()).limit(200))
    appeals = rows(select(M.Appeal).where(M.Appeal.user_id == u.id))
    chats = []
    incomplete = [f"{n}: newest {most} only" if n in ("posts", "securityEvents", "devices") else f"{n}: first {most} only"      # a long list is cut: said, never silent
                  for n, got, most in (("posts", posts, 5000), ("comments", comments, 5000), ("media", media, 5000), ("securityEvents", events, 500), ("devices", sessions, 200)) if len(got) >= most]
    if not no_chats:
        sp = db.begin_nested()
        try:
            from . import routes_hush_settings as _H
            chats = _H.collect_chats(u, db, own_only); sp.commit()
            audit(db, by, "hush.export", str(len(chats)) if by == u.handle else f"user {u.id}: {len(chats)} chats, own messages only")
        except Exception as e: sp.rollback(); incomplete.append("chats"); log.warning("export: chats missing (%s)", type(e).__name__)
    settings = {k: v for k, v in st(u).items() if not k.startswith("totp") and k != "privateChats"}  # privateChats holds PIN/recovery/unlock-token hashes (CAT10K M028)
    if (gc := _gc(u, db)):  # export the consent record, not the one-time code material
        _once = ("codeHash", "codeExp", "tries", "sends")
        settings["guardianConsent"] = {k: {x: y for x, y in v.items() if x not in _once} if k == "studies" and isinstance(v, dict) else v for k, v in gc.items() if k not in _once}
    from sqlalchemy import text as _sql
    def raw(sql: str, **kw):  # tables owned by other modules: read by name, tolerate a missing table on older schemas
        sp = db.begin_nested()
        try: out = [dict(r._mapping) for r in db.execute(_sql(sql), kw)]; sp.commit(); return out
        except Exception: sp.rollback(); return []
    activity = {"activeDays": [r["day"] for r in raw('SELECT day FROM active_days WHERE user_id = :u ORDER BY day DESC LIMIT 1000', u=u.id)],
                "usageMinutes": raw('SELECT day, minutes FROM usage_days WHERE user_id = :u ORDER BY day DESC LIMIT 400', u=u.id),
                "searchHistory": raw('SELECT module, q, at FROM search_history WHERE user_id = :u ORDER BY at DESC', u=u.id),
                "contentPreferences": raw('SELECT module, kind, target_type AS "targetType", target, scope, reason, until, at FROM content_prefs WHERE user_id = :u ORDER BY at DESC', u=u.id),
                "interests": raw('SELECT module, interest_id AS "interest", level, until, at FROM user_interests WHERE user_id = :u', u=u.id),
                "postViews": raw('SELECT post_id AS "postId", day, watch_ms AS "watchMs", completed, source FROM post_views WHERE viewer_id = :u ORDER BY day DESC LIMIT 5000', u=u.id)}
    other, miss = ({}, []) if no_chats else export_other_tables(db, u.id); incomplete += miss
    if other.get("employees"): from .employees import mine as _work; other["employees"] = _work(db, u, 5000)      # sealed in the row; opened only here
    if other.get("shop_stores"): from .shop_checks import given as _given; other["shop_stores"] = _given(db, u.id, other["shop_stores"])      # who we may call, opened only here
    if other.get("shop_addresses"): from .shop_erase import copy as _shop_copy; other["shop_addresses"] = _shop_copy(db, u.id)      # encrypted in the row; opened only here
    if not no_chats: other["money_books"] = __import__("app.money_book", fromlist=["copy"]).copy(db, u.id)      # their money books and bills
    emergency = __import__("app.emergency", fromlist=["export"]).export(db, u.id) if by == u.handle else None
    if emergency and not emergency.pop("readable"): incomplete.append("emergencyInfo")
    from . import export_kv
    records, miss = ({}, []) if own_only or no_chats else export_kv.export(db, u.id); incomplete += miss   # the person's own download only
    sec_event(db, u, "data_exported", "" if by == u.handle else f"by staff {by}", req)
    audit(db, by, "privacy.export", "" if by == u.handle else f"user {u.id} (staff DSAR export)" + (f": {reason}" if reason else "")); db.commit()
    return {"exportedAt": M.now_ms(), "format": "vibeloop-export/1",
            "account": {"id": u.id, "handle": u.handle, "name": u.name, "email": __import__("app.v2common", fromlist=["x"]).real_email(u.email), "role": u.role, "createdAt": u.created_at, "twoFactor": bool(u.totp_secret)},
            "profile": u.profile or {}, "social": getattr(u, "social", None) or {}, "settings": settings,
            "posts": [{"id": p.id, "at": p.at, "kind": p.kind, "text": p.text, "media": p.media_url, "hidden": p.hidden, **_on_photo(p)} for p in posts],
            "comments": [{"id": c.id, "post": c.post_id, "text": c.text, "at": c.at} for c in comments],
            "media": [{"id": m.id, "kind": m.kind, "mime": m.mime, "size": m.size, "at": m.at, "status": m.scan_status} for m in media],
            "chats": chats, "incomplete": incomplete, **({"chatsNote": no_chats} if no_chats else {}),
            "devices": [{"device": s.device_name, "createdAt": s.created_at, "lastSeen": s.last_seen, "revokedAt": s.revoked_at} for s in sessions],
            "securityEvents": [{"at": e.at, "kind": e.kind, "detail": e.detail} for e in events],
            "appeals": [{"kind": a.kind, "target": a.target, "status": a.status, "at": a.at} for a in appeals], "activity": activity,
            "consents": __import__("app.consents", fromlist=["history"]).history(db, u.id),  # ENT-11
            "phoneAccounts": __import__("app.phone_accounts", fromlist=["export"]).export(db, u),
            "loopOffers": __import__("app.routes_loop_extras", fromlist=["my_offers"]).my_offers(db, u.id),
            "emergencyInfo": emergency,   # only to the person: staff see it by two people's decision alone
            "adConversions": __import__("app.routes_ad_measure", fromlist=["export"]).export(db, u.id),
            "otherData": other, "records": records}

# =====================================================================
# 3 · age protection (called from /auth/register)
# =====================================================================
def age_of(birth: str) -> int | None:
    try: y, m, d = (int(x) for x in birth.split("-")); b = date(y, m, d)
    except Exception: return None
    from .activity import IST
    t = datetime.now(IST).date()      # the day in India, wherever the server stands
    if b > t or y < 1900: return None
    return t.year - b.year - ((t.month, t.day) < (b.month, b.day))

def check_age(db: Session, birth: str | None) -> int | None:
    """Raises when the sign-up must be refused. A date and 18 are asked always, whatever the settings or the environment say (safety.ageGate no longer switches it off)."""
    from . import first_release as FR
    if not birth: raise HTTPException(400, "Add your date of birth")
    age = age_of(birth)
    if age is None: raise HTTPException(400, "Enter a real date of birth (YYYY-MM-DD)")
    mn = max(FR.MIN_AGE, ua(db, "safety.minAge"))   # max: an older, lower saved value doesn't count
    from .feature_registry import asked
    from .config_resolver import resolve
    if asked(resolve(db, None)["features"], "teenSignup") and ua(db, "safety.parentalConsent"):   # R193 (owner, 12 Dec): 16-17 may join, only with guardian consent ON (their writes wait for it: consent_block)
        mn = max(16, int(ua(db, "safety.teenSignupAge") or 18))
    if age < mn: raise HTTPException(403, f"You need to be at least {mn} to use LoopVib")
    return age

def apply_age(db: Session, u: M.User, birth: str | None, age: int | None):
    if age is None: return
    p = dict(u.profile or {}); p["birthDate"] = birth; p["teen"] = age < 18
    if age < 18 and ua(db, "safety.teenDefaults"):
        p["social_private"] = True; p["who_can_message"] = "friends"; p["hidden"] = True  # only exact-@ID search by friends finds them
    u.profile = p

# =====================================================================
# 4 · appeals
# =====================================================================
@router.get("/me/standing")
def my_standing(u: M.User = Depends(current_user_any), db: Session = Depends(get_db)):
    s = st(u); now = M.now_ms()
    removed = db.scalars(select(M.Post).where(M.Post.author_id == u.id, M.Post.hidden == True).order_by(M.Post.at.desc()).limit(50)).all()  # noqa: E712
    blocked = db.scalars(select(M.MediaFile).where(M.MediaFile.owner_id == u.id, M.MediaFile.scan_status.in_(["blocked", "pending"])).order_by(M.MediaFile.at.desc()).limit(50)).all()
    apps = db.scalars(select(M.Appeal).where(M.Appeal.user_id == u.id).order_by(M.Appeal.at.desc()).limit(50)).all()
    return {"suspended": bool(u.suspended), "restrictedUntil": s.get("restrictedUntil") if (s.get("restrictedUntil") or 0) > now else None,
            "appealsOn": bool(ua(db, "safety.appeals")),
            "removedPosts": [{"id": p.id, "text": (p.text or "")[:140], "at": p.at} for p in removed if not db.get(M.KV, ("post_deleted", p.id))],
            "removedItems": [{"id": x["id"], "text": x["label"][:140], "at": x["at"]} for x in reversed(__import__("app.removed_content", fromlist=["x"]).items(db, u.id))],
            **({"removedReviews": rv} if (rv := __import__("app.shop_store_reviews", fromlist=["x"]).taken(db, u)) else {}),
            "heldMedia": [{"id": m.id, "kind": m.kind, "status": m.scan_status, "note": m.scan_note, "at": m.at} for m in blocked if m.scan_note != "owner deleted"],
            "appeals": [appeal_json(a) for a in apps],
            **({"limits": what_works(db, u, s, now)} if __import__("app.realtime", fromlist=["feature"]).feature(db, u, "standingWhatWorks") else {})}

def what_works(db: Session, u: M.User, s: dict, now: int) -> dict | None:
    """What still works and what doesn't, from the same marks the server obeys: a suspension lets through only current_user_any's pages
    (standing, appeals, export, deletion); a limit (restrictedUntil) stops what calls assert_not_restricted. None: nothing is limited."""
    appeals = bool(ua(db, "safety.appeals"))
    if u.suspended:
        r = db.get(M.KV, ("suspend_until", u.id)); v = (r.value if r else None) or {}
        until = v.get("until") if v.get("since") == s.get("suspendedAt") and (v.get("until") or 0) > now else None
        closed = bool(s.get("suspendedAt")) and now - s["suspendedAt"] > ua(db, "safety.appealWindowDays") * DAY
        return {"kind": "suspended", "until": until, "works": ["standing", *(["appeal"] if appeals and not closed else []), "export", "delete"], "paused": ["everything"]}
    if t := restricted(u):
        return {"kind": "limited", "until": t, "works": ["browse", "settings", *(["appeal"] if appeals else []), "export"],
                "paused": ["posts", "messages", "live", "reposts", "orders"]}
    return None

def appeal_json(a: M.Appeal, u: M.User | None = None) -> dict:
    d = {"id": a.id, "kind": a.kind, "target": a.target, "reason": a.reason, "status": a.status, "note": a.note, "at": a.at, "decidedAt": a.decided_at}
    if u: d["user"] = {"id": u.id, "handle": u.handle, "name": u.name, "suspended": u.suspended}
    return d

class AppealIn(BaseModel):
    kind: str = Field(pattern=r"^(ban|post|media|restrict|campaign|creative|item|business|review)$"); target: str = Field(default="", max_length=80); reason: str = Field(min_length=10, max_length=1000)
@router.post("/appeals")
def create_appeal(b: AppealIn, req: Request, u: M.User = Depends(current_user_any), db: Session = Depends(get_db)):
    if not ua(db, "safety.appeals"): raise HTTPException(403, "Appeals are closed right now")
    from .ratelimit import enforce
    enforce("appeal", u.id, ip=client_ip(req))
    s = st(u); now = M.now_ms(); window = ua(db, "safety.appealWindowDays") * DAY; target = b.target
    if b.kind == "ban":
        if not u.suspended: raise HTTPException(400, "Your account isn't suspended")
        if s.get("suspendedAt") and now - s["suspendedAt"] > window: raise HTTPException(409, "The appeal window for this action has closed")
        target = u.id
    elif b.kind == "restrict":
        if (s.get("restrictedUntil") or 0) <= now: raise HTTPException(400, "Your account isn't restricted")
        target = u.id
    elif b.kind == "post":
        p = db.get(M.Post, target)
        if not p or p.author_id != u.id or not p.hidden: raise HTTPException(404, "No removed post with that id")
    elif b.kind == "item":      # a comment, Mood, Blink, sticker, review, service or add-on text that staff took down
        from .removed_content import item
        if not item(db, u.id, target): raise HTTPException(404, "Nothing of yours with that id was taken down")
    elif b.kind == "business":      # R169 (vibeloop5 bg): a business account staff refused (features.businessAppeals, OFF); its owner only
        from .business_appeals import may_appeal
        if not may_appeal(db, u, target): raise HTTPException(404, "No refused business of yours with that id")
    elif b.kind == "review":      # a review staff took down for a written reason (features.reviewRules, OFF)
        from .shop_store_reviews import may_appeal as review_ok
        if not review_ok(db, u, target): raise HTTPException(404, "No review of yours with that id was taken down")
    elif b.kind in ("campaign", "creative"):  # R114 port (#176): a rejected ad (owner of the business only)
        from .campaign_wizard import appeal_target_ok
        if not appeal_target_ok(db, u, b.kind, target): raise HTTPException(404, f"No rejected {b.kind} of yours with that id")
    else:
        m = db.get(M.MediaFile, target)
        if not m or m.owner_id != u.id or m.scan_status == "clean": raise HTTPException(404, "No held or blocked file with that id")
    if db.scalar(select(M.Appeal).where(M.Appeal.user_id == u.id, M.Appeal.kind == b.kind, M.Appeal.target == target, M.Appeal.status == "open")):
        raise HTTPException(409, "You already have an open appeal for this")
    a = M.Appeal(user_id=u.id, kind=b.kind, target=target, reason=b.reason.strip()); db.add(a)
    sec_event(db, u, "appeal_sent", b.kind, req); audit(db, u.handle, "appeal.create", f"{b.kind} {target}"); db.commit()
    return appeal_json(a)

@router.get("/admin/appeals")
def admin_appeals(status: str = "open", a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    q = select(M.Appeal, M.User).join(M.User, M.User.id == M.Appeal.user_id).order_by(M.Appeal.at.asc() if status == "open" else M.Appeal.at.desc()).limit(200)
    if status != "all": q = q.where(M.Appeal.status == status)
    out = []; due = ua(db, "safety.appealAnswerDays") * DAY
    for ap, usr in db.execute(q).all():
        d = {**appeal_json(ap, usr), "dueAt": ap.at + due, "overdue": (ap.decided_at or M.now_ms()) > ap.at + due}
        if ap.kind == "post" and (p := db.get(M.Post, ap.target)): d["content"] = {"text": p.text, "media": p.media_url, **_on_photo(p)}
        if ap.kind == "review" and (r := db.get(M.Review, ap.target)): d["content"] = {"text": f"{r.rating} stars. {r.text}"}
        if ap.kind == "item":
            from .removed_content import item
            if (x := item(db, usr.id, ap.target)): d["content"] = {"text": x["label"]}
        if ap.kind == "media" and (m := db.get(M.MediaFile, ap.target)): d["content"] = {"mediaId": m.id, "kind": m.kind, "status": m.scan_status, "note": m.scan_note}
        out.append(d)
    return out

class DecideIn(BaseModel): decision: str = Field(pattern=r"^(uphold|reverse)$"); note: str = Field(default="", max_length=500)
@router.post("/admin/appeals/{aid}/decide")
def decide_appeal(aid: str, b: DecideIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    ap = db.get(M.Appeal, aid, with_for_update=True, populate_existing=True)      # two staff at once: the second sees it decided, nothing is done twice
    if not ap: raise HTTPException(404, "No such appeal")
    if ap.status != "open": raise HTTPException(409, "Already decided")
    from .report_desk import give_back, other_person; other_person(db, a, ap)
    u = db.get(M.User, ap.user_id); moved = False
    if b.decision == "reverse":
        if ap.kind == "ban":
            from .private_account import fresh_settings; fresh_settings(db, u, staff=True)
            s = st(u); was = u.suspended or "suspendedAt" in s; s.pop("suspendedAt", None); u.settings = s; u.suspended = False
            from .privacy_act import after_suspension
            if was: moved = after_suspension(db, u)
        elif ap.kind == "restrict":
            from .private_account import fresh_settings; fresh_settings(db, u, staff=True)
            s = st(u); s.pop("restrictedUntil", None); u.settings = s
        elif ap.kind == "post" and (p := db.get(M.Post, ap.target)): give_back(db, p)
        elif ap.kind == "item":
            from .removed_content import undo
            if not undo(db, u.id, ap.target): raise HTTPException(409, "Nothing is left to bring back.")
        elif ap.kind == "media" and (m := db.get(M.MediaFile, ap.target)): _not_listed(db, m); m.scan_status = "clean"; m.scan_note = f"cleared on appeal by {a.handle}"; __import__("app.near_copies", fromlist=["decided"]).decided(db, m.id)
        elif ap.kind in ("campaign", "creative"):
            from .campaign_wizard import appeal_reverse; appeal_reverse(db, ap.kind, ap.target, a.handle)  # back to review, never approved by an appeal
        elif ap.kind == "business":
            from .business_appeals import reverse; reverse(db, ap.target, a.handle)      # back to review (pending), never verified by an appeal
        elif ap.kind == "review":
            from .shop_store_reviews import reverse as show_again
            if not show_again(db, ap.target): raise HTTPException(409, "Nothing is left to bring back.")
    ap.status = "reversed" if b.decision == "reverse" else "upheld"; ap.note = b.note.strip(); ap.decided_by = a.handle; ap.decided_at = M.now_ms()
    sec_event(db, u, "appeal_decided", ap.status); audit(db, a.handle, f"appeal.{ap.status}", f"{ap.id} {ap.kind} {ap.target}"); db.commit()
    from .privacy_act import told_later; told_later(moved, u.id)
    notify(u.id, "Your appeal was reviewed", "We reversed our decision." if ap.status == "reversed" else "We kept our decision. Open LoopVib for details.")
    return appeal_json(ap, u)

# =====================================================================
# 5 · anti-spam
# =====================================================================
def restricted(u: M.User) -> int | None:
    t = (u.settings or {}).get("restrictedUntil") or 0
    return t if t > M.now_ms() else None

def assert_not_restricted(u: M.User):
    if t := restricted(u):
        mins = max(1, (t - M.now_ms()) // 60_000)
        raise HTTPException(403, f"Your account is limited for {mins} more minutes because of unusual activity. You can appeal from Account standing.")

def flag(db: Session, u: M.User, kind: str, detail: str, restrict_hours: int = 24):
    auto = ua(db, "spam.autoRestrict")
    if auto:
        from .private_account import fresh_settings; fresh_settings(db, u)   # before the flag's own row points at the person
    db.add(M.SpamFlag(user_id=u.id, kind=kind, detail=detail[:300]))
    if auto and not restricted(u):
        s = st(u); s["restrictedUntil"] = M.now_ms() + restrict_hours * HOUR; u.settings = s
        from .routes_security import event
        event(db, u, "restricted", kind)
    audit(db, "system", f"spam.{kind}", f"{u.handle} {detail[:120]}")

def check_message(db: Session, u: M.User, c: M.Conv, text: str, broadcast: bool = False):
    """Called before a chat message is stored. Raises 403/429; may add a spam flag + restriction (committed even on refusal)."""
    if u.role in STAFF_ROLES: return
    assert_not_restricted(u)
    now = M.now_ms()
    new_h = ua(db, "spam.newAccountHours")
    if new_h and now - (u.created_at or now) < new_h * HOUR and not c.group:
        others = [i for i in c.members if i != u.id]
        from .v2common import are_friends
        first_here = not db.scalar(select(M.ChatMsg.id).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.sender == u.id).limit(1))
        if first_here and others and not are_friends(db, u.id, others[0]):
            started = db.scalar(select(func.count(func.distinct(M.ChatMsg.conv_id))).where(M.ChatMsg.sender == u.id, M.ChatMsg.at > now - HOUR, M.ChatMsg.at <= now))
            if started >= ua(db, "spam.newAccountDmPerHour"):
                db.add(M.SpamFlag(user_id=u.id, kind="new_account_burst", detail=f"{started} new chats in 1 h")); db.commit()
                raise HTTPException(429, "New accounts can start only a few chats per hour — try again later")
    n = 0 if broadcast else ua(db, "spam.bulkSameText"); t = (text or "").strip()      # a business broadcast (R163) has its own daily cap
    if n and len(t) >= 8:
        same = db.scalar(select(func.count(func.distinct(M.ChatMsg.conv_id))).where(M.ChatMsg.sender == u.id, M.ChatMsg.text == t, M.ChatMsg.at > now - 10 * 60_000, M.ChatMsg.conv_id != c.id))
        if same + 1 >= n:
            flag(db, u, "bulk_same_text", f"same text to {same + 1} chats in 10 min: {t[:80]}")
            if (same + 1) >= n * 3: incident(db, f"Mass messaging by {u.handle}", "medium", "spam", t[:200], u.id)
            db.commit()
            if restricted(u): assert_not_restricted(u)
    from .safety_signals import first_message
    first_message(db, u, c)      # last: the checks above commit their own flag and can refuse the message

def suspicion(db: Session, u: M.User) -> tuple[int, list[str]]: return suspicions(db, [u])[u.id]

def suspicions(db: Session, people: list[M.User]) -> dict[str, tuple[int, list[str]]]:
    """How suspicious each of these accounts looks, 0-100, and why: three counts for all of them together."""
    from .db import among
    now, ids = M.now_ms(), {u.id for u in people}
    n = lambda col, *where: dict(db.execute(select(col, func.count()).where(among(col, ids), *where).group_by(col)).all())
    flags = n(M.SpamFlag.user_id, M.SpamFlag.status.not_in(("cleared", "counting")))      # counting: safety_signals
    reports = n(M.Report.target); sent = n(M.ChatMsg.sender, M.ChatMsg.at > now - DAY, M.ChatMsg.at <= now)
    return {u.id: _suspicion(u, now, flags.get(u.id, 0), reports.get(u.id, 0), sent.get(u.id, 0)) for u in people}

def _suspicion(u: M.User, now: int, flags: int, reports: int, sent: int) -> tuple[int, list[str]]:
    score, why = 0, []
    age_h = (now - (u.created_at or now)) / HOUR
    if age_h < 24: score += 25; why.append("account < 1 day old")
    elif age_h < 24 * 7: score += 10; why.append("account < 1 week old")
    if not u.verified: score += 15; why.append("email not verified")
    if not (getattr(u, "avatar_social", None) or getattr(u, "avatar_chat", None)): score += 5; why.append("no avatar")
    if flags: score += min(40, 20 * flags); why.append(f"{flags} spam flag(s)")
    if reports: score += min(30, 10 * reports); why.append(f"{reports} report(s)")
    if sent > 300: score += 20; why.append(f"{sent} messages in 24 h")
    return min(100, score), why

@router.get("/admin/spam")
def admin_spam(status: str = "open", a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    q = select(M.SpamFlag, M.User).join(M.User, M.User.id == M.SpamFlag.user_id).order_by(M.SpamFlag.at.desc()).limit(200)
    q = q.where(M.SpamFlag.status == status) if status not in ("all", "counting") else q.where(M.SpamFlag.status != "counting")
    flags = []; rows = db.execute(q).all(); looks = suspicions(db, [x for _, x in rows])
    for f, usr in rows:
        sc, why = looks[usr.id]
        flags.append({"id": f.id, "kind": f.kind, "detail": f.detail, "status": f.status, "at": f.at,
                      "user": {"id": usr.id, "handle": usr.handle, "name": usr.name, "suspended": usr.suspended, "restrictedUntil": restricted(usr), "score": sc, "why": why}})
    recent = db.scalars(select(M.User).where(M.User.created_at > M.now_ms() - 7 * DAY, M.User.suspended == False).order_by(M.User.created_at.desc()).limit(200)).all()  # noqa: E712
    watch = sorted(({"id": x.id, "handle": x.handle, "name": x.name, "score": s, "why": w} for looks in [suspicions(db, recent)] for x in recent for s, w in [looks[x.id]] if s >= 40), key=lambda r: -r["score"])[:50]
    return {"flags": flags, "watchlist": watch}

class SpamActIn(BaseModel): action: str = Field(pattern=r"^(clear|restrict|unrestrict|suspend)$")
@router.post("/admin/spam/{fid}")
def admin_spam_act(fid: int, b: SpamActIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    f = db.get(M.SpamFlag, fid)
    if not f: raise HTTPException(404, "No such flag")
    u = db.get(M.User, f.user_id)
    from .private_account import fresh_settings; fresh_settings(db, u, staff=True)
    s = st(u)
    if b.action == "clear": f.status = "cleared"; s.pop("restrictedUntil", None)
    elif b.action == "unrestrict": s.pop("restrictedUntil", None); f.status = "cleared"
    elif b.action == "restrict": s["restrictedUntil"] = M.now_ms() + 7 * DAY; f.status = "actioned"
    else: u.suspended = True; s["suspendedAt"] = M.now_ms(); f.status = "actioned"; u.token_version = (u.token_version or 0) + 1; from .session_end import drop_tokens; drop_tokens(db, u.id); from .routes_orbit import end_for; end_for(db, u.id)
    u.settings = s; audit(db, a.handle, f"spam.{b.action}", f"{u.handle} flag={fid}"); db.commit()
    return {"ok": True, "status": f.status}

# =====================================================================
# 6 · content scanning
# =====================================================================
def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""): h.update(blk)
    return h.hexdigest()

def on_new_media(db: Session, mf: M.MediaFile, path: str, u: M.User, sha: str | None = None):
    """Called right after a file is stored, before commit. sha: of the original bytes, when they were changed since. Refuses blocklisted files; holds others when scanning is on."""
    mf.sha256 = sha or sha256_file(path)
    if ua(db, "safety.hashBlocklist") and (bh := db.get(M.BlockedHash, mf.sha256)):
        try: os.remove(path)
        except OSError: pass
        db.rollback()
        db.add(M.SpamFlag(user_id=u.id, kind="blocked_hash", detail=f"{bh.label or 'blocklisted file'} {mf.sha256[:16]}"))
        incident(db, f"Blocklisted file upload attempt by {u.handle}", "critical", "blocked_hash", f"sha256={mf.sha256} label={bh.label}", u.id)
        audit(db, "system", "media.blocked_hash", f"{u.handle} {mf.sha256}"); db.commit()
        raise HTTPException(451, "This file can't be uploaded")
    from .near_copies import check_later; check_later(db, mf)      # R71: looks like a removed file? (OFF)
    if ua(db, "safety.scanUploads"):
        mf.scan_status = "pending"; mf.scan_note = "waiting for safety check"
        mid = mf.id
        def start(_session):   # scan once the row is really committed: a fixed delay loses the race with a big strip or upload
            threading.Thread(target=_scan_async, args=(mid,), daemon=True).start()
        from sqlalchemy import event
        event.listen(db, "after_commit", start, once=True)

def _scan_async(mid: str):
    db = SessionLocal()
    try: scan_media(db, mid)
    except Exception: log.exception("scan failed for %s", mid)
    finally: db.close()

def scan_media(db: Session, mid: str) -> str | None:
    """Ask the Scanner plug. Contract: POST {mediaId, kind, mime, sha256, url} → {"verdict": "clean"|"block"|"review", "labels": [...]}."""
    from .routes_integrations import get_config
    cfg = get_config(db, "scanner"); mf = db.get(M.MediaFile, mid)
    if not mf or mf.scan_status != "pending" or not cfg or not cfg.get("enabled"): return None
    from .routes_media import scan_link
    # A scanner-only link (10 min): the media is held for this very check, so an ordinary attachment signature can't read it.
    body = {"mediaId": mf.id, "kind": mf.kind, "mime": mf.mime, "sha256": mf.sha256, "url": scan_link(media_name(mf))}
    hdr = {"Authorization": f"Bearer {cfg['apiKey']}"} if cfg.get("apiKey") else {}
    db.commit()      # nothing is held while the scanner is asked
    from .safe_links import outbound_problem
    if outbound_problem(cfg.get("url"), private_ok=True): log.error("scanner URL points at this machine or the metadata address: not called"); return None      # stays pending → manual queue
    try: r = httpx.post(cfg["url"], json=body, headers=hdr, timeout=20); data = r.json() if r.status_code < 400 else {}
    except Exception as e: log.warning("scanner unreachable: %s", type(e).__name__); return None  # stays pending → manual queue
    mf = db.get(M.MediaFile, mid, populate_existing=True)
    if not mf or mf.scan_status != "pending": return None      # erased, or decided by staff meanwhile
    v = data.get("verdict"); labels = ",".join(map(str, data.get("labels") or []))[:150]
    from .near_copies import held, remember
    db.refresh(mf, with_for_update=True)
    if mf.scan_status != "pending": db.rollback(); return None      # staff decided while the scanner was still answering
    if v == "clean" and not held(db, mid): mf.scan_status, mf.scan_note = "clean", "scanner: clean"
    elif v == "block":
        mf.scan_status, mf.scan_note = "blocked", f"scanner: {labels or 'blocked'}"
        u = db.get(M.User, mf.owner_id)
        if u: db.add(M.SpamFlag(user_id=u.id, kind="scanner_block", detail=labels or mf.id))
        if any(k in labels.lower() for k in ("csam", "child")):
            incident(db, f"Scanner flagged child-safety content from {u.handle if u else mf.owner_id}", "critical", "csam", f"media={mf.id} labels={labels}", mf.owner_id)
            if mf.sha256 and not db.get(M.BlockedHash, mf.sha256): db.add(M.BlockedHash(sha256=mf.sha256, label="scanner: " + labels, added_by="system")); remember(db, mf, "scanner: " + labels)
    else: mf.scan_note = f"needs review {labels}".strip()
    audit(db, "system", "media.scan", f"{mf.id} {mf.scan_status} {labels}"); db.commit()
    return mf.scan_status

def media_name(mf: M.MediaFile) -> str:
    """Stored file name (<id>.<ext>): the file on disk when there is one, else the usual extension for its type. In s3 mode
    the object key is the id alone, so /media/<id>.<any ext> serves it — no bucket listing needed."""
    import glob
    hits = glob.glob(os.path.join(_media_dir(), glob.escape(mf.id) + ".*"))
    if hits: return os.path.basename(hits[0])
    from .routes_uploads import ALLOWED
    ext = next((e for e, (_, mime, _f) in ALLOWED.items() if mime == mf.mime), "bin")
    return f"{mf.id}.{ext}"

def can_view_held(db: Session, m: M.MediaFile, authorization: str) -> bool:
    if m.scan_status == "clean": return True
    from .security import signed_in
    viewer = signed_in(db, authorization)
    return bool(viewer) and (viewer.role in STAFF_ROLES or (viewer.id == m.owner_id and m.scan_status == "pending"))

@router.get("/admin/scan-queue")
def scan_queue(status: str = "pending", a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    q = select(M.MediaFile, M.User.handle).join(M.User, M.User.id == M.MediaFile.owner_id).order_by(M.MediaFile.at.desc()).limit(200)
    q = q.where(M.MediaFile.scan_status == status) if status != "all" else q.where(M.MediaFile.scan_status != "clean")
    from .near_copies import HELD
    rows = db.execute(q).all(); like = {k: v.get("label") or "a removed file" for k, v in db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == HELD, M.KV.key.in_([m.id for m, _ in rows])))}
    return [{"looksLike": like.get(m.id), "id": m.id, "owner": h, "kind": m.kind, "mime": m.mime, "size": m.size, "status": m.scan_status, "note": m.scan_note, "sha256": m.sha256, "at": m.at,
             "url": "/media/" + media_name(m)} for m, h in rows]

class ScanIn(BaseModel): verdict: str = Field(pattern=r"^(clean|blocked)$"); addToBlocklist: bool = False; label: str = Field(default="", max_length=120)
def _not_listed(db: Session, m: M.MediaFile):
    if m.sha256 and db.get(M.BlockedHash, m.sha256): raise HTTPException(409, "This file is on the blocklist. Security staff take it off there first")

@router.post("/admin/media/{mid}/scan")
def admin_scan(mid: str, b: ScanIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    m = db.get(M.MediaFile, mid)
    if not m: raise HTTPException(404, "No such file")
    if b.verdict == "clean": _not_listed(db, m)
    from . import near_copies as near
    near.decided(db, m.id); m.scan_status = b.verdict; m.scan_note = f"{'cleared' if b.verdict == 'clean' else 'blocked'} by {a.handle}" + (f": {b.label}" if b.label else "")
    if b.verdict == "blocked":
        for p in db.scalars(select(M.Post).where(M.Post.media_url.like(f"/media/{m.id}.%"))): p.hidden = True; from .report_desk import stay_down; stay_down(db, p.id)
        if b.addToBlocklist and m.sha256 and not db.get(M.BlockedHash, m.sha256): db.add(M.BlockedHash(sha256=m.sha256, label=b.label or "moderator block", added_by=a.handle)); near.remember(db, m, b.label or "moderator block")
        notify(m.owner_id, "A file you uploaded was removed", "It broke the House Rules. You can appeal from Account standing.")
    audit(db, a.handle, f"media.{b.verdict}", m.id); db.commit()
    return {"id": m.id, "status": m.scan_status}

@router.post("/admin/media/{mid}/rescan")
def admin_rescan(mid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    m = db.get(M.MediaFile, mid)
    if not m: raise HTTPException(404, "No such file")
    m.scan_status = "pending"; db.commit()
    res = scan_media(db, mid)
    audit(db, a.handle, "media.rescan", f"{mid} {res or 'pending'}"); db.commit()   # every staff moderation action is audited
    return {"id": mid, "status": res or "pending", "scanner": res is not None}

class HashIn(BaseModel): sha256: str = Field(pattern=r"^[0-9a-fA-F]{64}$"); label: str = Field(default="", max_length=120)
@router.get("/admin/hash-blocklist")
def hash_list(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return [{"sha256": h.sha256, "label": h.label, "addedBy": h.added_by, "at": h.at} for h in db.scalars(select(M.BlockedHash).order_by(M.BlockedHash.at.desc()).limit(1000))]
@router.post("/admin/hash-blocklist")
def hash_add(b: HashIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from .near_copies import remember
    h = b.sha256.lower()
    if not db.get(M.BlockedHash, h): db.add(M.BlockedHash(sha256=h, label=b.label, added_by=a.handle))
    n = 0
    for m in db.scalars(select(M.MediaFile).where(M.MediaFile.sha256 == h)): m.scan_status = "blocked"; m.scan_note = "on hash blocklist"; n += 1; n == 1 and remember(db, m, b.label)
    audit(db, a.handle, "media.hash_add", f"{h} {b.label}"); db.commit(); return {"ok": True, "matchedExisting": n}
@router.delete("/admin/hash-blocklist/{h}")
def hash_del(h: str, reason: str = Query(min_length=5, max_length=300), a: M.User = Depends(perm("security.write")), db: Session = Depends(get_db)):
    """Removing a known-abuse file lets it be uploaded again: security staff only, with a reason, and the label is kept in the audit."""
    r = db.get(M.BlockedHash, h.lower())
    if not r: raise HTTPException(404, "Not on the blocklist")
    if len(reason.strip()) < 5: raise HTTPException(422, "Say why (at least 5 characters)")
    from .near_copies import forget; forget(db, r.sha256)
    audit(db, a.handle, "media.hash_remove", f"{r.sha256} [{r.label}] added by {r.added_by} · {reason.strip()}"); db.delete(r); db.commit(); return {"ok": True}

# =====================================================================
# 7 · incidents
# =====================================================================
def incident_json(i: M.Incident) -> dict:
    return {"id": i.id, "severity": i.severity, "kind": i.kind, "title": i.title, "detail": i.detail, "status": i.status, "userId": i.user_id,
            "timeline": i.timeline or [], "at": i.at, "resolvedAt": i.resolved_at}

@router.get("/admin/incidents")
def list_incidents(status: str = "active", a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    q = select(M.Incident).order_by(M.Incident.at.desc()).limit(200)
    if status == "active": q = q.where(M.Incident.status != "resolved")
    elif status != "all": q = q.where(M.Incident.status == status)
    return [incident_json(i) for i in db.scalars(q)]

class IncidentIn(BaseModel):
    title: str = Field(min_length=3, max_length=200); severity: str = Field(default="medium", pattern=r"^(low|medium|high|critical)$")
    kind: str = Field(default="manual", max_length=30); detail: str = Field(default="", max_length=5000)
@router.post("/admin/incidents")
def open_incident(b: IncidentIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    i = M.Incident(title=b.title, severity=b.severity, kind=b.kind, detail=b.detail, timeline=[{"at": M.now_ms(), "by": a.handle, "note": "opened"}])
    db.add(i); audit(db, a.handle, "incident.open", f"{b.severity} {b.title}"); db.commit(); return incident_json(i)

class IncidentPatch(BaseModel):
    status: str | None = Field(default=None, pattern=r"^(open|investigating|resolved)$"); severity: str | None = Field(default=None, pattern=r"^(low|medium|high|critical)$")
    note: str = Field(default="", max_length=2000)
@router.patch("/admin/incidents/{iid}")
def update_incident(iid: str, b: IncidentPatch, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    i = db.get(M.Incident, iid)
    if not i: raise HTTPException(404, "No such incident")
    if i.kind == "data_breach" and b.status and b.status != i.status: raise HTTPException(409, "A personal-data breach is closed on the Personal-Data Breaches page")      # the Board and the people first
    parts = []
    if b.status and b.status != i.status: parts.append(f"status → {b.status}"); i.status = b.status; i.resolved_at = M.now_ms() if b.status == "resolved" else None
    if b.severity and b.severity != i.severity: parts.append(f"severity → {b.severity}"); i.severity = b.severity
    if b.note.strip(): parts.append(b.note.strip())
    if not parts: raise HTTPException(400, "Nothing to update")
    i.timeline = [*(i.timeline or []), {"at": M.now_ms(), "by": a.handle, "note": " · ".join(parts)}]
    audit(db, a.handle, "incident.update", f"{iid} {' · '.join(parts)[:150]}"); db.commit(); return incident_json(i)

# =====================================================================
# DPDP Act 2023: verifiable parent/guardian consent (s9) + nominee (s14)
# =====================================================================
# Under-18 accounts are flagged at sign-up (profile.teen). With `safety.parentalConsent` on, a teen can read but every
# write is refused (ratelimit.write_limit → consent_block) until a parent/guardian confirms with a code sent to their email,
# or staff record offline verification. State lives in the server-only KV table (ns "guardian", key = user id), never in
# user.settings, because PUT /settings lets users write their own settings keys.
GC_CODE_TTL = 30 * 60_000
GC_MAX_TRIES = 5
GC_DAILY_SENDS = 5
GC_DAILY_FAILS = 10  # wrong codes per 24 h across all resends (resends reset per-code tries, not this)

GC_NS = "guardian"
def _gc_row(db: Session, uid: str, lock: bool = False): return db.get(M.KV, (GC_NS, uid), with_for_update=lock or None)
def _gc(u: M.User, db: Session | None = None) -> dict:
    own = db is None
    db = db or SessionLocal()
    try: r = _gc_row(db, u.id); return dict(r.value) if r else {}
    finally:
        if own: db.close()
def _gc_save(db: Session, u: M.User, g: dict):
    from .kvutil import kv_put
    kv_put(db, GC_NS, u.id, g)   # race-safe
def _gc_hash(uid: str, code: str) -> str:
    import hmac
    from .config import OTP_SECRET
    return hmac.new(OTP_SECRET, f"gc:{uid}:{code}".encode(), hashlib.sha256).hexdigest()

def _on_photo(p: M.Post) -> dict:
    from .layers import post_words
    w = post_words(p.canvas); return {"textOnPhoto": w} if w else {}

def is_teen(u: M.User) -> bool:
    from .adult import is_minor
    return is_minor(u)

def consent_block(db: Session, u: M.User):
    """Raise 403 when this account needs guardian consent before it may write. Cheap for adults (no DB work)."""
    if not is_teen(u) or u.role in STAFF_ROLES: return
    if _gc(u, db).get("status") == "granted": return
    from . import first_release as FR
    if not FR.on() and not ua(db, "safety.parentalConsent", u): return
    raise HTTPException(403, "A parent or guardian needs to approve this account first (Settings → Guardian consent).")

def studies_ok(db: Session, u: M.User) -> bool:
    """A parent's yes that this person under 18 may be on the list of a college or training place (institutions.py). Never on the strength of the yes for the account alone."""
    g = _gc(u, db); return g.get("status") != "revoked" and (g.get("studies") or {}).get("status") == "granted"

def gc_json(db: Session, u: M.User, g: dict | None = None) -> dict:
    from . import first_release as FR
    from .v2common import mask_email
    g = _gc(u, db) if g is None else g
    return {"teen": is_teen(u), "required": bool(is_teen(u) and (FR.on() or ua(db, "safety.parentalConsent", u))), "status": g.get("status", "none"),
            "guardianName": g.get("name"), "guardianEmail": mask_email(g["email"]) if g.get("email") else None, "relationship": g.get("relationship"),
            "requestedAt": g.get("requestedAt"), "grantedAt": g.get("grantedAt"), "method": g.get("method"), "studies": {k: (g.get("studies") or {}).get(k) for k in ("status", "guardianName", "grantedAt")}}

@router.get("/me/guardian-consent")
def my_guardian_consent(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return gc_json(db, u)

class GuardianIn(BaseModel):
    name: str = Field(min_length=2, max_length=80); email: str = Field(min_length=5, max_length=120, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    relationship: str = Field(default="parent", pattern=r"^(parent|guardian)$")
    purpose: str = Field(default="account", pattern=r"^(account|studies)$")      # studies: being on the list of a college or training place

@router.post("/me/guardian-consent")
def request_guardian_consent(b: GuardianIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Send a 6-digit code to the guardian's email. The teen types the code the guardian reads out / forwards."""
    import secrets
    from .config import DEMO_OTP
    if not is_teen(u): raise HTTPException(400, "Guardian consent is only for accounts under 18")
    from .kvutil import kv_lock; r = kv_lock(db, GC_NS, u.id); g = dict(r.value or {}); now = M.now_ms()   # row lock: parallel sends can't dodge the daily cap
    s = g if b.purpose == "account" else dict(g.get("studies") or {})      # the yes for studies stands beside the one for the account, with its own code
    if s.get("status") == "granted": raise HTTPException(400, "Already approved")
    if b.email.lower() == (u.email or "").lower(): raise HTTPException(400, "Use your parent's or guardian's own email")
    sends = [t for t in g.get("sends", []) if t > now - DAY]
    if len(sends) >= GC_DAILY_SENDS: raise HTTPException(429, "Too many codes today — try again tomorrow")
    code = f"{secrets.randbelow(10**6):06d}"
    s.update({"status": "requested", "name": b.name.strip(), "email": b.email.lower(), "relationship": b.relationship, "requestedAt": now,
              "codeHash": _gc_hash(u.id, code), "codeExp": now + GC_CODE_TTL, "tries": 0})
    if s is not g: g["studies"] = s
    g["sends"] = [*sends, now]      # one count a day for both
    _gc_save(db, u, g); audit(db, u.handle, "guardian.request", b.relationship + (" studies" if s is not g else "")); db.commit()
    from .routes_integrations import get_config
    from .providers import msg91
    cfg = get_config(db, "msg91")
    from .auth_otp import paid_send_ok
    if cfg and cfg.get("enabled") and not paid_send_ok():
        log.warning("sms skipped (non-prod): guardian code not sent through MSG91 (set SMS_ON_STAGING=1 to allow)"); cfg = None      # no paid send outside production
    if cfg and cfg.get("enabled"):
        res = msg91.send_email_otp(cfg, to=b.email.lower(), name=b.name, code=code)
        if not res["ok"]: log.warning("guardian code delivery failed: %s", res["message"])
    out = {**gc_json(db, u), "expiresIn": GC_CODE_TTL // 1000}
    if DEMO_OTP:
        from .demo_codes import shown; out["demoCode"] = shown(db, u, code)
    return out

class CodeIn(BaseModel): code: str = Field(pattern=r"^\d{6}$"); purpose: str = Field(default="account", pattern=r"^(account|studies)$")
class TakeBackIn(BaseModel): purpose: str = Field(default="studies", pattern=r"^(account|studies)$")
@router.post("/me/guardian-consent/take-back")
def take_back_consent(b: TakeBackIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The parent says no again, on the child's phone. No code: less is always allowed. Getting it back needs a new code to the parent."""
    if not is_teen(u): raise HTTPException(400, "Guardian consent is only for accounts under 18")
    from .kvutil import kv_lock; r = kv_lock(db, GC_NS, u.id); g = dict(r.value or {}); now = M.now_ms()
    g["studies"] = {"status": "revoked", "revokedAt": now}
    if b.purpose == "account": g.update({"status": "revoked", "revokedAt": now, "grantedAt": None, "codeHash": None, "codeExp": None})
    from .institutions import out_everywhere; out_everywhere(db, u.id)
    _gc_save(db, u, g); audit(db, u.handle, "guardian.take_back", b.purpose); db.commit(); return gc_json(db, u)
@router.post("/me/guardian-consent/verify")
def verify_guardian_consent(b: CodeIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    import hmac
    from .kvutil import kv_lock; r = kv_lock(db, GC_NS, u.id); g = dict(r.value or {}); now = M.now_ms()   # row lock: parallel guesses are serialised
    s = g if b.purpose == "account" else dict(g.get("studies") or {})
    if s.get("status") != "requested" or not s.get("codeHash"): raise HTTPException(400, "Ask for a code first")
    fails = [t for t in g.get("fails", []) if t > now - DAY]
    if len(fails) >= GC_DAILY_FAILS: raise HTTPException(429, "Too many wrong codes today — try again tomorrow")
    if now > s.get("codeExp", 0) or s.get("tries", 0) >= GC_MAX_TRIES: raise HTTPException(400, "This code expired — send a new one")
    if not hmac.compare_digest(s["codeHash"], _gc_hash(u.id, b.code)):
        s["tries"] = s.get("tries", 0) + 1
        if s is not g: g["studies"] = s
        g["fails"] = [*fails, now]; _gc_save(db, u, g); db.commit(); raise HTTPException(400, "Wrong code")
    s.update({"status": "granted", "grantedAt": now, "method": "email_code", "codeHash": None, "codeExp": None})
    if s is not g: s["guardianName"] = s.get("name"); g["studies"] = s
    _gc_save(db, u, g); audit(db, u.handle, "guardian.granted", "email_code" + (" studies" if s is not g else "")); db.commit()
    return gc_json(db, u)

PRIV = perm("privacy")
@router.get("/admin/guardian-consent")
def admin_guardian_list(status: str | None = None, a: M.User = Depends(PRIV), db: Session = Depends(get_db)):
    from sqlalchemy import case
    from .kvutil import kv_ms
    st = func.coalesce(M.KV.value["status"].as_string(), "none"); asked = st == "requested"; on = and_(M.KV.ns == GC_NS, M.KV.key == M.User.id)
    teens = lambda *cols: select(*cols).select_from(M.User).outerjoin(M.KV, on).where(M.User.profile["teen"].as_boolean() == True)      # noqa: E712, E731
    n = dict(db.execute(teens(st, func.count()).group_by(st)).all()); q = teens(M.User, M.KV.value)
    if status: q = q.where(st == status)
    rows = db.execute(q.order_by(case((asked, 0), else_=1), case((asked, kv_ms("requestedAt")), else_=-M.User.created_at), M.User.id).limit(200)).all()      # a code was sent and nobody answered: the longest wait first
    return {"items": [{"id": u.id, "handle": u.handle, "name": u.name, **gc_json(db, u, dict(v or {}))} for u, v in rows], "counts": {k: n.get(k, 0) for k in ("none", "requested", "granted", "revoked")}}

class GuardianAdminIn(BaseModel):
    action: str = Field(pattern=r"^(grant|revoke)$"); note: str = Field(min_length=3, max_length=300)  # e.g. how the guardian was verified
@router.post("/admin/users/{uid}/guardian-consent")
def admin_guardian_set(uid: str, b: GuardianAdminIn, a: M.User = Depends(PRIV), db: Session = Depends(get_db)):
    u = db.get(M.User, uid)
    if not u: raise HTTPException(404, "User not found")
    if not is_teen(u): raise HTTPException(400, "Not an under-18 account")
    g = _gc(u, db); now = M.now_ms()
    if b.action == "grant": g.update({"status": "granted", "grantedAt": now, "method": "staff", "codeHash": None})
    else: g.update({"status": "revoked", "revokedAt": now, "grantedAt": None})
    g["staffNote"] = b.note.strip()
    if b.action != "grant":
        g["studies"] = {"status": "revoked", "revokedAt": now}
        from .institutions import out_everywhere; out_everywhere(db, u.id)
    _gc_save(db, u, g); audit(db, a.handle, f"guardian.{b.action}", f"{u.handle} {b.note.strip()[:120]}")
    db.add(M.Notice(user_id=u.id, kind="system", title="Guardian consent " + ("approved" if b.action == "grant" else "withdrawn"),
                    body="Your account is fully unlocked." if b.action == "grant" else "Posting and messaging are paused until a parent or guardian approves again."))
    db.commit()
    if b.action != "grant": notify(u.id, "Guardian consent withdrawn", "Posting and messaging are paused until a parent or guardian approves again.", "GuardianConsent")
    return gc_json(db, u)

class NomineeIn(BaseModel):
    name: str = Field(min_length=2, max_length=80); relationship: str = Field(min_length=2, max_length=40)
    contact: str = Field(min_length=5, max_length=120)  # email or phone
@router.get("/me/nominee")
def get_nominee(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """DPDP s14: someone who can exercise your data rights if you die or can't act. Shown only to you and privacy staff."""
    return {"enabled": bool(ua(db, "privacy.nominee", u)), "nominee": st(u).get("nominee")}
@router.put("/me/nominee")
def set_nominee(b: NomineeIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not ua(db, "privacy.nominee", u): raise HTTPException(403, "Not enabled")
    from .private_account import fresh_settings; fresh_settings(db, u)
    s = st(u); s["nominee"] = {**b.model_dump(), "at": M.now_ms()}; u.settings = s
    audit(db, u.handle, "privacy.nominee_set", b.relationship); db.commit(); return {"enabled": True, "nominee": s["nominee"]}
@router.delete("/me/nominee")
def clear_nominee(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .private_account import fresh_settings; fresh_settings(db, u)
    s = st(u); had = s.pop("nominee", None); u.settings = s
    if had: audit(db, u.handle, "privacy.nominee_clear")
    db.commit(); return {"enabled": bool(ua(db, "privacy.nominee", u)), "nominee": None}
@router.get("/admin/users/{uid}/nominee")
def admin_nominee(uid: str, a: M.User = Depends(PRIV), db: Session = Depends(get_db)):
    u = db.get(M.User, uid)
    if not u: raise HTTPException(404, "User not found")
    audit(db, a.handle, "privacy.nominee_view", u.handle); db.commit()
    return {"handle": u.handle, "nominee": st(u).get("nominee")}
