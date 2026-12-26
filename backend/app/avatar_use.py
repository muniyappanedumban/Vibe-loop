"""Who may be put into what a person makes: their own avatar ("mine") or one of our invented, drawn people (features.avatarUse, OFF). Films, talking clips, stickers, stories and pictures all ask here, nowhere else.
  GET    /me/avatar/people?place=films|clips|stickers|stories|pictures    our people, my own pictures, clothes, backgrounds, small things and the limits
  PUT    /me/avatar/pictures   {wear, files: {plain, talk, blink, laugh}, was, ok: true}   the four drawn pictures of one's own avatar, made on the phone and kept for that person alone
  DELETE /me/avatar/pictures   gone at once, also when the switch is off
  GET    /avatar-film/{mark}/{name}   a picture of one of our people: it says nothing about anybody, so it needs no sign-in
The own pictures are known by the ids of their files (KV avataruse/<person>), never by a name: what the person made with them, and every other picture of theirs, stays when they go.
A file with the own avatar or a made voice in it is marked by its id too (KV myavatarpic {by, at, what}); a post with it says so (ai_label.py), and the small word in a film comes from the same mark."""
import functools, hashlib, json, os, re
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from . import avatar_keys as MINE, avatar_use_keys as K, models as M, my_avatar as A
from .db import get_db
from .kvutil import kv_put
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(tags=["avatar"])
POSES = ("plain", "talk", "blink", "laugh"); WORDS = "2026-12-26"      # the version of the question the person said yes to
KEPT, SENT, MOST_BYTES = "my-avatar-kept.png", "my-avatar.png", 1_572_864
AVATAR, VOICE = "Avatar", "Made voice"
MADE = "AI-made"      # made from a clip or picture of RAJI: the post says so (ai_label.py), no word is drawn into the picture
_A = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
GONE = "Your avatar is not here any more. Choose somebody else or make it again."


# ---------------------------------------------------------------- our people
@functools.lru_cache(1)
def library() -> dict[str, dict]:
    """{id: {id, asset, name, alt, ratio, files, wears}}: only people with all four faces, from the avatar maker's folder and, for anybody who is not there, from the live pages. id: the person, the same in both; asset: whose rights record it is (assets/people/people.json).
    The only place that knows who there is; who of them may be offered: offered()."""
    from PIL import Image
    said = {}
    try:
        with open(os.path.join(_A, "people", "people.json"), encoding="utf-8") as f: said = {k: x for x in json.load(f) for k in (x["person"], x["id"])}
    except (OSError, ValueError, KeyError, TypeError): pass
    out: dict = {}
    for folder, pre in ((os.path.join(_A, "people"), ""), (os.path.join(_A, "live", "a"), "p_")):
        have = {f[len(pre):-5] for f in (os.listdir(folder) if os.path.isdir(folder) else ()) if f.startswith(pre) and f.endswith(".webp")}
        for i in sorted(x for x in have if re.fullmatch(r"[A-Za-z0-9]{1,24}", x) and x != "mine" and (said.get(x) or {}).get("person", x) not in out and {f"{x}-talk", f"{x}-blink", f"{x}-laugh"} <= have):
            files = {p: os.path.join(folder, f"{pre}{i}{'' if p == 'plain' else '-' + p}.webp") for p in POSES}; wears = {x.split("-wear-")[1]: os.path.join(folder, f"{pre}{x}.webp") for x in sorted(have) if x.startswith(f"{i}-wear-")}
            with Image.open(files["plain"]) as im: ratio = round(im.width / im.height, 4)
            s = said.get(i) or {}; who = s.get("person", i); name = str(s.get("name") or re.sub(r"(?<=[a-z])(?=[A-Z])", " ", i).capitalize()); out[who] = {"id": who, "asset": s.get("id", i), "name": name, "alt": str(s.get("alt") or f"{name}, a drawn person"), "ratio": ratio, "files": files, "wears": wears}
    return out


