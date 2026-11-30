"""Read only: which shown pictures a stricter /media would close, per place (group B of .coord/MEDIA_PLAIN_LINKS_vibeloop3.md). For the owner before release; nothing is changed.
  python -m app.media_closing            counts only (no ids, no addresses)"""
import sys
from sqlalchemy import select
from . import models as M


def _closed(db, url) -> bool:
    if not isinstance(url, str) or not url.startswith("/media/"): return False
    f = db.get(M.MediaFile, url[7:].split("?")[0].split(".")[0]); return f is not None and not f.public


def counts(db) -> dict:
    from .media_publish import files_in
    out = {}
    def add(k, urls): out[k] = out.get(k, 0) + sum(1 for u in urls if _closed(db, u))
    for c in db.scalars(select(M.Conv).where(M.Conv.group == True)): add("group photos", [((c.state or {}).get("_g") or {}).get("photo")])  # noqa: E712
    for k in db.scalars(select(M.KV).where(M.KV.ns.in_(("config", "appcfg")))): add("settings and onboarding", files_in(k.value))
    for p in db.scalars(select(M.Page)): add("page covers", [p.cover_url])
    for p in db.scalars(select(M.Promo)): add("promos", [p.media_url])
    try:
        from .routes_channels import ChannelPost
        for p in db.scalars(select(ChannelPost).where(ChannelPost.deleted == False)): add("channel posts (signed for readers; listed only)", [p.media_url])  # noqa: E712
    except Exception: db.rollback()
    for mod, cls, cols in (("announce_rules", "AnnouncementRule", ("media",)), ("brands", "Brand", ("logo_url",)), ("models_sounds", "Sound", ("cover_url",)), ("promotions", "Promotion", ("media",)), ("routes_blueprint", "Layout", ("spec",))):
        try:
            T = getattr(__import__(f"app.{mod}", fromlist=[cls]), cls)
            for r in db.scalars(select(T)): add(f"{cls}.{cols[0]}", files_in(getattr(r, cols[0])))
        except Exception: db.rollback()
    return out


def main() -> int:
    from .db import SessionLocal
    with SessionLocal() as db:
        c = counts(db); db.rollback()
    for k, n in sorted(c.items()): print(f"{n:6d}  {k}")
    return 0

if __name__ == "__main__": sys.exit(main())
