"""Signed links to files that aren't published, for an answer that has ALREADY checked who reads it. Nothing here asks who the reader is.
A link opens the file for whoever has it until it ends (routes_media.signed_attachment: up to two windows of MEDIA_LINK_TTL_SEC), so it is never stored: stored is the plain link."""
from sqlalchemy.orm import Session
from . import models as M


def _file(db: Session, url) -> M.MediaFile | None:
    from .routes_media import NAME_RE
    mt = NAME_RE.match(url[7:]) if isinstance(url, str) and url.startswith("/media/") else None
    return db.get(M.MediaFile, mt.group(1)) if mt else None


def link(db: Session, url, *owners: str | None, staff: bool = False):
    """The link to show. Signed only for a file of one of `owners` (the person who put it there), or of a staff member with staff=True. Anything else comes back as it is, so a stored
    address of somebody else's file opens nothing. A public file needs no signature; view-once files never get one here."""
    f = _file(db, url)
    if f is None or f.public or f.view_once: return url
    if f.owner_id not in owners:
        from .perms import STAFF_ROLES
        o = db.get(M.User, f.owner_id) if staff else None
        if o is None or o.role not in STAFF_ROLES: return url
    from .routes_media import signed_attachment
    return signed_attachment({"url": url})["url"]


def links(db: Session, urls, *owners: str | None, staff: bool = False) -> list:
    return [link(db, x, *owners, staff=staff) for x in urls] if isinstance(urls, list) else []
