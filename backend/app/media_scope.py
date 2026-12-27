"""Media piece two (.coord/MEDIA_PIECE_TWO_DESIGN_vibeloop3.md): who a PUBLISHED file is for.

A file's scope comes from where it is used live (media_uses), the widest use counting:
  everyone  used in something everybody may see (a public post of a public account, a Blink for everybody, an avatar or cover)
  audience  only in something narrower (Inner Circle, a private account, close friends, chosen people), or nowhere live any more but once published
  none      never published (piece one)
NULL counts as audience until computed. Narrowing is written in the SAME transaction as the content (before_flush), never later; widening may be late (repair).
`audience` files open only by a viewer-bound link (viewer_link), and serve() asks the content's own rule for that viewer at every opening (may_view)."""
import hashlib, hmac, time
from sqlalchemy import delete, event, inspect, select
from sqlalchemy.orm import Session
from . import models as M
from .db import among

VIEW_TTL_SEC = 300      # a viewer link: one window of 5 minutes
EVERYONE, AUDIENCE, NONE = "everyone", "audience", "none"



def _mk() -> bytes:
    """The media-link key, read at call time (R23 LOW-1: never JWT_SECRET)."""
    from . import config as _c
    return _c.MEDIA_LINK_KEY.encode()

def _mid(url) -> str | None:
    if not isinstance(url, str) or not url.startswith("/media/"): return None
    return url[7:].split("?")[0].split(".")[0] or None


def post_urls(p: M.Post) -> set[str]:
    """Every file a post shows: its pictures and videos and, since 26 Dec, the cover picture of each video (it is a frame of that video, so it opens for the same people)."""
    items = [x for x in (p.media or []) if isinstance(x, dict)]; edit = p.edit if isinstance(p.edit, dict) else {}
    return {u for u in [p.media_url, edit.get("poster"), *(x.get(k) for x in items for k in ("url", "poster"))] if isinstance(u, str) and u}


def _post_files(p: M.Post) -> set[str]: return {m for m in map(_mid, post_urls(p)) if m}


def _owner_open(u: M.User | None) -> bool:
    """May everybody see this person's things at all? Not when private, suspended, erased or leaving."""
    from .private_account import is_private
    s = (u.settings or {}) if u else {}
    return u is not None and not is_private(u) and not u.suspended and not s.get("deletedAt") and not s.get("deleteAt")


def _post_audience(db: Session, p: M.Post) -> str | None:
    """None: not live (hidden, scheduled). "quiet" is "Only me" in the app (vibeloop1): its author only, so audience, and may_view lets nobody else in."""
    if p.hidden or p.publish_at is not None: return None
    if p.audience in ("circle", "quiet", "members", "chosen", "trial"): return AUDIENCE      # R105: members-only files open by viewer link, asked per viewer
    return EVERYONE if _owner_open(db.get(M.User, p.author_id)) else AUDIENCE


def _ended(s: M.Spark | None) -> bool: return s is None or (s.expires_at or (s.at or 0) + 86_400_000) <= M.now_ms()


def _spark_audience(db: Session, s: M.Spark) -> str | None:
    if _ended(s): return None      # an ended Blink isn't live (highlights: the owner's own answer)
    if s.close or getattr(s, "include_ids", None) is not None or getattr(s, "hide_from", None) is not None: return AUDIENCE
    return EVERYONE if _owner_open(db.get(M.User, s.author_id)) else AUDIENCE


def _set_uses(db: Session, place: str, ref: str, owner: str, files: set[str], aud: str | None) -> set[str]:
    """Replaces this place's rows. Returns every file whose scope may have changed."""
    old = set(db.scalars(select(M.MediaUse.media_id).where(M.MediaUse.place == place, M.MediaUse.ref_id == ref)))
    db.execute(delete(M.MediaUse).where(M.MediaUse.place == place, M.MediaUse.ref_id == ref).execution_options(synchronize_session=False))
    if aud:
        for f in files: db.add(M.MediaUse(media_id=f, place=place, ref_id=ref, audience=aud, owner_id=owner))
    return old | files


