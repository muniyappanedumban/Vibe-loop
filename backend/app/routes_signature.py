"""Signature features, each behind an admin switch:
  Blink Chains (features.blinkChains) — friends add frames to an open Blink; the chain plays as one group story.
  Canvas posts (features.canvasPosts) — a Drop gets layered audio + a styled caption on top of its photos/video.
    Darkroom (features.darkroom) adds non-destructive edits per photo/video (size, crop, rotate, flip, filter, light), stickers and
    drawing strokes to the same canvas. Coordinates are 0..1 of the photo, so they look the same at any size.
  Watch-party (features.watchParty)   — watch a Flick together inside a Hush chat with synced play/pause/seek + live reactions.
  Personas (features.personas)        — one account, three faces: public, close (Inner Circle) and work."""
import re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .serial import safe_place as _safe_place, no_coords as _no_coords  # a place is a name, never a position (#64)
from .db import get_db
from . import models as M
from .v2common import publish_as
from .security import current_user
from .v2common import are_friends, blocked_between, user_json

router = APIRouter()

def need(db: Session, u: M.User, key: str):
    from .realtime import feature
    if not feature(db, u, key): raise HTTPException(403, "This feature is switched off")

# ---------- Blink Chains ----------
CHAIN_MAX = 30
from .blink_rule import Viewer, alive as _alive  # noqa: E402

def check_chain_join(db: Session, u: M.User, root_id: str) -> M.Spark:
    """Can `u` add a frame to the chain started by `root_id`? Returns the root Blink."""
    need(db, u, "blinkChains")
    root = db.get(M.Spark, root_id[:40])
    if root and root.chain_id: root = db.get(M.Spark, root.chain_id)  # joining via a frame → its root
    if not root or not _alive(root): raise HTTPException(404, "That Blink has ended")
    if root.author_id != u.id:      # first whether anything of its author is there for me at all, with the answer of one that doesn't exist: no other word before it
        from .private_account import is_private
        a = db.get(M.User, root.author_id)
        if a is None or a.suspended or (a.settings or {}).get("deletedAt") or blocked_between(db, u.id, a.id) or (is_private(a) and not db.get(M.Edge, (u.id, "follow", a.id))): raise HTTPException(404, "That Blink has ended")
    if not root.chain_open: raise HTTPException(403, "This Blink isn't open for a chain")
    if root.author_id != u.id:
        from .blink_rule import chosen   # outside the people the author chose (custom / hidden from): the same 404 as any hidden Blink, before any other word
        if not chosen(root, u.id): raise HTTPException(404, "That Blink has ended")
        friend = are_friends(db, root.author_id, u.id) or db.get(M.Edge, (u.id, "follow", root.author_id)) is not None
        if not friend: raise HTTPException(403, "Only friends and followers can join this chain")
        if root.close:
            f = db.get(M.Friend, (root.author_id, u.id))
            if not (f and f.close): raise HTTPException(403, "This chain is for the Inner Circle")
        if not Viewer(db, u).sees(root): raise HTTPException(404, "That Blink has ended")   # private, suspended, deleted
    n = db.scalar(select(M.Spark.id).where(M.Spark.chain_id == root.id).offset(CHAIN_MAX - 1).limit(1))
    if n: raise HTTPException(409, f"This chain is full ({CHAIN_MAX} frames)")
    if db.scalar(select(M.Spark.id).where(M.Spark.chain_id == root.id, M.Spark.author_id == u.id).offset(2).limit(1)): raise HTTPException(429, "Up to 3 frames per person")
    return root

