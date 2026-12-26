"""Backups in a second place (ENT-10): the admin's side. The copying itself is scripts/ops/second-copy.sh, run by the backup job on the server.
  GET /admin/vitals/second-copy   ops.read: on, days, the place, the last copy and the last test of bringing one back
  GET, PUT /admin/vitals/backup-keys   backupKeyCheck, OFF: the owner says, with the day, that each key is kept outside the server too. Never the key itself
  PUT /admin/vitals/second-copy   the owner only {on, days, place, region, mostGb, price, reason}: it may cost money at the place. OFF at the start; switching off keeps the copies that are there
The place can be typed here (owner 16 Dec: everything under admin control); BACKUP_SECOND_URI on the server comes first. The key that locks a copy is set on the server only: a copy must not be
openable by whoever reads the database. mostGb: no copy is sent that would take the place above it. price: what the place asks, typed by staff; the monthly cost is worked out from it and is only "about". Copies go after at most 45 days: after_restore knows who was erased for 60."""
import os, time
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M, shop_opening
from .db import get_db
from .perms import perm
from .security import audit

router = APIRouter(tags=["vitals"])
NS, KEY, DAYS = "ops", "secondCopy", 35


def _kv(db: Session, key: str) -> dict:
    r = db.get(M.KV, (NS, key)); return dict(r.value) if r and isinstance(r.value, dict) else {}

def _seen(v: dict, unit: int) -> dict | None:
    return {"ok": v.get("ok") is True, "at": v["at"], "age": round((time.time() - v["at"]) / unit, 1), **{k: v.get(k) for k in ("name", "bytes", "users", "error", "place", "kind")}} if v.get("at") else None

def state(db: Session) -> dict:
    """problem: what is wrong, in words; None while it is off or fine."""
    s = _kv(db, KEY); on = s.get("on") is True; c, d = _seen(_kv(db, "secondState"), 3600), _seen(_kv(db, "secondDrill"), 86400); p = None
    if on:
        if not c: p = "no copy has arrived in the second place yet" if time.time() - (s.get("at") or 0) / 1000 > 26 * 3600 else None
        elif not c["ok"]: p = f"the second copy failed: {c['error'] or 'no reason given'}"
        elif c["age"] >= 26: p = "the newest second copy is older than 26 hours"
        elif d and not d["ok"]: p = f"bringing back the second copy failed: {d['error'] or 'no reason given'}"
        elif d and d["age"] > 35: p = "bringing back the second copy wasn't tried for over 35 days"
    return {"on": on, "days": s.get("days") or DAYS, "last": c, "drill": d, "problem": p, "by": s.get("by"), "at": s.get("at"), **_place(s), **_cost(s, c)}

def _place(s: dict) -> dict:
    fixed = os.environ.get("BACKUP_SECOND_SET", "").strip() == "1"; return {"placeFixed": fixed, "place": "" if fixed else s.get("place") or "", "region": s.get("region") or "", "mostGb": s.get("mostGb"), "price": s.get("price")}
def _cost(s: dict, last: dict | None) -> dict:
    """Rupees a month: one copy a day for the days they are kept, at the size of the last one; and the most it can be."""
    p, most = s.get("price"), s.get("mostGb"); gb = (last or {}).get("bytes"); need = gb * (s.get("days") or DAYS) / 1e9 if gb else None
    return {"needGb": round(need, 2) if need is not None else None, "monthly": round((min(need, most) if most else need) * p, 2) if need is not None and p is not None else None, "monthlyMost": round(most * p, 2) if most and p is not None else None}


def ready(db: Session) -> tuple[bool, str]:
    """The line "backups" of Before we go live."""
    s = state(db); c = s["last"]
    if not s["on"] or not c or s["problem"]: return False, s["problem"] or ("Waiting for the first copy" if s["on"] else "The second copy is off")
    return True, f"Last good copy {round(c["age"])} hours ago"
if "backups" in shop_opening.LINES: shop_opening.done("backups", ready)

@router.get("/admin/vitals/second-copy")
def read(a: M.User = Depends(perm("ops.read")), db: Session = Depends(get_db)): return state(db)