def _places():
    """Every other kind that shows a published file. NOT decided by piece two: a file used in any of them keeps today's rule (open), whatever its posts say."""
    import importlib
    out = [(M.User, ("avatar_social", "avatar_chat", "cover")), (M.Product, ("media_url",)), (M.Page, ("cover_url",)), (M.Promo, ("media_url",))]
    for mod, cls, cols in (("models_sounds", "Sound", ("url", "cover_url")), ("brands", "Brand", ("logo_url",)), ("announce_rules", "AnnouncementRule", ("media",)),
                           ("routes_channels", "ChannelPost", ("media_url",)), ("addons.routes_addons_b2", "ChallengeEntry", ("media_url",)),
                           ("addons.routes_addons_b4", "B4PhotoEntry", ("media_url",)), ("addons.routes_addons_b5", "MoodPin", ("media_url",)),
                           ("addons.routes_addons_b11", "B11BucketItem", ("photo_url",)), ("addons.routes_addons_b12", "B12Fit", ("media_url",)),
                           ("addons.routes_addons_b12", "B12Pet", ("media_url",)), ("addons.routes_addons_b12", "B12Doodle", ("media_url",))):
        try: out.append((getattr(importlib.import_module(f"app.{mod}"), cls), cols))
        except Exception: pass
    return out


def _used_elsewhere(db: Session, mid: str) -> bool:
    from sqlalchemy import or_
    like = f"/media/{mid}.%"
    from sqlalchemy import String, cast
    if db.scalar(select(M.User.id).where(cast(M.User.profile, String).like(f'%"profile_video": "/media/{mid}.%')).limit(1)) is not None: return True      # profile video (JSON)
    if db.scalar(select(M.Capsule.id).where(M.Capsule.media_url.like(like)).limit(1)) is not None: return True      # capsules
    jl = f"%/media/{mid}.%"
    if db.scalar(select(M.KV.key).where(M.KV.ns.in_(("config", "appcfg")), cast(M.KV.value, String).like(jl)).limit(1)) is not None: return True      # staff settings, onboarding art
    for mod, cls, col, pat in (("routes_blueprint", "Layout", "spec", jl), ("routes_ad_creatives", "AdCreative", "media", f'%"mediaId": "{mid}"%')):      # layouts; ad creatives (by id)
        try:
            import importlib
            T = getattr(importlib.import_module(f"app.{mod}"), cls)
            if db.scalar(select(T.id).where(cast(getattr(T, col), String).like(pat)).limit(1)) is not None: return True
        except Exception: db.rollback()
    for T, cols in _places():
        if db.scalar(select(getattr(T, cols[0]).label("x")).where(or_(*(getattr(T, c).like(like) for c in cols if hasattr(T, c)))).limit(1)) is not None: return True
    return False


def recompute(db: Session, mids) -> None:
    """The widest live post/Blink use; an avatar or cover counts as everyone. Only files that have, or had, a post or Blink use get a scope: everything else keeps
    piece one's rule (public = open) with scope NULL. A file whose last post or Blink went keeps AUDIENCE (it was in something that is gone)."""
    for mid in set(mids):
        f = db.get(M.MediaFile, mid)
        if f is None or not f.public: continue
        auds = set(db.scalars(select(M.MediaUse.audience).where(M.MediaUse.media_id == mid)))
        auds |= {o.audience for o in db.new if isinstance(o, M.MediaUse) and o.media_id == mid}      # rows added in this flush (before_flush) aren't in the database yet
        f.scope = EVERYONE if EVERYONE in auds or _used_elsewhere(db, mid) else AUDIENCE


POST_KEYS = ("audience", "hidden", "publish_at", "media", "media_url", "edit", "author_id")      # never a counter: views, shares, comments don't rewrite rows
SPARK_KEYS = ("close", "include_ids", "hide_from", "media_url", "expires_at", "author_id")
def _changed(o, keys) -> bool:
    st = inspect(o).attrs; return any(k in st and st[k].history.has_changes() for k in keys)