def offered(db: Session) -> dict[str, dict]:
    """The people a reviewer has approved; everybody while rights are not enforced (as in avatar_maker._people)."""
    from . import rights as R
    if not R.settings(db)["enforce"]: return library()
    ok = R.usable_ids(db, "avatar"); return {i: x for i, x in library().items() if x["asset"] in ok}


@functools.lru_cache(1)
def _served() -> tuple[str, dict[str, bytes]]:
    out = {}
    for i, x in library().items():
        for n, path in [*((i if p == "plain" else f"{i}-{p}", f) for p, f in x["files"].items()), *((f"{i}-wear-{w}", f) for w, f in x["wears"].items())]:
            with open(path, "rb") as f: out[n + ".webp"] = f.read()
    return hashlib.sha256(b"".join(hashlib.sha256(out[n]).digest() for n in sorted(out))).hexdigest()[:12], out


@router.get("/avatar-film/{mark}/{name}")
def picture_of(mark: str, name: str, db: Session = Depends(get_db)):
    m, all_ = _served()      # kept for a day, so somebody a reviewer takes back goes, also by address
    if mark != m or name not in all_ or name[:-5].split("-")[0] not in offered(db): raise HTTPException(404, "Not available")
    return Response(all_[name], media_type="image/webp", headers={"cache-control": "public, max-age=86400", "x-content-type-options": "nosniff"})


# ---------------------------------------------------------------- who may
def value(db: Session, u, k: str):
    from .user_app import setting
    return setting(db, K.P + k, u)


def whom(db: Session, u: M.User) -> set[str]:
    """{"mine", "ours"} as far as this person may."""
    from .adult import is_known_adult
    from .realtime import feature
    on = value(db, u, "who"); on = list(K.WHO.values()) if on is None else on
    return {k for k, w in K.WHO.items() if w in on and (k != "mine" or feature(db, u, "myAvatar") and is_known_adult(u))}


def need(db: Session, u: M.User, place: str, who: str | None = None) -> None:
    from .realtime import feature
    if feature(db, u, "avatarUse") is not True: raise HTTPException(404, "Not available")
    on = value(db, u, "places")
    if on is not None and K.PLACES[place] not in on: raise HTTPException(403, f"{K.PLACES[place]} with a person: switched off just now")
    if who is None: return
    if ("mine" if who == "mine" else "ours") not in whom(db, u): raise HTTPException(403, "This person can't be used just now")
    if who != "mine" and who not in offered(db): raise HTTPException(400, "We don't have this person")


def kept(db: Session, uid: str) -> dict:
    v = dict(db.scalar(select(M.KV.value).where(M.KV.ns == K.NS, M.KV.key == uid)) or {})
    return {**v, "sets": {w: s for w, s in v["sets"].items() if w not in A.WAS} | {A.WAS[w]: s for w, s in v["sets"].items() if w in A.WAS and A.WAS[w] not in v["sets"]}} if set(v.get("sets") or {}) & set(A.WAS) else v
def recipe_of(v: dict) -> str: return hashlib.sha256(json.dumps([v.get("recipe"), v.get("level")], sort_keys=True).encode()).hexdigest()[:16]
def _ids(v: dict) -> set[str]: return {s[p] for s in (v.get("sets") or {}).values() for p in POSES if isinstance(s.get(p), str)}


def pictures(db: Session, uid: str, who: str, wear: str = "") -> dict:
    """{plain, talk, blink, laugh, over|None} as pictures in memory, only at the moment something is made. "mine" is always the avatar of `uid`: no request can name another person's."""
    from PIL import Image
    from .render import path_of, release
    from .studio_jobs import CantMake
    def open_(path: str):
        with Image.open(path) as im: return im.convert("RGBA")
    if who != "mine":
        if not (x := offered(db).get(who)): raise CantMake("This person is not here any more. Choose somebody else.")
        return {**{p: open_(f) for p, f in x["files"].items()}, "over": open_(x["wears"][wear]) if wear in x["wears"] else None}
    s = (kept(db, uid).get("sets") or {}).get(A.WAS.get(wear, wear))
    if not s or A.mine(db, uid) is None: raise CantMake(GONE)
    rows = {m.id: m for m in db.scalars(select(M.MediaFile).where(M.MediaFile.id.in_([s[p] for p in POSES]), M.MediaFile.owner_id == uid))}
    if len(rows) != len({s[p] for p in POSES}) or any(m.scan_status not in ("clean", "pending") for m in rows.values()): raise CantMake(GONE)
    if any(m.scan_status != "clean" for m in rows.values()): raise CantMake("Your avatar pictures are still being checked. Try again in a moment.")
    out: dict = {"over": None}
    for p in POSES:
        if not (path := path_of(f"/media/{s[p]}.png")): raise CantMake(GONE)
        try: out[p] = open_(path)
        finally: release(path)
    return out


