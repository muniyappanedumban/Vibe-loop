"""R113 (owner: encryption at enterprise grade): users' email and phone, encrypted at rest with a keyed blind index for exact lookups.

  users.email_enc / phone_enc   crypto_store ciphertext ("enc:", MultiFernet: the R97 re-encrypt job rotates them like every other value)
  users.email_bidx / phone_bidx HMAC-SHA256(PII_INDEX_KEY, normalised value), hex; indexed (phone_bidx unique like phone). Exact match only.

Every write of User.email / User.phone also writes the ciphertext and the index (an ORM before_flush hook: no writer can forget). Lookups go
through email_is() / phone_is(): with features.piiEncrypted OFF (default) they are today's plain-column match, exactly; ON, they match the
blind index, which is one indexed equality like today. The plain columns are never dropped by code (the owner decides; see
docs/ops/PII_DROP_PLAIN.md). Admin: GET/POST /admin/security/pii (owner only): coverage counts, and a batched, resumable backfill.
PII_INDEX_KEY is env only (prod required, distinct); it is never logged or returned."""
import hashlib, hmac, threading
from fastapi import APIRouter, Depends
from sqlalchemy import event, func, select, or_
from sqlalchemy.orm import Session
from . import models as M
from .db import SessionLocal, get_db

router = APIRouter(tags=["security"])
BATCH = 500
_state: dict = {"state": "idle"}
_lock = threading.Lock()


def norm_email(v) -> str: return str(v or "").strip().lower()
def norm_phone(v) -> str: return "".join(str(v or "").split())


def bidx(kind: str, v) -> str | None:
    """The blind index of a normalised value ('' or None → None). Domain-separated per kind."""
    n = norm_email(v) if kind == "email" else norm_phone(v)
    if not n: return None
    from .config import PII_INDEX_KEY
    return hmac.new(PII_INDEX_KEY.encode(), f"vl-pii:{kind}:{n}".encode(), hashlib.sha256).hexdigest()


def _enc(v) -> str | None:
    if not v: return None
    from .crypto_store import encrypt
    return encrypt(str(v))


VERIFIED = ("pii", "verified")   # written only by the owner's verify (coverage 0 missing); without it the switch does nothing (vibeloop2 MED)


def on(db: Session) -> bool:
    """Lookups use the blind index only when BOTH hold: features.piiEncrypted is on (read for the platform, i.e. the BASE layer: a country or
    zone layer setting it is ignored) AND the owner verified full coverage (POST /admin/security/pii/verify). So any staff turning the
    switch on early can't make people unfindable or let the per-email/phone caps pass on un-backfilled rows."""
    try:
        if db.get(M.KV, VERIFIED) is None: return False      # first the owner's verify: one keyed read, no config resolve (cheap on every login)
        from .config_resolver import BASE
        base = db.get(M.KV, ("config", "base"))           # the base layer itself, read directly: a sign-in never fills the shared config cache
        f = ((base.value if base and isinstance(base.value, dict) else {}).get("features") or {})
        return (f["piiEncrypted"] if "piiEncrypted" in f else BASE["features"].get("piiEncrypted")) is True
    except Exception: return False


def email_is(db: Session, v):
    """Condition for User rows with this email (exact, normalised)."""
    return M.User.email_bidx == bidx("email", v) if on(db) else M.User.email == norm_email(v)


def phone_is(db: Session, v):
    return M.User.phone_bidx == bidx("phone", v) if on(db) else M.User.phone == norm_phone(v)


def phones_in(db: Session, nums):
    """Condition for User rows with one of these (already normalised) phones."""
    return M.User.phone_bidx.in_([bidx("phone", n) for n in nums]) if on(db) else M.User.phone.in_(nums)


def admin_match(db: Session, a: M.User, q: str, like: str):
    """Staff search: handle/name by substring as today; email by substring while OFF, by exact address once ON (encrypted data can't be
    searched inside — R113, said in the Admin Academy)."""
    base = [M.User.handle.ilike(like), M.User.name.ilike(like)]
    from .staff_security import CONTACT, may_see
    if not may_see(db, a, *CONTACT): return or_(*base)      # or a masked address could be found letter by letter
    return or_(*base, M.User.email_bidx == bidx("email", q)) if on(db) else or_(*base, M.User.email.ilike(like))


def fill(u: M.User) -> None:
    u.email_enc, u.email_bidx = _enc(u.email), bidx("email", u.email)
    u.phone_enc, u.phone_bidx = _enc(u.phone), bidx("phone", u.phone)