@event.listens_for(Session, "before_flush")
def _narrow_now(db: Session, ctx, instances) -> None:
    """Every write that can narrow, in the same transaction: a post's audience, hidden, schedule or deletion; a Blink's choice; a person's privacy, suspension or erasure."""
    if db.info.get("vl_scope_busy"): return
    db.info["vl_scope_busy"] = True
    try:
        touched: set[str] = set()
        for o in [*db.new, *db.dirty, *db.deleted]:
            if isinstance(o, M.Post) and o.id and (o in db.new or o in db.deleted or _changed(o, POST_KEYS)):
                touched |= _set_uses(db, "post", o.id, o.author_id, _post_files(o), None if o in db.deleted else _post_audience(db, o))
            elif isinstance(o, M.Spark) and o.id and (o in db.new or o in db.deleted or _changed(o, SPARK_KEYS)):
                touched |= _set_uses(db, "spark", o.id, o.author_id, {m for m in [_mid(o.media_url)] if m}, None if o in db.deleted else _spark_audience(db, o))
            elif isinstance(o, M.User) and o.id and o in db.dirty and _openness_changed(o):
                    rows = db.execute(select(M.MediaUse.media_id).where(M.MediaUse.owner_id == o.id)).scalars().all()
                    if rows and not _owner_open(o):      # ONE statement for all of them
                        db.execute(M.MediaUse.__table__.update().where(M.MediaUse.owner_id == o.id, M.MediaUse.place.in_(("post", "spark"))).values(audience=AUDIENCE))
                    touched |= set(rows)
        if touched: recompute(db, touched)
    finally: db.info.pop("vl_scope_busy", None)


# ---------- viewer-bound links ----------
def _sig(name: str, viewer: str, exp: int) -> str:
    return hmac.new(_mk(), f"view:{name}:{viewer}:{exp}".encode(), hashlib.sha256).hexdigest()[:32]


def held(db: Session, urls) -> list:
    """Before a list asks viewer_links() for each of its files: the files and their owners in two queries. Keep the answer in a name until the list
    is made, because SQLAlchemy forgets rows nobody holds."""
    ids = {m for m in map(_mid, urls) if m}
    fs = list(db.scalars(select(M.MediaFile).where(M.MediaFile.id.in_(ids)))) if ids else []
    return [*fs, *db.scalars(select(M.User).where(M.User.id.in_({f.owner_id for f in fs})))] if fs else []