def in_use(db: Session, uid: str) -> None:
    """It was used: the days it is kept start again."""
    A.avatar_turn(db, uid)
    if (r := db.get(M.KV, (MINE.NS, uid), populate_existing=True)): r.value = {**r.value, "used": M.now_ms()}


# ---------------------------------------------------------------- marks
def mark(db: Session, uid: str, mid: str, *what: str) -> None:
    """This one file has the own avatar, a made voice or something of RAJI in it. The caller commits."""
    if what: kv_put(db, MINE.NS_PICTURE, mid, {"by": uid, "at": M.now_ms(), "what": sorted(set(what))})


def marks(db: Session, ids) -> set[str]:
    """What these files say of themselves: Avatar, Made voice, AI-made."""
    from .rji_studio import CLIP_NAMES
    ids = list(ids); out: set[str] = set()
    if not ids: return out
    for v in db.scalars(select(M.KV.value).where(M.KV.ns == MINE.NS_PICTURE, M.KV.key.in_(ids))): out |= set((v or {}).get("what") or [AVATAR])
    for name in db.scalars(select(M.MediaFile.name).where(M.MediaFile.id.in_(ids), M.MediaFile.name.in_(("rji-ai.wav", *CLIP_NAMES)))): out.add(VOICE if name == "rji-ai.wav" else MADE)
    return out


def pass_on(db: Session, uid: str, mid: str, *sources) -> None:
    """A new file goes on saying what the files it was made from say (ids or addresses; None is nothing). The caller commits."""
    if (ids := {mid_of(x) for x in sources if isinstance(x, str) and x}) and (got := marks(db, ids)): mark(db, uid, mid, *got, *marks(db, [mid]))


def used_in(db: Session, uid: str, ids) -> bool:
    """The phone put a picture together itself and says which kept files are in it: is one of them made by a machine? Only files this person may open count, and
    the caller tells nobody: an id of somebody else's private file does nothing and says nothing."""
    from . import media_scope as MS
    from .routes_media import is_paid
    for m in db.scalars(select(M.MediaFile).where(M.MediaFile.id.in_({str(i) for i in ids or []}))).all() if ids else []:
        if not marks(db, [m.id]): continue
        if m.owner_id == uid: return True
        if m.view_once or m.kind == "sealed" or m.scan_status != "clean": continue
        if m.public and not is_paid(db, m.id):
            if MS.is_open(db, m) or MS.may_view(db, m, uid): return True
        elif db.scalar(select(M.Conv.id).join(M.MediaGrant, M.MediaGrant.conv_id == M.Conv.id).where(M.MediaGrant.media_id == m.id, M.has_member(M.Conv.members, uid)).limit(1)): return True
    return False


def mid_of(url: str) -> str: return str(url).split("/")[-1].split("?")[0].split(".")[0]


def people_in(p) -> list[dict]:
    from .studio_project import items
    return [la for i in items(p, "overlay") if isinstance(la := (i.model_extra or {}).get("layer"), dict) and la.get("kind") == "person"]


def labels(db: Session, uid: str, p) -> tuple[list[str], bool]:
    """(the small words for the picture, was any of it made by a machine) for a film."""
    from .studio_project import files
    ids = [mid_of(x) for x in files(p)]; got = marks(db, ids) | ({AVATAR} if any(la.get("who") == "mine" for la in people_in(p)) else set())
    return sorted(got - {MADE}), bool(got)


