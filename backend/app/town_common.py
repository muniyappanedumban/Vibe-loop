"""Shared checks for the Town (Hood) page extras: town_board, town_polls, town_media, town_files.
Each extra has its own switch; every endpoint answers 403 while it is off. Membership, Hood bans and blocks are checked here, on the server."""
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M

STAFF = ("owner", "admin")                 # post, edit, pin, remove, Town settings
MODS = ("owner", "admin", "moderator")     # remove what others posted


def on(db: Session, u: M.User, flag: str, what: str) -> None:
    from .realtime import feature
    if not feature(db, u, flag): raise HTTPException(403, f"{what} is turned off")


def member(db: Session, tid: str, u: M.User) -> tuple[M.Town, M.TownMember]:
    """The Town and my membership; 403 for anyone who isn't a member (a banned person is never one), 404 for a Town I can't see."""
    from .routes_chat import get_town
    t, mem = get_town(db, tid, u)
    if not mem or db.get(M.TownBan, (t.id, u.id)): raise HTTPException(403, "Join the Hood first")
    return t, mem


def staff(db: Session, tid: str, u: M.User, roles: tuple = STAFF) -> tuple[M.Town, M.TownMember]:
    t, mem = member(db, tid, u)
    if mem.role not in roles: raise HTTPException(403, "Only the Hood's owner and admins can do this")
    return t, mem


def hidden_from(db: Session, u: M.User, mem: M.TownMember, ids) -> set[str]:
    """Of `ids`, the people in a block with me (either way). Who keeps order sees everything, as in the channels (routes_chat.channel_messages)."""
    if mem.role in MODS: return set()
    from .v2common import blocked_with
    from .leaving import gone_for
    ids = {i for i in ids if i}
    people = {p.id: p for p in db.scalars(select(M.User).where(M.User.id.in_(ids)))} if ids else {}
    return blocked_with(db, u.id, ids) | {i for i in ids if gone_for(u, people.get(i))}     # and who is leaving, left or suspended (leaving.gone_for)


def limit(db: Session, u: M.User, path: str, default: int, lo: int, hi: int) -> int:
    from .user_app import setting
    return max(lo, min(hi, int(setting(db, path, u) or default)))


def cfg(db: Session, ns: str, tid: str, defaults: dict) -> dict:
    r = db.get(M.KV, (ns, tid)); v = r.value if r and isinstance(r.value, dict) else {}
    return {**defaults, **{k: v[k] for k in defaults if k in v}}


def own_file(db: Session, u: M.User, url: str) -> M.MediaFile:
    """My own uploaded file (as a chat attachment: never someone else's, never an encrypted one, never one held or blocked by the safety check)."""
    if not str(url).startswith("/media/"): raise HTTPException(400, "Upload the file first")
    mf = db.get(M.MediaFile, str(url).split("/")[-1].split("?")[0].split(".")[0])
    if not mf or mf.owner_id != u.id: raise HTTPException(400, "Upload the file first")
    if mf.kind == "sealed" or mf.view_once: raise HTTPException(400, "This file can't be shared here")
    if mf.scan_status == "blocked": raise HTTPException(400, "This file can't be shared")
    return mf


def visible_file(db: Session, url: str) -> M.MediaFile | None:
    """The file still there and not blocked by moderation (pending: only once it is cleared)."""
    mf = db.get(M.MediaFile, str(url).split("/")[-1].split("?")[0].split(".")[0])
    return mf if mf and mf.scan_status == "clean" else None


def signed(url: str, **extra) -> dict | None:
    from .routes_media import signed_attachment
    return signed_attachment({"url": url.split("?")[0], **extra})