@event.listens_for(Session, "before_flush")
def _dual_write(db: Session, ctx, instances) -> None:
    from sqlalchemy import inspect
    for u in [x for x in (*db.new, *db.dirty) if isinstance(x, M.User)]:
        a = inspect(u).attrs
        if u in db.new or a.email.history.has_changes() or a.phone.history.has_changes(): fill(u)


# ---------- coverage + backfill (owner only) ----------
def coverage(db: Session) -> dict:
    total = db.scalar(select(func.count()).select_from(M.User)) or 0
    e_need = db.scalar(select(func.count()).select_from(M.User).where(M.User.email != "", M.User.email.is_not(None), M.User.email_bidx.is_(None))) or 0
    p_need = db.scalar(select(func.count()).select_from(M.User).where(M.User.phone.is_not(None), M.User.phone != "", M.User.phone_bidx.is_(None))) or 0
    # Addresses that differ only in case/spaces share one index; before the switch a lookup found one of them, after it finds all.
    # Not a blocker by itself (signup already caps accounts per address), but the owner sees it before verifying.
    splits = db.scalar(select(func.count()).select_from(select(M.User.email_bidx).where(M.User.email_bidx.is_not(None))
                       .group_by(M.User.email_bidx).having(func.count(func.distinct(M.User.email)) > 1).subquery())) or 0
    return {"users": total, "emailMissing": e_need, "phoneMissing": p_need, "emailCaseSplits": splits, "lookupsUseIndex": on(db), "verified": db.get(M.KV, VERIFIED) is not None,
            "note": "the backfill job state is per server process; coverage counts are the truth"}


def backfill(stats: dict | None = None) -> dict:
    """Batched by id, each batch its own transaction, rows re-read FOR UPDATE; idempotent (only rows without an index), so a stopped run
    simply starts again."""
    stats = stats if stats is not None else {}
    stats.update({"rows": 0}); after = ""
    while True:
        with SessionLocal() as db:
            ids = list(db.scalars(select(M.User.id).where(M.User.id > after, or_(
                (M.User.email_bidx.is_(None)) & (M.User.email.is_not(None)) & (M.User.email != ""),
                (M.User.phone_bidx.is_(None)) & (M.User.phone.is_not(None)) & (M.User.phone != ""))).order_by(M.User.id).limit(BATCH)))
            if not ids: return stats
            for u in db.scalars(select(M.User).where(M.User.id.in_(ids)).with_for_update().execution_options(populate_existing=True)):
                fill(u); stats["rows"] += 1
            db.commit(); after = ids[-1]


def _run(who: str):
    try:
        s = backfill(_state)
        with SessionLocal() as db:
            from .security import audit
            audit(db, who, "security.pii_backfill", f"rows {s['rows']}"); db.commit()
        _state["state"] = "done"
    except Exception as e:
        _state.update({"state": "failed", "error": type(e).__name__})


from .routes_roles import owner_only  # noqa: E402


@router.get("/admin/security/pii")
def pii_status(a: M.User = Depends(owner_only), db: Session = Depends(get_db)):
    return {**coverage(db), "job": dict(_state)}


@router.post("/admin/security/pii")
def pii_backfill(wait: bool = False, a: M.User = Depends(owner_only), db: Session = Depends(get_db)):
    from .security import audit
    with _lock:
        if _state.get("state") == "running": return {"running": True, **_state}
        _state.clear(); _state["state"] = "running"
    audit(db, a.handle, "security.pii_backfill.start", "encrypt + index email/phone"); db.commit()
    if wait: _run(a.handle); return dict(_state)
    threading.Thread(target=_run, args=(a.handle,), daemon=True).start()
    return {"started": True}


from pydantic import BaseModel  # noqa: E402


class VerifyIn(BaseModel): on: bool


@router.post("/admin/security/pii/verify")
def pii_verify(b: VerifyIn, a: M.User = Depends(owner_only), db: Session = Depends(get_db)):
    """Owner only. on=true: allowed only when every email and phone is encrypted and indexed (coverage 0 missing); then the switch can take
    effect. on=false: lookups go back to the plain columns at once, whatever the switch says."""
    from fastapi import HTTPException
    from .security import audit
    if b.on:
        c = coverage(db)
        if c["emailMissing"] or c["phoneMissing"]: raise HTTPException(409, f"Not every row is encrypted yet ({c['emailMissing']} emails, {c['phoneMissing']} phones missing): run the backfill first")
        db.merge(M.KV(ns=VERIFIED[0], key=VERIFIED[1], value={"at": M.now_ms(), "by": a.handle}))
    else:
        r = db.get(M.KV, VERIFIED)
        if r: db.delete(r)
    audit(db, a.handle, "security.pii_verify", "on" if b.on else "off"); db.commit()
    return {**coverage(db), "verified": b.on}