def viewer_links(db: Session, url, viewer_id: str | None):
    """For an answer that has just shown the content to this viewer. `everyone` and unpublished files come back as they are."""
    mid = _mid(url)
    if not mid or not viewer_id: return url
    f = db.get(M.MediaFile, mid)
    if f is None or not f.public or (f.scope == EVERYONE and _owner_open(db.get(M.User, f.owner_id))): return url
    name = url[7:].split("?")[0]; now = int(time.time()); exp = (now // VIEW_TTL_SEC + 1) * VIEW_TTL_SEC      # the same link within a window (a phone's cache keeps it)
    if exp - now < VIEW_TTL_SEC // 4: exp += VIEW_TTL_SEC      # at least a quarter window, at most 1.25
    return f"/media/{name}?v={viewer_id}&exp={exp}&vsig={_sig(name, viewer_id, exp)}"


def views(db: Session, urls, viewer_id: str | None) -> dict:
    """The `view` map of an answer: {address: this viewer's link}, only for the files that need one."""
    return {u: x for u in urls if isinstance(u, str) and (x := viewer_links(db, u, viewer_id)) != u}


def signed_viewer(name: str, viewer: str | None, exp: int | None, vsig: str | None) -> str | None:
    if not (viewer and exp and vsig and exp >= time.time()): return None
    return viewer if hmac.compare_digest(vsig.encode("utf-8", "replace"), _sig(name, viewer, exp).encode()) else None


def _openness_changed(o: M.User) -> bool:
    """Only when privacy, suspension or a deletion date really changed (settings are written often)."""
    st = inspect(o).attrs
    def was_now(a):
        h = st[a].history if a in st else None
        return (h.deleted[0] if h and h.deleted else getattr(o, a), getattr(o, a)) if h and h.has_changes() else None
    from .private_account import is_private
    if (x := was_now("suspended")) and bool(x[0]) != bool(x[1]): return True
    for a in ("profile", "social"):
        if (x := was_now(a)):
            from types import SimpleNamespace   # the earlier values, to ask is_private of; never a row (new_accounts: accounts are made in one place)
            old = SimpleNamespace(profile=x[0] if a == "profile" else o.profile, social=x[0] if a == "social" else o.social)
            if is_private(old) != is_private(o): return True
    if (x := was_now("settings")):
        k = lambda s: ((s or {}).get("deletedAt"), (s or {}).get("deleteAt"))
        if k(x[0]) != k(x[1]): return True
    return False


def _on_business_page(db: Session, f: M.MediaFile) -> bool:
    """A business's logo and cover are for everybody, also when whoever uploaded them has a private account."""
    u = db.get(M.User, f.owner_id); s = (u.settings or {}) if u else {}
    if u is None or u.suspended or s.get("deletedAt") or s.get("deleteAt"): return False
    refs = db.scalars(select(M.MediaUse.ref_id).where(M.MediaUse.media_id == f.id, M.MediaUse.place == "biz_prof").limit(5)).all()
    return any(((r := db.get(M.KV, ("biz_prof", oid))) is not None and (r.value or {}).get("live")) for oid in refs)


def is_open(db: Session, f: M.MediaFile) -> bool:
    """May anybody open this public file? Piece one's rule for files never used in a post or Blink (scope NULL, no uses). Else only when its scope is everyone AND
    its owner is still open (a stale scope never widens). Old posts and Blinks get their uses from backfill (python -m app.media_scope), run before release."""
    if f.scope is None:
        if db.scalar(select(M.MediaUse.media_id).where(M.MediaUse.media_id == f.id).limit(1)) is None: return True
        recompute(db, [f.id]); db.flush()
    if f.scope == EVERYONE and _on_business_page(db, f): return True
    if f.scope != EVERYONE or not _owner_open(db.get(M.User, f.owner_id)): return False
    uses = db.execute(select(M.MediaUse.place, M.MediaUse.ref_id).where(M.MediaUse.media_id == f.id, M.MediaUse.audience == EVERYONE).limit(50)).all()
    if uses and all(p == "spark" for p, _ in uses) and all(_ended(db.get(M.Spark, r)) for _, r in uses) and not _used_elsewhere(db, f.id): return False      # its Blinks ended
    return True


def may_view(db: Session, f: M.MediaFile, viewer_id: str) -> bool:
    """The content's own rule, for this viewer, now: at least one live use they may see. The owner always."""
    if viewer_id == f.owner_id: return True
    me = db.get(M.User, viewer_id)
    if me is None or me.suspended or (me.settings or {}).get("deletedAt"): return False
    from .routes_feed import can_see
    if f.owner_id in __import__("app.leaving", fromlist=["Blocked"]).Blocked(db, me.id): return False
    for place, ref in db.execute(select(M.MediaUse.place, M.MediaUse.ref_id).where(M.MediaUse.media_id == f.id).limit(50)):      # a file reused in many places: the first 50 decide
        if place == "post":
            p = db.get(M.Post, ref)
            if p is not None and not p.hidden and p.publish_at is None and p.audience != "quiet" and can_see(db, p, me): return True
        elif place == "voice_caption":      # vl4tab-ai: the post's own rule
            p = db.get(M.Post, ref)
            if p is not None and not p.hidden and p.publish_at is None and p.audience != "quiet" and can_see(db, p, me): return True
        elif place == "shop_proof":         # a photo of one order: its buyer, its store, its driver
            from .shop_base import may_see_proof
            if may_see_proof(db, me, ref): return True
        elif place == "money_receipt":      # a receipt in a money book: whoever sees that row; staff don't
            from .money_book import may_see
            if may_see(db, me, ref): return True
        elif place == "own_gate":           # the photo of somebody's door: those they said yes to
            from .own_people import sees_gate
            if sees_gate(db, ref, me.id): return True
        elif place == "lift_parcel":        # a photo of a parcel: who sent it and the chosen driver
            from .lift_parcels import may_see
            if may_see(db, me, ref): return True
        elif place == "lift_spot":          # the photo of where somebody waits: the two people of that lift, until it is over
            from .more_parts import spot_seen
            if spot_seen(db, me, ref): return True
        elif place == "rental_record":      # how a rented vehicle went out and came back: the customer and the business
            from .mobility import may_see
            if may_see(db, me, ref): return True
        elif place == "bizclaim":           # a photo that shows that a listed business is theirs: that person, and the staff who decide
            from .all_business import may_see
            if may_see(db, me, ref): return True
        elif place == "lift_vehicle":       # its driver, and the staff who check it
            from .lift_drive import may_see
            if may_see(db, me, ref): return True
        elif place == "shop_case":          # proof in a warning: the person it is about, and the staff who decide
            from .shop_cases import may_see
            if may_see(db, me, ref): return True
        elif place == "voice_intro":        # the profile rule, the same function the JSON answer asks
            from .voice_bits import intro_ok
            if intro_ok(db, me, ref): return True
        elif place == "spark":
            s = db.get(M.Spark, ref)
            if s is None or _ended(s): continue      # ended: closed the moment it ends, not at the repair
            try:
                from .blink_rule import Viewer
                if Viewer(db, me).sees(s): return True
            except ImportError:
                from .routes_feed import my_circles
                if not s.close or s.author_id in my_circles(db, me): return True
    return False


def repair(db: Session, page: int = 500, stop=None) -> int:
    """Backstop, every 10 minutes at most: rebuild media_uses for posts and Blinks in pages and recompute. Only widening can be this late.
    A post without any file and without any row has nothing to rebuild: it costs no query (speed, 17 Dec: 3 for each text post, for hours on a
    big platform). With `stop` (the job) it rests after each page as long as the page took, and ends at once when the program stops."""
    n = 0
    for T, place, files, aud in ((M.Post, "post", _post_files, _post_audience), (M.Spark, "spark", lambda s: {m for m in [_mid(s.media_url)] if m}, _spark_audience)):
        last = ""
        while not (stop is not None and stop.is_set()) and (rows := db.scalars(select(T).where(T.id > last).order_by(T.id).limit(page)).all()):
            t0 = time.monotonic()
            have = set(db.scalars(select(M.MediaUse.ref_id).where(M.MediaUse.place == place, among(M.MediaUse.ref_id, [o.id for o in rows]))))
            for o in rows:
                if (f := files(o)) or o.id in have: recompute(db, _set_uses(db, place, o.id, o.author_id, f, aud(db, o)))
                n += 1
            last = rows[-1].id; db.commit()
            if stop is not None: time.sleep(min(5.0, time.monotonic() - t0))
    return n


REPAIR_SEC = 600
def scope_loop(stop):
    from .db import SessionLocal
    import logging
    while not stop.wait(REPAIR_SEC):
        db = SessionLocal(); db.info["vl_scope_busy"] = True      # repair writes rows itself
        try: repair(db, stop=stop)
        except Exception as e: db.rollback(); logging.getLogger("vibeloop").error("media scope repair failed (%s)", type(e).__name__)
        finally: db.close()


def dry_run(db: Session, page: int = 500) -> dict:
    """Counts what the backfill would do, writes nothing: posts and Blinks, use rows to add or change, files whose scope would become audience."""
    out = {"places": 0, "rows_new_or_changed": 0, "files_closing": 0}; closing = set()
    for T, place, files, aud in ((M.Post, "post", _post_files, _post_audience), (M.Spark, "spark", lambda s: {m for m in [_mid(s.media_url)] if m}, _spark_audience)):
        last = ""
        while rows := db.scalars(select(T).where(T.id > last).order_by(T.id).limit(page)).all():
            for o in rows:
                out["places"] += 1; a = aud(db, o)
                have = dict(db.execute(select(M.MediaUse.media_id, M.MediaUse.audience).where(M.MediaUse.place == place, M.MediaUse.ref_id == o.id)).all())
                want = {m: a for m in files(o)} if a else {}
                out["rows_new_or_changed"] += sum(1 for m, x in want.items() if have.get(m) != x) + sum(1 for m in have if m not in want)
                for m, x in want.items():
                    f = db.get(M.MediaFile, m)
                    if x == AUDIENCE and f is not None and f.public and f.scope is None and not _used_elsewhere(db, m): closing.add(m)
            last = rows[-1].id
    out["files_closing"] = len(closing); db.rollback(); return out


if __name__ == "__main__":      # release day, owner's yes only: python -m app.media_scope --dry-run (counts), then python -m app.media_scope (safe to run twice)
    import sys
    from .db import SessionLocal
    db = SessionLocal(); db.info["vl_scope_busy"] = True
    try:
        if "--dry-run" in sys.argv: print(dry_run(db)); sys.exit(0)
        if "--yes" not in sys.argv: print("Writes use rows for every post and Blink. Run --dry-run first; with the owner's yes, add --yes."); sys.exit(2)
        print(f"{repair(db)} posts and Blinks recorded"); sys.exit(0)
    finally: db.close()