def check(db: Session, u: M.User, p) -> None:
    """A film with people or falling shapes: asked when it is ordered, and again by the worker."""
    from .studio_project import items
    who = people_in(p); fall = [la for i in items(p, "overlay") if isinstance(la := (i.model_extra or {}).get("layer"), dict) and la.get("kind") == "fall"]
    if not who and not fall: return
    need(db, u, "films")
    if fall and max(int(la.get("many") or 0) for la in fall) > int(value(db, u, "fallMost") if value(db, u, "fallMost") is not None else 24): raise HTTPException(400, "Fewer falling shapes, please" if value(db, u, "fallMost") else "Falling shapes are switched off just now")
    if len(who) > (most := int(value(db, u, "most") or 2)): raise HTTPException(400, f"Up to {most} {'person' if most == 1 else 'people'} in one film")
    sets = None
    for la in who:
        need(db, u, "films", la["who"])
        if la["who"] != "mine": continue
        if sets is None: sets = kept(db, u.id).get("sets") or {}
        if A.mine(db, u.id) is None or not sets: raise HTTPException(409, GONE)
        if A.WAS.get(w := la.get("wear") or "", w) not in sets: raise HTTPException(409, "First make the pictures of your avatar in these clothes")


# ---------------------------------------------------------------- the person
@router.get("/me/avatar/people")
def people(place: str = "films", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if place not in K.PLACES: raise HTTPException(422, "Unknown place")
    need(db, u, place); may = whom(db, u); mark_, _ = _served(); have = None
    if "mine" in may:
        from .media_links import link
        v, row = A.mine(db, u.id), kept(db, u.id); have = {"have": v is not None, "at": (v or {}).get("at"), "allowed": bool(row.get("yes")), "stale": bool(v and row.get("sets") and row.get("of") != recipe_of(v)), "waiting": False, "sets": {}, "ratio": 1}
        if v and (sets := row.get("sets") or {}):
            rows = {m.id: m for m in db.scalars(select(M.MediaFile).where(M.MediaFile.id.in_(_ids(row)), M.MediaFile.owner_id == u.id, M.MediaFile.scan_status.in_(("clean", "pending"))))}
            for w, s in sets.items():
                if any(s[p] not in rows for p in POSES): continue      # one was refused or is gone: that set can't be used
                wait = any(rows[s[p]].scan_status != "clean" for p in POSES); have["waiting"] |= wait; have["ratio"] = s.get("ratio", 1)
                have["sets"][w] = {"at": s["at"], "waiting": wait, **({} if wait else {p: link(db, f"/media/{s[p]}.png", u.id) for p in POSES})}
    ours = [{"id": x["id"], "name": x["name"], "alt": x["alt"], "ratio": x["ratio"], "pics": {p: f"/avatar-film/{mark_}/{x['id']}{'' if p == 'plain' else '-' + p}.webp" for p in POSES}, "wears": list(x["wears"])} for x in offered(db).values()] if "ours" in may else []
    most, fall = value(db, u, "most"), value(db, u, "fallMost"); off = A.offered(db, u)
    return {"items": ours, "mine": have, **off, "things": [x for x in A.WEAR.get("things", []) if A.value(db, u, "wear") or not x["festival"]], "most": 2 if most is None else most, "fallMost": 24 if fall is None else fall}


class Four(BaseModel):
    model_config = {"extra": "forbid"}
    plain: str = Field(pattern=r"^/media/[A-Za-z0-9]{1,40}\.png$"); talk: str = Field(pattern=r"^/media/[A-Za-z0-9]{1,40}\.png$"); blink: str = Field(pattern=r"^/media/[A-Za-z0-9]{1,40}\.png$"); laugh: str = Field(pattern=r"^/media/[A-Za-z0-9]{1,40}\.png$")
class PicturesIn(BaseModel):
    model_config = {"extra": "forbid"}
    wear: str = Field("", max_length=24); files: Four; was: int; ok: bool = False


def _sound(m: M.MediaFile) -> tuple[int, int]:
    """A see-through PNG of the right size; anything else is refused in plain words."""
    from PIL import Image, UnidentifiedImageError
    from .render import path_of, release
    path = path_of(f"/media/{m.id}.png")
    if not path or m.mime != "image/png" or m.size > MOST_BYTES: raise HTTPException(400, "These pictures can't be used")
    try:
        with Image.open(path) as im:
            if im.format != "PNG" or not 512 <= min(im.size) <= max(im.size) <= 1600 or im.mode not in ("RGBA", "LA", "PA"): raise HTTPException(400, "These pictures can't be used")
            a = im.convert("RGBA").getchannel("A")
            if a.getpixel((0, 0)) or a.getpixel((im.width - 1, 0)) or not a.getbbox(): raise HTTPException(400, "The background of the picture must be clear")
            return im.size
    except (UnidentifiedImageError, OSError, ValueError): raise HTTPException(400, "These pictures can't be used") from None
    finally: release(path)


@router.put("/me/avatar/pictures")
def keep(b: PicturesIn, u: M.User = Depends(write_limit("pref")), db: Session = Depends(get_db)):
    from .realtime import feature
    if feature(db, u, "avatarUse") is not True: raise HTTPException(404, "Not available")
    A.ready(db, u)
    if "mine" not in whom(db, u): raise HTTPException(403, "This person can't be used just now")
    if not b.ok: raise HTTPException(400, "First say yes: our server keeps these pictures for you")
    A.avatar_turn(db, u.id); v = A.mine(db, u.id)
    if not v: raise HTTPException(404, "You have no avatar yet")
    if v["at"] != b.was: raise HTTPException(409, "Your avatar was changed somewhere else. Make the pictures again.")
    if v["made"] == "photo" and not A.agreed(db, u.id): raise HTTPException(403, "First agree that your photos may be looked at on your phone")
    b.wear = A.WAS.get(b.wear, b.wear)
    if b.wear and b.wear not in {x["id"] for x in A.offered(db, u)["clothes"]}: raise HTTPException(400, "This is not in the list")
    ids = {p: mid_of(getattr(b.files, p)) for p in POSES}; rows = {m.id: m for m in db.scalars(select(M.MediaFile).where(M.MediaFile.id.in_(ids.values())))}
    if len(set(ids.values())) != 4 or any(i not in rows or rows[i].owner_id != u.id for i in ids.values()): raise HTTPException(404, "Only your own four pictures can be used")
    if any(m.kind != "image" or m.view_once or m.public or m.scan_status not in ("clean", "pending") for m in rows.values()): raise HTTPException(400, "These pictures can't be used")
    sizes = {_sound(m) for m in rows.values()}
    if len(sizes) != 1: raise HTTPException(400, "The four pictures must have one size")
    old = kept(db, u.id); of, now = recipe_of(v), max(M.now_ms(), int((old or {}).get("at") or 0) + 1); w, h = sizes.pop()
    sets = dict(old.get("sets") or {}) if old.get("of") == of else {}      # another face: the old pictures go
    sets.pop(b.wear, None); sets[b.wear] = {**ids, "ratio": round(w / h, 4), "at": now}
    for x in sorted(sets, key=lambda x: sets[x]["at"])[:-max(1, int(value(db, u, "sets") or 4))]: sets.pop(x)
    for i in ids.values(): rows[i].name = KEPT; mark(db, u.id, i, AVATAR)
    new = {"yes": old.get("yes") or now, "words": WORDS, "of": of, "sets": sets, "at": now}; kv_put(db, K.NS, u.id, new); in_use(db, u.id)
    names = _drop(db, u.id, _ids(old) - _ids(new)); db.commit(); _erase(db, names); return people("films", u, db) if value(db, u, "places") is None or K.PLACES["films"] in value(db, u, "places") else {"ok": True}


def _drop(db: Session, uid: str, ids) -> list[str]:
    """Takes these kept pictures out, by their ids: only the person's own that nobody else was given and that are used nowhere. The caller commits, then calls _erase with the names."""
    names = []
    for m in db.scalars(select(M.MediaFile).where(M.MediaFile.id.in_(list(ids)), M.MediaFile.owner_id == uid)):
        if m.public or any(db.scalar(select(t.media_id).where(t.media_id == m.id).limit(1)) for t in (M.MediaGrant, M.MediaUse)): continue
        names.append(f"{m.id}.png"); db.execute(delete(M.KV).where(M.KV.ns == MINE.NS_PICTURE, M.KV.key == m.id)); db.delete(m)
    return names


def _erase(db: Session, names: list[str]) -> None:
    from . import storage
    if names: storage.erase(names, db); db.commit()


def _waiting(db: Session, uid: str, lock: bool = False) -> list[tuple[M.KV, str, str]]:
    """What is waiting or being made with the own avatar: [(row, film|clip, its name for the person)]."""
    from .rji_studio import NS as CLIPS
    from .studio_jobs import _where
    from .studio_project import DOC
    films = select(M.KV).where(*_where("owner", uid), M.KV.value["type"].as_string() == "project", M.KV.value["status"].as_string().in_(("queued", "running")))
    clips = select(M.KV).where(M.KV.ns == CLIPS, M.KV.key.like(f"studio:{uid}:%".replace("_", r"\_"), escape="\\"), M.KV.value["who"].as_string() == "mine", M.KV.value["status"].as_string().in_(("queued", "running", "engine_waiting"))); out = []
    for r in db.scalars(films.with_for_update() if lock else films):
        doc = db.get(M.KV, (DOC, r.key)); d = (doc.value.get("doc") or {}) if doc else {}
        if any(isinstance(i.get("layer"), dict) and i["layer"].get("kind") == "person" and i["layer"].get("who") == "mine" for t in d.get("tracks") or [] for i in t.get("items") or []): out.append((r, "film", str(d.get("title") or "")[:60]))
    for r in db.scalars(clips.with_for_update() if lock else clips): out.append((r, "clip", " ".join(str(r.value.get("script") or "").split())[:40]))
    return out


def forget(db: Session, uid: str, why: str = "Your avatar was deleted") -> list[str]:
    """The avatar goes: its kept pictures go, and films and clips with it that are still waiting or being made stop. What is finished stays. The caller has the lock, commits, and then calls _erase with the names."""
    from .access_uses import settle
    now = M.now_ms()
    for r, kind, _ in _waiting(db, uid, True):
        if kind == "film": r.value = {**r.value, "status": "cancelled", "doneAt": now, "progress": None}; settle(db, r)
        else: r.value = {**r.value, "status": "failed", "error": why, "doneAt": now}
    names = _drop(db, uid, _ids(kept(db, uid))); db.execute(delete(M.KV).where(M.KV.ns == K.NS, M.KV.key == uid)); db.flush(); return names


@router.get("/me/avatar/pictures")
def in_making(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Asked before the pictures are taken away: what would stop with them. Works with the switch off too, like taking them away."""
    return {"making": [{"kind": k, "title": t} for _, k, t in _waiting(db, u.id)]}


@router.delete("/me/avatar/pictures")
def remove(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    A.avatar_turn(db, u.id); n = len(kept(db, u.id).get("sets") or {}); names = forget(db, u.id, "You took the pictures of your avatar away"); db.commit(); _erase(db, names); return {"deleted": n}


class Loose(BaseModel):
    model_config = {"extra": "forbid"}
    files: list[str] = Field(min_length=1, max_length=4)
@router.post("/me/avatar/pictures/loose")
def loose(b: Loose, u: M.User = Depends(write_limit("pref")), db: Session = Depends(get_db)):
    """The phone drew and sent the pictures, but they were not kept (a no, or another avatar meanwhile): the sent files go. Only this person's own fresh avatar files that nothing uses."""
    A.avatar_turn(db, u.id); ids = {mid_of(x) for x in b.files} - _ids(kept(db, u.id))
    fresh = db.scalars(select(M.MediaFile.id).where(M.MediaFile.id.in_(ids), M.MediaFile.owner_id == u.id, M.MediaFile.name == SENT, M.MediaFile.kind == "image", M.MediaFile.at > M.now_ms() - 3_600_000)).all()
    names = _drop(db, u.id, fresh); db.commit(); _erase(db, names); return {"deleted": len(names)}
