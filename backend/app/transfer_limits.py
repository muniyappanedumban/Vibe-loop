"""Large file transfer limits (HGV2-16, vlq #167; owner decision 6): launch caps 1 GB per file for general accounts and
4 GB for verified professionals (verified professional profile or a seat in a verified organisation), admin-adjustable
within capacity. GB = 10^9 bytes (V2 spec). Storage quotas are reserved when an upload starts, so parallel uploads can't
overshoot them, and an upload is refused up front when the server disk couldn't hold it.

  limits.uploadMaxMB      general per-file cap (MB, decimal)          default 1000  (1 GB)
  limits.uploadMaxProMB   verified professional per-file cap (MB)     default 4000  (4 GB)
  limits.uploadMaxBytes   R96 (owner yes): admin maximum in bytes, 0 = OFF (default). Above 0 it replaces both MB caps and the
                          4 GB ceiling, for whoever the config layer sets it for (plan, role, Hush/Glow). Checked at start and at completion.
  limits.storageQuotaGB / limits.storageQuotaProGB   total stored + in-flight per account (GB)   defaults 20 / 100
"""
import shutil
from fastapi import HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from . import models as M

HARD_MAX = 4_000_000_000        # nothing above 4 GB until capacity/cost review (owner decision 6)
DISK_HEADROOM = 2_000_000_000
MB, GB = 1_000_000, 1_000_000_000


def verified_pro(db: Session, u: M.User) -> bool:
    v = db.get(M.KV, ("pro_verify", u.id))
    if v and (v.value or {}).get("status") == "verified": return True
    seat = db.get(M.KV, ("org_seat", u.id))
    return bool(seat and (seat.value or {}).get("active") and (seat.value or {}).get("verified"))

def caps(db: Session, u: M.User, mode: str | None = None) -> dict:
    """mode: "hush" | "glow" when the upload says where it is for (R96: an admin may set a different maximum per section)."""
    from .user_app import setting
    pro = verified_pro(db, u)
    big = int(setting(db, "limits.uploadMaxBytes", u, mode) or 0)
    file_cap = big if big > 0 else min(HARD_MAX, int(setting(db, "limits.uploadMaxProMB" if pro else "limits.uploadMaxMB", u)) * MB)
    quota = int(setting(db, "limits.storageQuotaProGB" if pro else "limits.storageQuotaGB", u)) * GB
    used = int(db.scalar(select(func.coalesce(func.sum(M.MediaFile.size), 0)).where(M.MediaFile.owner_id == u.id, M.MediaFile.scan_status != "blocked", __import__("app.wm_copy", fromlist=["own_files"]).own_files())) or 0)
    reserved = int(db.scalar(select(func.coalesce(func.sum(M.UploadSession.size), 0)).where(M.UploadSession.owner_id == u.id, M.UploadSession.done == False)) or 0)  # noqa: E712
    return {"tier": "verified_professional" if pro else "general", "fileCap": file_cap, "quota": quota, "used": used, "reserved": reserved,
            "available": max(0, quota - used - reserved)}

def upload_cap(db: Session, u: M.User, mode: str | None) -> int:
    """The file cap for an upload whose section isn't proved yet (vibeloop1, security): the client's word is only a claim, so without it
    the smaller of the Hush and Glow caps applies; with it, that section's cap — and the file is held to the section it is really used in
    when it is attached (fits_section). Without mode layers all three are the same number: nothing changes."""
    if mode in ("hush", "glow"): return caps(db, u, mode)["fileCap"]
    return min(caps(db, u, "hush")["fileCap"], caps(db, u, "glow")["fileCap"])


def fits_section(db: Session, u: M.User, mf, mode: str) -> None:
    """Where a file is really used (a Hush chat, a Glow post), it must fit that section's cap, whatever the upload claimed.
    Re-checked today: Hush chat attachments (routes_chat) and Glow post media (check_media_list, also scheduled posts). NOT re-checked:
    add-on boards, comments, Blinks, Cutroom, job applications, help tickets — there a file is held only to the cap it was uploaded under,
    which is why a mode: layer may carry comfort limits only, never a security ceiling (vibeloop5 LOW); the hard caps apply everywhere."""
    if mf is not None and mf.size and mf.size > caps(db, u, mode)["fileCap"]:
        raise HTTPException(413, f"This file is larger than {'Hush' if mode == 'hush' else 'Glow'} allows")


def check(db: Session, u: M.User, size: int, part_dir: str, mode: str | None = None) -> dict:
    """Raise 413/507 when this upload can't start; otherwise return the caps (call inside the transaction that reserves)."""
    c = {**caps(db, u, mode), "fileCap": upload_cap(db, u, mode)}
    if size > c["fileCap"]:
        from .user_app import setting
        pro_cap = min(HARD_MAX, int(setting(db, "limits.uploadMaxProMB", u) or 4000) * MB)   # R96: built from the key, not "4 GB"
        hint = "" if c["tier"] == "verified_professional" or c["fileCap"] > HARD_MAX else f" — verified professionals can send up to {pro_cap / GB:g} GB"
        raise HTTPException(413, f"Files must be {c['fileCap'] // MB:,} MB or smaller{hint}")
    if size > c["available"]: raise HTTPException(413, f"Not enough storage left ({c['available'] // MB:,} MB free of {c['quota'] // GB} GB) — delete old files first")
    try: free = shutil.disk_usage(part_dir).free
    except OSError: free = None
    if free is not None and size > HARD_MAX:   # R96 (vibeloop2 MED 2): bytes other open big uploads will still write, server-wide
        pending = int(db.scalar(select(func.coalesce(func.sum(M.UploadSession.size - M.UploadSession.received), 0)).where(M.UploadSession.done == False, M.UploadSession.size > HARD_MAX)) or 0)  # noqa: E712
        free -= pending
    if free is not None and free < size + DISK_HEADROOM: raise HTTPException(507, "The server is short of space for this file right now — try again later", headers={"Retry-After": "3600"})
    return c
