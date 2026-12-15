"""Moods: what staff allow, what each person chose, and one way to take a Mood away (owner's Mood viewer, 3 Dec 2026).

Staff: features.statuses / moodMedia / moodCircle / moodGlow / moodCity, limits.statusHours / moodVideoSec / moodFileMB and defaults.hush.moods.*. All of them
resolve through the config layers, so each can differ by plan, role, place or person. Staff can only narrow: a person's own choice is never widened.
Each person: User.settings["hush"]["mood"] (routes_hush_settings). City and Glow need BOTH, and stop everywhere the moment either is off."""
import copy
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from . import models as M, user_app as UA
from .db import get_db
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["moods"])
SWITCHES = ("post", "photo", "video", "voice", "viewers", "reactions", "replies")
FEATURES = ("statuses", "moodMedia", "moodCircle", "moodGlow", "moodCity", "moodArchive")
LIMITS = ("limits.statusHours", "limits.moodVideoSec", "limits.moodFileMB", "limits.moodKeepMax")
P = "defaults.hush.moods."
HELD = "mood_held"      # a reported Mood that went before staff decided: what they need to decide, nothing more

def rules(db: Session, u: M.User | None) -> dict:
    """What staff allow this person. Kept on the session, as realtime.feature does: lists ask for every row."""
    ck = ("vl_moods", u.id if u else None)
    if ck not in db.info:
        from .config_resolver import resolve
        cfg = resolve(db, u); db.info[ck] = {**{k: UA.get(cfg, P + k) for k in SWITCHES}, "videoSec": UA.get(cfg, LIMITS[1]), "fileMB": UA.get(cfg, LIMITS[2])}
    return db.info[ck]

def choices(u: M.User | None) -> dict:
    from .routes_hush_settings import HUSH_DEFAULTS, hush_of
    return hush_of(u)["mood"] if u else copy.deepcopy(HUSH_DEFAULTS["mood"])

def may(db: Session, s: M.Status, me: M.User, what: str) -> bool:
    """React or reply ("react" | "reply"): staff allow it and the owner's choice includes me."""
    if s.user_id == me.id or not rules(db, me)["reactions" if what == "react" else "replies"]: return False
    who = choices(db.get(M.User, s.user_id))[what]
    return who == "everyone" or (who == "friends" and db.get(M.Friend, (s.user_id, me.id)) is not None)

def need(db: Session, s: M.Status, me: M.User, what: str):
    if not may(db, s, me, what): raise HTTPException(403, "Reactions are off for this Mood" if what == "react" else "Replies are off for this Mood")

def seen_ok(u: M.User | None) -> bool: return choices(u)["seen"]

def extra(db: Session, s: M.Status, me: M.User) -> dict:
    """What the viewer shows besides the Mood itself. The city is the one on the owner's profile, never a place read from the phone."""
    from .realtime import feature
    o = db.get(M.User, s.user_id); out = {}
    if o and o.city and choices(o)["city"] and feature(db, o, "moodCity"): out["city"] = o.city
    if s.user_id != me.id: out |= {"canReact": may(db, s, me, "react"), "canReply": may(db, s, me, "reply")}
    return out

def check_post(db: Session, u: M.User, kind: str):
    if not choices(u)["post"]: raise HTTPException(403, "You turned posting Moods off. Turn it on in Mood settings.")
    r = rules(db, u)
    if not r["post"]: raise HTTPException(403, "You can't post Moods right now")
    if kind in ("photo", "video", "voice") and not r[kind]: raise HTTPException(403, f"{kind.capitalize()} Moods are turned off")

def check_file(db: Session, u: M.User, mf: M.MediaFile):
    r = rules(db, u)
    if (mf.size or 0) > r["fileMB"] * 1_000_000: raise HTTPException(400, f"Mood files can be {r['fileMB']} MB at most")
    if mf.kind == "video" and mf.duration_sec and mf.duration_sec > r["videoSec"] + 0.5: raise HTTPException(400, f"Mood videos must be {r['videoSec']} seconds or shorter")