class In(BaseModel):
    """What is left out stays as it was; "" takes the place away, 0 the limit."""
    place: str | None = Field(None, max_length=200, pattern=r"^(s3://[a-z0-9][a-z0-9.-]{1,61}[a-z0-9](/[A-Za-z0-9_-]{1,60}){0,4}|(/[A-Za-z0-9_-]{1,60}){2,6})?$"); region: str | None = Field(None, pattern=r"^([a-z]{2}-[a-z]{4,9}-\d)?$"); mostGb: int | None = Field(None, ge=0, le=10_000); price: float | None = Field(None, ge=0, le=1000, allow_inf_nan=False)
    on: bool; days: int = Field(default=DAYS, ge=7, le=45); reason: str = Field(min_length=5, max_length=300)

@router.put("/admin/vitals/second-copy")
def write(b: In, a: M.User = Depends(perm("ops.write")), db: Session = Depends(get_db)):
    if a.role != "owner": raise HTTPException(403, "Only the owner can change this")
    from .kvutil import kv_lock
    r = kv_lock(db, NS, KEY, {}); old = dict(r.value or {}); now = M.now_ms()
    if b.place and os.environ.get("BACKUP_SECOND_SET", "").strip() == "1": raise HTTPException(409, "The place is set on the server itself, so it can't be changed here")
    if b.place and b.place.startswith("s3://") and b.place[5:].split("/")[0] == os.environ.get("BACKUP_BUCKET", "").strip(): raise HTTPException(422, "This is the place of the first backup. Choose another one")
    new = {k: v for k in ("place", "region", "mostGb", "price") if (v := getattr(b, k)) is not None}
    r.value = {**{k: old[k] for k in ("place", "region", "mostGb", "price") if k in old}, **new, "on": b.on, "days": b.days, "by": a.handle, "at": old.get("at") if b.on and old.get("on") is True else now}
    audit(db, a.handle, "ops.second_copy", f"{'on' if b.on else 'off'}, {b.days} days{''.join(f", {k} {v or 'none'}" for k, v in new.items() if v != old.get(k))} · {b.reason.strip()}"); db.commit(); return state(db)


# ---------------------------------------------------------------- where the keys are kept (27 Dec, vibeloop7)
from .feature_registry import META      # noqa: E402
from .config_resolver import BASE      # noqa: E402
from .realtime import feature      # noqa: E402
BASE["features"].setdefault("backupKeyCheck", False); META["backupKeyCheck"] = ("admin", "vibeloop7", "normal", [])
KEPT, AGAIN = "keysKept", 180      # the owner looks again after this many days
KEY_KINDS = {"data": "The key that opens locked data in the database", "server": "The settings file of the server", "copy": "The key that opens the backups in the second place"}

def kept(db: Session) -> dict:
    """What the owner said, with its day. Never a key, a place or a free text: nobody can type a key here by mistake."""
    v = _kv(db, KEPT).get("seen") or {}; now = M.now_ms(); out = []
    for k, name in KEY_KINDS.items():
        x = v.get(k) or {}; days = (now - x["at"]) // 86_400_000 if x.get("at") else None
        out.append({"key": k, "name": name, "at": x.get("at"), "by": x.get("by"), "due": days is None or days >= AGAIN})
    return {"items": out, "againDays": AGAIN}

@router.get("/admin/vitals/backup-keys")
def keys_kept(a: M.User = Depends(perm("ops.read")), db: Session = Depends(get_db)):
    if feature(db, a, "backupKeyCheck") is not True: raise HTTPException(404, "Not found")
    return kept(db)

class KeptIn(BaseModel):
    key: str = Field(pattern="^(data|server|copy)$"); kept: bool

@router.put("/admin/vitals/backup-keys")
def say_kept(b: KeptIn, a: M.User = Depends(perm("ops.write")), db: Session = Depends(get_db)):
    if feature(db, a, "backupKeyCheck") is not True: raise HTTPException(404, "Not found")
    if a.role != "owner": raise HTTPException(403, "Only the owner can say this")
    from .kvutil import kv_lock
    r = kv_lock(db, NS, KEPT, {}); seen = dict((r.value or {}).get("seen") or {})
    if b.kept: seen[b.key] = {"at": M.now_ms(), "by": a.handle}
    else: seen.pop(b.key, None)
    r.value = {"seen": seen}; audit(db, a.handle, "ops.backup_keys", f"{b.key}: {'kept outside the server' if b.kept else 'taken back'}"); db.commit(); return kept(db)
