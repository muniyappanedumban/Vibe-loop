"""How many times a gift from our team may be used (owner's module 52, 17 Dec): a number on one free access rule (access.AccessGrant), for what is used once at a time.
Only COUNTED features can have one: they are taken when a film is asked for (studio_jobs, studio_project), so a number is never promised that nothing counts.
Each person has the number for themselves, also under a rule for a group or a state. A plan or a purchase that has the feature goes first and uses nothing up; a film that
could not be made, or was stopped, gives its use back. Used up = the rule says nothing about this person any more, and their plan decides as before.
KV "access_caps"/grant id = {max}; KV "access_uses"/person = {grant id: how many}. No rule has a number: nothing changes."""
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M

CAPS, USES = "access_caps", "access_uses"
COUNTED = {"hd_export": "a film in HD", "uhd_export": "a film in 4K", "watermark_free": "a film without our mark"}
MOST = 1000


def caps(db: Session, ids: list[str]) -> dict[str, int]:
    return {k: int(v["max"]) for k, v in db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == CAPS, M.KV.key.in_(ids)))} if ids else {}


def used(db: Session, uid: str) -> dict[str, int]:
    return dict(db.scalar(select(M.KV.value).where(M.KV.ns == USES, M.KV.key == uid)) or {})


def left_only(db: Session, uid: str, feature: str, rows: list) -> list:
    """Without the rules this person has used up. A refusal never runs out."""
    if feature not in COUNTED or not (c := caps(db, [r.id for r in rows if r.model == "free"])): return rows
    n = used(db, uid); return [r for r in rows if r.id not in c or n.get(r.id, 0) < c[r.id]]


def left(db: Session, uid: str, gid: str) -> int | None:
    c = caps(db, [gid]).get(gid); return None if c is None else max(0, c - used(db, uid).get(gid, 0))


def _rule(db: Session, u: M.User, key: str):
    """The free rule that gives it now, as entitlements.has() finds it."""
    from .access import ruling
    r = ruling(db, u, key) or ruling(db, u, key, "hush"); return r if r and r.model == "free" else None


def _take(db: Session, u: M.User, options: tuple[str, ...]) -> str | None:
    """One use of the first rule that gives one of these. Nothing when a plan has one of them, or the rule has no number."""
    from .entitlements import has
    if any(has(db, u, k, rules=False) and has(db, u, k) for k in options): return None
    g = next((r for k in options if has(db, u, k) and (r := _rule(db, u, k))), None)
    c = caps(db, [g.id]).get(g.id) if g else None
    if c is None: return None
    from .kvutil import kv_lock
    row = kv_lock(db, USES, u.id); n = int((row.value or {}).get(g.id, 0))
    if n >= c: raise HTTPException(402, "You have used this gift as often as it was given. Nothing was made.")      # two films asked for at the same moment
    row.value = {**(row.value or {}), g.id: n + 1}; return g.id


def for_film(db: Session, u: M.User, quality: str | None, clean: bool) -> list[str]:
    """Asked once for a request, after export_allowed and watermark_for said yes and before the job is written. The answer is kept in the job ("uses")."""
    from .config_resolver import resolve
    from .entitlements import EXPORTS
    from .realtime import feature
    if not feature(db, u, "access_v2"): return []
    x = {**EXPORTS, **(resolve(db, u).get("exports") or {})}; out = []
    if quality in ("2k", "4k") and x["uhdPaid"]: out.append(_take(db, u, ("uhd_export",)))
    if quality == "1080p" and x["hdPaid"]: out.append(_take(db, u, ("hd_export", "uhd_export")))
    if clean: out.append(_take(db, u, ("watermark_free",)))
    return [g for g in out if g]


def settle(db: Session, row) -> None:
    """A job that ended without a film gives its uses back, once: the list goes from the job with it. Parts of one split share one use, kept by the first."""
    v = row.value
    if not v.get("uses") or v.get("status") not in ("failed", "cancelled"): return
    from .kvutil import kv_lock
    r = kv_lock(db, USES, v["owner"]); n = dict(r.value or {})
    for g in v["uses"]: n[g] = max(0, int(n.get(g, 0)) - 1)
    r.value = n; row.value = {k: x for k, x in v.items() if k != "uses"}