def hours_for(u: M.User, asked: int | None, max_ms: int) -> int | None:
    """The person's own ending time when the app names none; never longer than staff allow."""
    h = choices(u)["hours"]
    return asked if asked is not None else min(h, max_ms // 3600_000) if h else None

# ---------- Glow ----------
def chose_glow(): return select(M.User.id).where(M.User.settings["hush"]["mood"]["glow"].as_string() == "true")

def in_glow(db: Session, s: M.Status, V) -> bool:
    """A Mood for everyone, by someone who chose to show theirs in Glow, whom this viewer may meet there."""
    from .adult import is_minor
    from .private_account import is_private
    from .realtime import feature
    from .routes_trust import restricted
    if s.audience != "public" or not V.person(s.user_id): return False
    o = db.get(M.User, s.user_id)
    if not choices(o)["glow"] or not feature(db, o, "moodGlow") or is_private(o) or restricted(o) or is_minor(o): return False
    mf = _file(db, s)
    return mf is None or mf.scan_status == "clean"

# ---------- one way to take a Mood away ----------
def _file(db: Session, s: M.Status) -> M.MediaFile | None:
    url = (s.media or {}).get("url") or ""
    return db.get(M.MediaFile, url.split("/")[-1].split("?")[0].split(".")[0]) if url else None

def _shared(db: Session, mf: M.MediaFile, s: M.Status) -> bool:
    """Is the same upload used for anything but this Mood? Published it can't be: a Mood's file is private (media_publish.may_publish). Their chats, close friends Blinks (same grant as a Mood), Capsules, other Moods and what they handed in as proof remain."""
    from .media_publish import is_proof
    if mf.public or db.scalar(select(M.MediaGrant.conv_id).where(M.MediaGrant.media_id == mf.id, M.MediaGrant.conv_id != f"mv-{s.user_id}"[:40]).limit(1)): return True
    if any(x.id != s.id and (x.media or {}).get("url") == s.media["url"] for x in db.scalars(select(M.Status).where(M.Status.user_id == s.user_id))): return True
    like = f"/media/{mf.id}.%"
    if db.scalar(select(M.Spark.id).where(M.Spark.author_id == s.user_id, M.Spark.media_url.like(like)).limit(1)) or db.scalar(select(M.Capsule.id).where(M.Capsule.owner_id == s.user_id, M.Capsule.media_url.like(like)).limit(1)): return True
    return is_proof(db, mf)

def open_reports(db: Session, sid: str) -> list[M.Report]:
    return list(db.scalars(select(M.Report).where(M.Report.target == f"status:{sid}", M.Report.status.in_(("open", "escalated")))))

def _erase(db: Session, mf: M.MediaFile, url: str):
    from . import storage
    from .child_safety import media_on_hold
    if media_on_hold(db, mf.id): return      # kept for the authority; it already opens for nobody
    storage.erase([url.split("/")[-1].split("?")[0]], db); mf.size = 0

def one_by_one():
    """Moods that can't simply be deleted when they end: they have a file, or staff haven't decided a report about them."""
    return M.Status.kind.in_(("photo", "video", "voice")) | M.Status.id.in_(select(func.substr(M.Report.target, 8)).where(M.Report.target.startswith("status:"), M.Report.status.in_(("open", "escalated"))))

def remove(db: Session, s: M.Status, by: str | None = None):
    """The Mood, its views and reactions, and its file: links given before stop at once. Caller commits. A reported one leaves staff what they need until they decide."""
    mf = _file(db, s); held = bool(open_reports(db, s.id))
    if mf and not _shared(db, mf, s):
        mf.scan_status = "blocked"; mf.scan_note = "Mood removed"
        if not held: _erase(db, mf, s.media["url"])
    if held: db.merge(M.KV(ns=HELD, key=s.id, value={"user": s.user_id, "kind": s.kind, "text": s.text, "at": s.at, "media": s.media}))
    if r := db.get(M.KV, ("mood_exp", s.id)): db.delete(r)
    from .mood_archive import forget; forget(db, s.id)
    db.delete(s)
    if by: audit(db, by, "mood.delete", f"{s.id} {s.kind}")

def decided(db: Session, r: M.Report, by: str):
    """Staff decided a report about a Mood (PATCH /admin/reports/{id}). Removed: it goes for everyone. The last decision also ends what was held back."""
    if not r.target.startswith("status:") or r.status == "escalated": return
    sid = r.target[7:]; db.flush()
    if r.status == "removed":
        for x in open_reports(db, sid): x.status, x.reason_code = "removed", r.reason_code
        db.flush()
        if s := db.get(M.Status, sid):
            from .v2common import chat_notice
            chat_notice(db, s.user_id, "status", "Your Mood was removed", "It broke our rules. Contact Support if you think this is a mistake.", "Vibes")
            remove(db, s, by)
    k = db.get(M.KV, (HELD, sid))
    if k and not open_reports(db, sid):
        m = k.value.get("media") or {}; mf = db.get(M.MediaFile, (m.get("url") or "").split("/")[-1].split(".")[0]) if m else None
        if mf and mf.scan_status == "blocked" and mf.scan_note == "Mood removed": _erase(db, mf, m["url"])
        db.delete(k)

# ---------- the person ----------
@router.get("/me/moods/rules")
def my_rules(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    from .routes_chat import mood_ttl
    return {**rules(db, u), "moodGlow": feature(db, u, "moodGlow"), "moodCity": feature(db, u, "moodCity"), "moodCircle": feature(db, u, "moodCircle"),
            "moodMedia": feature(db, u, "moodMedia"), "maxHours": mood_ttl(db, u) // 3600_000, "city": u.city or "", "mood": choices(u),
            "archive": __import__("app.mood_archive", fromlist=["state"]).state(db, u)}

@router.delete("/me/moods")
def delete_all(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Their current Moods. Those that ended and are kept have their own page and their own "delete all" (mood_archive)."""
    from .mood_archive import _alive, kept_ids
    rows = list(db.scalars(select(M.Status).where(M.Status.user_id == u.id))); mine = set(db.scalars(kept_ids().where(M.KV.value["by"].as_string() == u.id))); kept = [s for s in rows if s.id in mine]
    gone = {s.id for s in kept} - _alive(db, kept, u); rows = [s for s in rows if s.id not in gone]
    for s in rows: remove(db, s, u.handle); db.flush()
    db.commit(); return {"deleted": len(rows)}

@router.get("/me/moods/insights")
def insights(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """L184 Mood analytics (features.moodInsights, OFF): for my Moods still kept (Moods are removed after at most 72 hours), how many saw
    each and how many reacted, and which reactions. Counts only, never names. Views follow the viewers rule: someone who doesn't tell what
    they saw isn't counted, and while I don't share what I see, my view counts are hidden too; a reaction is said openly and always counts."""
    from .realtime import feature
    if not feature(db, u, "moodInsights"): raise HTTPException(403, "Mood insights are turned off")
    mine = list(db.scalars(select(M.Status).where(M.Status.user_id == u.id, M.Status.at > M.now_ms() - 72 * 3600_000).order_by(M.Status.at.desc()).limit(50)))
    views = list(db.scalars(select(M.StatusView).where(M.StatusView.status_id.in_([s.id for s in mine] or [""]))))
    viewers = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_({v.viewer_id for v in views} or {""})))}
    both = rules(db, u)["viewers"] and seen_ok(u)
    items, total_v, total_r, moji = [], 0, 0, {}
    for s in mine:
        vs = [v for v in views if v.status_id == s.id]
        seen = sum(1 for v in vs if v.moji or (both and seen_ok(viewers.get(v.viewer_id))))
        reacted = [v.moji for v in vs if v.moji]
        for m in reacted: moji[m] = moji.get(m, 0) + 1
        total_v += seen; total_r += len(reacted)
        items.append({"id": s.id, "at": s.at, "kind": s.kind, "views": seen if both else None, "reactions": len(reacted)})
    return {"moods": items, "views": total_v if both else None, "reactions": total_r, "moji": moji, "viewsHidden": not both}


# ---------- staff ----------
def _paths() -> list[str]: return [*(f"features.{k}" for k in FEATURES), *LIMITS, *(P + k for k in SWITCHES)]

@router.get("/admin/moods")
def admin_get(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    from .config_resolver import resolve
    cfg = resolve(db, None)
    return {"values": {p: cfg["features"].get(p[9:]) is True if p.startswith("features.") else UA.get(cfg, p) for p in _paths()},
            "ranges": {p: {k: UA.BY_PATH[p][k] for k in ("min", "max")} for p in LIMITS}}

class AdminIn(BaseModel):
    values: dict[str, bool | int] = Field(min_length=1, max_length=40); reason: str = Field(min_length=5, max_length=300)

def _put(d: dict, path: str, v):
    *head, last = path.split(".")
    for h in head: d = d.setdefault(h, {})
    d[last] = v

@router.put("/admin/moods")
def admin_put(b: AdminIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    from . import settings_guard as SG
    from .routes_config import save_layer
    if bad := set(b.values) - set(_paths()): raise HTTPException(400, f"Unknown setting: {sorted(bad)[0]}")
    if len(b.reason.strip()) < 5: raise HTTPException(400, "Say why, in a few words")
    if any(p.startswith("features.") and not isinstance(v, bool) for p, v in b.values.items()): raise HTTPException(400, "A switch must be true or false")
    SG.hold_settings(db); cur = db.get(M.KV, ("config", "base")); layer = copy.deepcopy(cur.value) if cur else {}
    for p, v in b.values.items(): _put(layer, p, v)
    save_layer(db, a, "base", layer, commit=False)
    audit(db, a.handle, "moods.settings", f"{', '.join(f'{p}={v}' for p, v in sorted(b.values.items()))} · {b.reason.strip()}"[:900]); db.commit(); db.info.clear()
    return admin_get(a, db)

def _report_json(db: Session, r: M.Report) -> dict:
    sid = r.target[7:]; s = db.get(M.Status, sid); k = None if s else db.get(M.KV, (HELD, sid)); v = k.value if k else {}
    o = db.get(M.User, s.user_id if s else v.get("user") or "")
    return {"id": r.id, "reason": r.reason, "status": r.status, "at": r.at, "state": "here" if s else "held" if k else "gone",
            "owner": {"id": o.id, "name": o.name, "handle": o.handle} if o else None, "kind": s.kind if s else v.get("kind")}

@router.get("/admin/moods/reports")
def admin_reports(limit: int = Query(50, ge=1, le=200), a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    from .staff_security import report_in_zones, staff_zones
    q = select(M.Report).where(M.Report.target.startswith("status:"), M.Report.status.in_(("open", "escalated"))).order_by(M.Report.at.desc(), M.Report.id).limit(limit)
    if z := staff_zones(db, a): q = q.where(report_in_zones(z))
    return [_report_json(db, r) for r in db.scalars(q)]

@router.get("/admin/moods/reports/{rid}")
def admin_report(rid: str, a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    """The reported Mood itself. Opening it is written down; only while its report is undecided."""
    from .routes_media import scan_link
    from .staff_security import report_in_zones, staff_zones
    r = db.get(M.Report, rid)
    if not r or not r.target.startswith("status:") or r.status not in ("open", "escalated"): raise HTTPException(404, "Not found")
    if (z := staff_zones(db, a)) and not db.scalar(select(M.Report.id).where(M.Report.id == rid, report_in_zones(z))): raise HTTPException(403, "Your admin access doesn't cover this report")
    s = db.get(M.Status, r.target[7:]); k = None if s else db.get(M.KV, (HELD, r.target[7:])); m = s.media if s else (k.value if k else {}).get("media")
    audit(db, a.handle, "mood.reported_view", r.id); db.commit()
    return {**_report_json(db, r), "text": s.text if s else (k.value if k else {}).get("text") or "", "moji": s.moji if s else None, "media": {**m, "url": scan_link(m["url"].split("/")[-1], 300)} if m else None}      # a held file opens by this link only: a picture on a page sends no sign-in

class LimitIn(BaseModel):
    user: str = Field(min_length=2, max_length=60); on: bool; reason: str = Field(min_length=5, max_length=300)

@router.get("/admin/moods/limited")
def admin_limited(a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    from .config_resolver import USER_NS
    ids = db.scalars(select(M.KV.key).where(M.KV.ns == USER_NS, M.KV.value["defaults"]["hush"]["moods"]["post"].as_string() == "false").limit(200)).all()
    return [{"id": x.id, "name": x.name, "handle": x.handle} for x in db.scalars(select(M.User).where(M.User.id.in_(ids or [""])).order_by(M.User.handle))]

@router.put("/admin/moods/limited")
def admin_limit(b: LimitIn, a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    """One person may not post Moods (on), or may again. Their own settings layer, so it shows wherever staff look at that person."""
    from . import settings_guard as SG
    from .config_resolver import USER_NS
    from .routes_config import save_layer
    from .staff_security import outside_zones, staff_zones
    if len(b.reason.strip()) < 5: raise HTTPException(400, "Say why, in a few words")
    q = b.user.strip(); u = db.scalar(select(M.User).where(or_(M.User.id == q, M.User.handle == "@" + q.lstrip("@").lower())).limit(1))
    if not u: raise HTTPException(404, "No such person")
    if (z := staff_zones(db, a)) and outside_zones(db, z, u.id): raise HTTPException(403, "Your admin access doesn't cover this person")
    SG.hold_settings(db); cur = db.get(M.KV, (USER_NS, u.id)); layer = copy.deepcopy(cur.value) if cur else {}
    was = layer.get("defaults", {}).get("hush", {}).get("moods", {}).get("post") is False
    if b.on: _put(layer, P + "post", False)
    else: layer.pop("defaults", None)      # nothing else can stand there (config_resolver.NO_MOODS)
    save_layer(db, a, f"user:{u.id}", layer, commit=False)
    if b.on and not was:      # told once
        from .v2common import chat_notice
        chat_notice(db, u.id, "status", "You can't post Moods for now", "Contact Support if you think this is a mistake.", "Vibes")
    audit(db, a.handle, "moods.limit" if b.on else "moods.unlimit", f"{u.id} · {b.reason.strip()}"); db.commit()
    return admin_limited(a, db)