@router.get("/chains/{sid}")
def get_chain(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The whole chain (root first, then frames in order) for a root Blink or any of its frames."""
    need(db, u, "blinkChains")
    s = db.get(M.Spark, sid[:40])
    root = db.get(M.Spark, s.chain_id) if s and s.chain_id else s
    if not root or not _alive(root): raise HTTPException(404, "That Blink has ended")
    v = Viewer(db, u)
    if not v.sees(root): raise HTTPException(404, "That Blink has ended")
    from .reposts import drop_orphans
    if not drop_orphans(db, u, [root]): raise HTTPException(404, "That Blink has ended")   # R187 s21: no repost without its original
    frames = [root] + list(db.scalars(select(M.Spark).where(M.Spark.chain_id == root.id).order_by(M.Spark.at)))
    v.load(f.author_id for f in frames); frames = [f for f in frames if v.sees(f)]
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_({f.author_id for f in frames})))}
    from .routes_media import blink_url
    from .look_recipe import blinks
    looks = blinks(db, u, frames)
    return {"rootId": root.id, "open": bool(root.chain_open), "people": len({f.author_id for f in frames}), "frames": [{
        "id": f.id, "by": "me" if f.author_id == u.id else f.author_id, "user": user_json(users[f.author_id]) if f.author_id in users else None,
        "hue": f.hue, "text": f.text, "lens": f.lens, "mediaUrl": blink_url(f), "place": _safe_place(f.place), "at": f.at, **looks.get(f.id, {})} for f in frames]}

@router.post("/chains/{sid}/close")
def close_chain(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    root = db.get(M.Spark, sid[:40])
    if not root or root.author_id != u.id or root.chain_id: raise HTTPException(404, "Not your chain")
    root.chain_open = False; db.commit(); return {"ok": True}

# ---------- Canvas posts ----------
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
class CanvasAudio(BaseModel): url: str = Field(pattern=r"^/media/[\w.-]+$"); title: str = Field(default="", max_length=60)
class CanvasCaption(BaseModel): text: str = Field(min_length=1, max_length=120); color: str = "#FFFFFF"; y: float = Field(default=0.5, ge=0, le=1)
class Crop(BaseModel): x: float = Field(ge=0, le=1); y: float = Field(ge=0, le=1); w: float = Field(gt=0.05, le=1); h: float = Field(gt=0.05, le=1)
ASPECTS = ("orig", "1:1", "4:5", "16:9", "9:16")
class PhotoEdit(BaseModel):
    """One photo/video of the post. srcAr = source width/height after rotation, so viewers can size the frame without
    downloading first. filter = a Vibe Lens key for this item only; light = brightness overlay (-0.5 darker … 0.5 brighter)."""
    rotate: int = 0; flip: bool = False; crop: Crop | None = None
    aspect: str = "orig"; filter: str | None = Field(default=None, max_length=20); light: float = Field(default=0, ge=-0.5, le=0.5)
    srcAr: float | None = Field(default=None, gt=0.1, lt=10)
from .layers import Sticker
class Stroke(BaseModel):
    color: str = "#FFFFFF"; width: float = Field(default=6, ge=1, le=40); photo: int = Field(default=0, ge=0, lt=20)
    points: list[float] = Field(min_length=4, max_length=1000)  # flat x0,y0,x1,y1… in 0..1
STICKERS_MAX, STROKES_MAX, POINTS_MAX = 20, 40, 8000

def one_emoji(v: str) -> bool:
    """Roughly one emoji grapheme: ZWJ families, skin tones, keycaps and flags count as one."""
    mods = lambda c: c in "\ufe0f\u20e3" or 0x1F3FB <= ord(c) <= 0x1F3FF or 0xE0020 <= ord(c) <= 0xE007F
    parts = [[c for c in p if not mods(c)] for p in v.split("\u200d")]
    if not parts or len(parts) > 5: return False
    for p in parts:
        if len(p) == 1: continue
        if len(p) == 2 and all(0x1F1E6 <= ord(c) <= 0x1F1FF for c in p) and len(parts) == 1: continue  # flag
        return False
    return True
class CanvasIn(BaseModel):
    audio: CanvasAudio | None = None; caption: CanvasCaption | None = None
    # Darkroom — when a key is left out the saved value is kept; send null / [] to clear it.
    photos: list[PhotoEdit | None] | None = Field(default=None, max_length=20)
    stickers: list[Sticker] | None = Field(default=None, max_length=STICKERS_MAX)
    drawing: list[Stroke] | None = Field(default=None, max_length=STROKES_MAX)

def _darkroom(db: Session, u: M.User, b: CanvasIn, old: dict, public: bool = True) -> dict:
    from .realtime import feature
    draw_on = feature(db, u, "drawLayers") is True          # R187 (b): drawings are draw layers (with exportLayers, its dependency)
    keys = {"photos", "stickers", "drawing"} & b.model_fields_set
    out = {k: old[k] for k in ("photos", "stickers", "drawing") if k in old and k not in keys}
    if not keys: return out
    need(db, u, "darkroom")
    if b.photos:
        eds = []
        for e in b.photos:
            if e is None or (e.rotate % 360 == 0 and not e.flip and not e.crop and e.aspect == "orig" and not (e.filter and e.filter != "none") and not e.light):
                # no edit, but the picture's shape is kept: a draw layer on it needs its height / width (R187 (b))
                eds.append({"rotate": 0, "flip": False, "aspect": "orig", "srcAr": round(e.srcAr, 4)} if e is not None and e.srcAr else None); continue
            if e.rotate % 90: raise HTTPException(400, "Rotate in steps of 90°")
            if e.aspect not in ASPECTS: raise HTTPException(400, f"Size must be one of {', '.join(ASPECTS)}")
            from .v2common import LENS_KEYS
            from . import filter_catalog as FC
            if e.filter and e.filter not in LENS_KEYS and not FC.usable(db, u, e.filter): raise HTTPException(400, "Unknown filter")
            if e.filter and not FC.allowed(db, u, e.filter): raise HTTPException(400, "This look is turned off")
            if e.crop and (e.crop.x + e.crop.w > 1.001 or e.crop.y + e.crop.h > 1.001): raise HTTPException(400, "Crop must stay inside the photo")
            eds.append({"rotate": e.rotate % 360, "flip": e.flip, "aspect": e.aspect, **({"crop": {k: round(v, 4) for k, v in e.crop.model_dump().items()}} if e.crop else {}),
                        **({"filter": e.filter} if e.filter and e.filter != "none" else {}), **({"light": round(e.light, 2)} if e.light else {}),
                        **({"srcAr": round(e.srcAr, 4)} if e.srcAr else {})})
        if any(eds): out["photos"] = eds
    if b.stickers:
        from .layers import check; from .look_recipe import _styled, on; from .routes_trust import is_teen
        from .realtime import feature
        out["stickers"] = check(b.stickers, on(db, u), is_teen(u) and public, feature(db, u, "exportLayers") is True, feature(db, u, "drawLayers") is True, _styled(db, u, b.stickers, "post"))
    if b.drawing:
        if sum(len(s.points) for s in b.drawing) > POINTS_MAX: raise HTTPException(400, "Drawing is too detailed")
        for s in b.drawing:
            if not HEX.match(s.color): raise HTTPException(400, "Brush colour must be #RRGGBB")
            if len(s.points) % 2 or any(not 0 <= v <= 1 for v in s.points): raise HTTPException(400, "Stroke points must be x,y pairs in 0..1")
        if not draw_on: out["drawing"] = [{"color": s.color, "width": s.width, "photo": s.photo, "points": [round(v, 4) for v in s.points]} for s in b.drawing]
    if draw_on: out = _drawings_as_layers(out, b, old, keys, feature(db, u, "exportLayers") is True)   # R187 (b): one format, the draw layer, per photo
    return out


def _drawings_as_layers(out: dict, b: CanvasIn, old: dict, keys: set, placed: bool) -> dict:
    """R187 (b), with features.drawLayers ON: a drawing is a draw layer per photo (layer_draw.from_r90), never canvas.drawing.
    DrawPad sends the post's whole drawing (the drawing key): it replaces every draw layer. An old R90 drawing (canvas.drawing) is
    converted only when the author saves the post again; a photo without its shape keeps its old strokes (never guessed)."""
    from .layer_draw import from_r90
    from .layers import Sticker, check
    photos = out.get("photos") or []
    shape = {i: round(1 / float(e["srcAr"]), 4) for i, e in enumerate(photos) if isinstance(e, dict) and e.get("srcAr")}
    base = list(out.get("stickers") or [])
    if "drawing" in keys:
        src = [s.model_dump() for s in (b.drawing or [])]
        base = [x for x in base if x.get("kind") != "draw"]                      # the whole set replaces the post's draw layers
        missing = sorted({int(s["photo"]) for s in src} - set(shape))
        if missing: raise HTTPException(400, "Draw on a photo once its size is known (save the edit first)")
        left = []
    else:
        src = old.get("drawing") or []
        if not src: return out
        left = sorted({int(s.get("photo", 0) or 0) for s in src} - set(shape))
    layers = [L for ph in sorted({int(s.get("photo", 0) or 0) for s in src}) if ph in shape and (L := from_r90(src, ph, shape[ph]))]
    if left: out["drawing"] = [s for s in src if int(s.get("photo", 0) or 0) in left]   # no shape known: these stay as they were
    else: out.pop("drawing", None)
    keep = ("kind", "value", "x", "y", "scale", "rot", "color", "photo", "size", "aspect", "strokes")
    new = check([Sticker(**{k: v for k, v in L.items() if k in keep}) for L in layers], False, placed=placed, draw=True) if layers else []
    out["stickers"] = base + new
    if len(out["stickers"]) > STICKERS_MAX: raise HTTPException(400, "Too many layers on this post")
    return out

LAYERS = ("audio", "caption", "photos", "stickers", "drawing")
def canvas_base(old: dict | None, legacy: bool) -> dict:
    """What a layer save starts from. canvas also holds what isn't a layer (products #118, aspect #366, videoFormat #378, link, question):
    that always stays. audio + caption stay unless this call is about them; the Darkroom layers are added by _darkroom()."""
    return {k: v for k, v in (old or {}).items() if k not in LAYERS or (not legacy and k in ("audio", "caption"))}

@router.put("/posts/{pid}/canvas")
def set_canvas(pid: str, b: CanvasIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .serial import post_json
    legacy = bool({"audio", "caption"} & b.model_fields_set) or not b.model_fields_set  # audio/caption calls replace both (as before)
    if legacy: need(db, u, "canvasPosts")
    p = db.get(M.Post, pid[:40])
    if not p or p.author_id != u.id: raise HTTPException(404, "Post not found")
    out = canvas_base(p.canvas, legacy)
    if b.audio:
        mf = db.get(M.MediaFile, b.audio.url.split("/")[-1].split(".")[0])
        if not mf or mf.owner_id != u.id or mf.kind != "audio": raise HTTPException(400, "Upload an audio clip first")
        if mf.duration_sec and mf.duration_sec > 90.5: raise HTTPException(400, "Canvas audio is up to 90 seconds")
        from .routes_media import mark_public
        mark_public(db, b.audio.url, u)
        out["audio"] = {"url": b.audio.url, "title": b.audio.title.strip(), "durationSec": mf.duration_sec}
    if b.caption:
        if not HEX.match(b.caption.color): raise HTTPException(400, "Caption colour must be #RRGGBB")
        out["caption"] = {"text": b.caption.text.strip(), "color": b.caption.color, "y": round(b.caption.y, 2)}
    out.update(_darkroom(db, u, b, p.canvas or {}, p.audience == "public"))
    p.canvas = out or None; db.commit(); return post_json(db, p, u)

# ---------- Personas ----------
FACES = ("public", "close", "work")
class Face(BaseModel): name: str = Field(min_length=1, max_length=60); bio: str = Field(default="", max_length=300)
class PersonasIn(BaseModel):
    close: Face | None = None; work: Face | None = None; workIds: list[str] = Field(default_factory=list, max_length=500)

def face_for(db: Session, viewer: M.User, t: M.User) -> str:
    """Which face `viewer` sees of `t`: close friends → close, people on t's work list → work, everyone else → public."""
    ps = (t.profile or {}).get("personas") or {}
    if viewer.id == t.id or not ps: return "public"
    f = db.get(M.Friend, (t.id, viewer.id))
    if blocked_between(db, t.id, viewer.id): return "public"
    if f and f.close and ps.get("close"): return "close"
    if viewer.id in (ps.get("workIds") or []) and ps.get("work"): return "work"
    return "public"

@router.get("/me/personas")
def my_personas(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "personas"); ps = (u.profile or {}).get("personas") or {}
    return {"public": {"name": u.name, "bio": u.bio or ""}, "close": ps.get("close"), "work": ps.get("work"), "workIds": ps.get("workIds") or []}

@router.put("/me/personas")
def put_personas(b: PersonasIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .private_account import fresh; fresh(db, u)
    need(db, u, "personas")
    ids = [i[:40] for i in dict.fromkeys(b.workIds) if i != u.id]
    if ids and len(set(db.scalars(select(M.User.id).where(M.User.id.in_(ids))))) != len(ids): raise HTTPException(400, "Unknown person on the work list")
    u.profile = {**(u.profile or {}), "personas": {"close": b.close.model_dump() if b.close else None, "work": b.work.model_dump() if b.work else None, "workIds": ids}}
    db.commit(); return my_personas(u, db)

@router.get("/users/{uid}/face")
def user_face(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The name + bio this viewer should see on uid's profile."""
    t = db.get(M.User, uid[:40])
    if not t or t.suspended or (t.id != u.id and blocked_between(db, u.id, t.id)): raise HTTPException(404, "User not found")
    from .realtime import feature
    from .leaving import hidden_from
    if hidden_from(u, t): raise HTTPException(404, "User not found")
    face = face_for(db, u, t) if feature(db, u, "personas") else "public"
    ps = (t.profile or {}).get("personas") or {}
    pick = ps.get(face) if face != "public" else None
    return {"face": face, "name": (pick or {}).get("name") or t.name, "bio": (pick or {}).get("bio") if pick else (t.bio or "")}

# ---------- Watch-party (realtime frames: party.start / party.sync / party.react / party.end) ----------
PARTY_NS = "party"
def _party_conv(db: Session, u: M.User, cid: str) -> M.Conv:
    c = db.get(M.Conv, str(cid)[:40])
    from .party_plus import may_see
    if not c or not may_see(db, u, c): raise HTTPException(404, "Conversation not found")      # guests let into a Party see it too
    return c

@router.get("/conv/{cid}/party")
def party_state(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "watchParty"); c = _party_conv(db, u, cid)
    row = db.get(M.KV, (PARTY_NS, c.id))
    st = row.value if row else None
    from .party_plus import shown
    return shown(st) if st and M.now_ms() - st.get("updatedAt", 0) < 6 * 3_600_000 else None

def handle_party(db: Session, u: M.User, t: str, msg: dict) -> dict | None:
    """Realtime frames from a party member → state saved per chat + relayed to the other members."""
    from .realtime import feature, err, publish
    if not feature(db, u, "watchParty"): return err("disabled", "Watch-party is switched off", t)
    c = db.get(M.Conv, str(msg.get("convId", ""))[:40])
    from .party_plus import may_see, members, busy, limits, on as part_on, say, shown
    if not c or not may_see(db, u, c): return err("not_found", "Conversation not found", t)
    row = db.get(M.KV, (PARTY_NS, c.id)); now = M.now_ms()
    others = [m for m in members(db, c, row.value if row else None) if m != u.id]      # the chat and any guests let in
    if t == "party.start":
        if feature(db, u, "partyPlan"):      # admin: Party by plan; free while OFF, or when entitlements.free names watch_party
            from .entitlements import has
            if not has(db, u, "watch_party"): return err("plan", "Watch together comes with a plan", t)
        if u.id not in c.members and (not row or row.value.get("host") != u.id): return err("forbidden", "Only the host can do that", t)
        if not (row and now - row.value.get("updatedAt", 0) < 6 * 3_600_000) and busy(db) >= limits(db)["maxParties"]: return err("busy", "Too many parties right now. Try again soon", t)
        pid = str(msg.get("postId", ""))[:40]
        from .routes_feed import viewable_post
        try: p = viewable_post(db, pid, u)
        except HTTPException: return err("not_found", "That Flick isn't available", t)
        if not p.media_url or p.media_kind != "video": return err("rejected", "Watch-parties need a video Drop", t)
        left = [x for x in ((row.value or {}).get("next") or []) if x != p.id] if row else []
        keep = {k: row.value[k] for k in ("guests", "muted", "locked", "code", "waiting", "open") if row and row.value.get(k)}
        st = {**keep, "next": left, "postId": p.id, "mediaUrl": p.media_url, "title": __import__("app.serial", fromlist=["post_label"]).post_label(p), "host": u.id, "playing": True, "pos": 0.0, "at": now, "updatedAt": now, "by": u.id}      # it plays from the start (owner, 17 Dec: a new party stood still until somebody pressed play)
        if row: row.value = st
        else: db.add(M.KV(ns=PARTY_NS, key=c.id, value=st))
        db.commit(); publish_as(publish, others, {"type": "party.start", "convId": c.id, "state": st, "from": user_json(u)}, "from", u); return {"type": "party.state", "convId": c.id, "state": st}
    if not row: return err("not_found", "No watch-party in this chat", t)
    host_tools = feature(db, u, "partyHost")      # host tools (OFF): only the host plays, pauses, seeks, queues and ends
    if host_tools and t in ("party.sync", "party.next", "party.end") and row.value.get("host") != u.id and not (t == "party.sync" and row.value.get("open")): return err("forbidden", "Only the host can do that", t)
    if t == "party.next":      # Up next: the host queues a video for after this one (at most 20)
        if not host_tools: return err("disabled", "Up next is switched off", t)
        from .routes_feed import viewable_post
        pid = str(msg.get("postId", ""))[:40]
        try: p = viewable_post(db, pid, u)
        except HTTPException: return err("not_found", "That Flick isn't available", t)
        if not p.media_url or p.media_kind != "video": return err("rejected", "Watch-parties need a video Drop", t)
        nxt = [x for x in (row.value.get("next") or []) if x != p.id][-19:] + [p.id]
        row.value = {**row.value, "next": nxt, "updatedAt": now}; db.commit()
        publish(others, {"type": "party.sync", "convId": c.id, "state": shown(row.value)}); return {"type": "party.state", "convId": c.id, "state": shown(row.value)}
    if t == "party.sync":
        try: pos = max(0.0, min(36_000.0, float(msg.get("pos", 0))))
        except (TypeError, ValueError): return err("rejected", "Bad position", t)
        row.value = {**row.value, "playing": bool(msg.get("playing")), "pos": pos, "at": now, "updatedAt": now, "by": u.id}; db.commit()
        publish(others, {"type": "party.sync", "convId": c.id, "state": shown(row.value)}); return None
    if t == "party.say":
        if not part_on(db, u, "partyTalk"): return err("disabled", "Party chat is switched off", t)
        got = say(db, u, c, row.value, msg)
        if isinstance(got, str): return err("rejected", got, t)
        publish(*got); return got[1]
    if t == "party.react":
        if u.id in (row.value.get("muted") or []): return err("forbidden", "The host has muted you in this party", t)
        try: moji = int(msg.get("moji"))
        except (TypeError, ValueError): return err("rejected", "Bad reaction", t)
        if not 1 <= moji <= 1000: return err("rejected", "Bad reaction", t)
        if part_on(db, u, "partyHighlights"):   # vl6 preview idea 24 (OFF): count reactions per 10 s of the video, for "Best moments"
            b = str(int(shown(row.value).get("pos", 0) // 10) * 10); pk = dict(row.value.get("peaks") or {}); pk[b] = pk.get(b, 0) + 1
            if len(pk) <= 2000: row.value = {**row.value, "peaks": pk}; db.commit()
        publish(others, {"type": "party.react", "convId": c.id, "moji": moji, "userId": u.id, "at": now}); return None
    if t == "party.end":
        if u.id not in c.members and row.value.get("host") != u.id: return err("forbidden", "Only the host can do that", t)
        if (code := row.value.get("code")) and (k := db.get(M.KV, ("partycode", code))): db.delete(k)
        db.delete(row); db.commit(); publish(others, {"type": "party.end", "convId": c.id}); return None
    return err("unknown", f"Unknown frame type {t}", t)


# ---------- L1567 group stories (features.groupStories, OFF) ----------
class GroupStoryIn(BaseModel):
    text: str = Field(default="", max_length=200); mediaUrl: str | None = Field(default=None, max_length=120, pattern=r"^/media/[\w.-]+$"); hue: int = Field(default=260, ge=0, le=360)


@router.post("/conv/{cid}/group-story")
def group_story(cid: str, b: GroupStoryIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A Blink for one Hush group: only the group's members (as they are now) see it, and they may add their own frames to it.
    It is a Blink Chain whose first Blink is for chosen people (the members), so every rule of those two applies: frames show to the
    same people, their files stay private, blocks and leaving people are left out. Needs Blink Chains and choosing who sees a Blink."""
    from .realtime import feature
    if feature(db, u, "groupStories") is not True: raise HTTPException(403, "Group stories aren't available")
    from .routes_chat import get_conv, check_can_send
    from .routes_media import SparkIn, create_spark, MAX_PICKED
    c = get_conv(db, cid, u)
    if not c.group: raise HTTPException(400, "A group story is for a group")
    check_can_send(db, c, u)
    members = [m for m in c.members if m != u.id and not blocked_between(db, u.id, m)]
    if not members: raise HTTPException(400, "Nobody else is in this group")
    if len(members) > MAX_PICKED: raise HTTPException(400, f"A group story is for groups of up to {MAX_PICKED} people")
    return create_spark(SparkIn(text=b.text, mediaUrl=b.mediaUrl, hue=b.hue, hours=24, audience="custom", include=members, chainOpen=True), u, db)
