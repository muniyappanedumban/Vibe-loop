"""My own avatar (features.myAvatar, OFF; adults only, checked here). The phone works out everything about a face (eye_page.py ?do=face); no photo and no points of a face are ever sent to us.
What comes here is a recipe: whole steps from -8 to 8, colours made rough, and choices from lists. It belongs to one person, nobody else can read or change it, and one tap deletes it.
  GET    /me/avatar          the recipe or null, what the admin offers, the clothes and backgrounds, and whether the person agreed
  PUT    /me/avatar          keep it {recipe, wear, level, made, quality?, own?, was: the `at` of the row it began from, null for a new one}; one made from photos needs the person's agreement
                             ("face" in consents.py) and their word that it is their own face; 409 when the row it began from is gone or newer
  POST   /me/avatar/used     it was used: the days it is kept start again
  POST   /me/avatar/picture  {url} a picture of it, just uploaded by its page: marks that file
  DELETE /me/avatar          gone at once, with the pictures kept of it (avatar_use.py); works when the switch is off too, like the export
  GET    /me/avatar/export   the same facts as a file
  GET    /admin/my-avatar    counts only: never a face, a recipe or a name
Taking the agreement back deletes an avatar made from photos (consents.py calls withdrawn). Four drawn pictures of it are kept only after a second yes, for films and stickers (features.avatarUse, avatar_use.py); they go with it."""
import json, pathlib, time
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete, select, text, update
from sqlalchemy.orm import Session
from . import avatar_keys as K, models as M
from .db import get_db
from .kvutil import kv_ms, kv_put
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["avatar"])
WEAR = json.loads((pathlib.Path(__file__).parent / "data/avatar_wear.json").read_text(encoding="utf-8"))
WAS = WEAR["was"]      # clothes and backgrounds that have a new name: what was saved under the old one opens in the new
DAY = 86_400_000; HEX = r"^#[0-9a-fA-F]{6}$"
Step = Field(0, ge=-8, le=8, strict=True)


class Strict(BaseModel): model_config = {"extra": "forbid"}


class Shape(Strict):
    wide: int = Step; jaw: int = Step; chin: int = Step; top: int = Step; high: int = Step; low: int = Step; eyeW: int = Step; eyeH: int = Step; eyeGap: int = Step; eyeTilt: int = Step
    browUp: int = Step; browTilt: int = Step; noseW: int = Step; noseL: int = Step; noseOut: int = Step; lipW: int = Step; lipFull: int = Step; chinOut: int = Step


class Recipe(Strict):
    shape: Shape = Field(default_factory=Shape); style: Literal["Soft", "Clay", "Comic"] = "Soft"
    skin: str = Field(pattern=HEX); hairColour: str = Field(pattern=HEX); lips: str = Field(pattern=HEX); eyes: str = Field(pattern=HEX); cloth: str = Field("#1F9E9A", pattern=HEX)
    hair: Literal["None", "Long", "Waves", "Bob", "Bun", "Curls", "Short", "Fade", "Headscarf", "Turban"] = "Short"; beard: Literal["None", "Stubble", "Moustache", "Beard"] = "None"
    glasses: Literal["None", "Round", "Square"] = "None"; brows: int = Field(1, ge=0, le=2, strict=True); extra: Literal["None", "Earrings", "Bindi"] = "None"
    build: int = Field(0, ge=-2, le=2, strict=True); height: int = Field(0, ge=-2, le=2, strict=True)      # of the body on the page of moving people; what was kept before has 0


class Wear(Strict): clothes: str | None = Field(None, max_length=24); ground: str | None = Field(None, max_length=24)


class Quality(Strict):
    word: Literal["good", "fair", "weak"]; light: Literal["good", "fair", "weak"]; angle: Literal["good", "fair", "weak"]; photos: int = Field(ge=1, le=5); mixed: bool = False


class AvatarIn(Strict):
    recipe: Recipe; wear: Wear = Field(default_factory=Wear); level: Literal[1, 2] = 1; made: Literal["photo", "hand"] = "hand"; quality: Quality | None = None; own: bool = False; was: int | None = None


def value(db, u, k):
    from .user_app import setting
    return setting(db, K.P + k, u)


def ready(db: Session, u: M.User) -> None:
    from .adult import need_adult
    from .realtime import feature
    if not feature(db, u, "myAvatar"): raise HTTPException(404, "Not available")
    need_adult(u, "Your own avatar is for people of 18 and over")


def agreed(db: Session, uid: str) -> bool:
    from .consents import state
    return state(db, uid)["face"]["accepted"]


def mine(db: Session, uid: str) -> dict | None:
    v = db.scalar(select(M.KV.value).where(M.KV.ns == K.NS, M.KV.key == uid))      # read fresh each time, never a copy from before the lock
    return {**v, "wear": {k: WAS.get(x, x) for k, x in v["wear"].items()}} if v and v.get("wear") else v


def rough(h: str) -> str:
    """A colour in steps of 8: near enough to look right, and no longer the exact measure of one skin."""
    return "#" + "".join(f"{min(248, round(int(h[i:i + 2], 16) / 8) * 8):02X}" for i in (1, 3, 5))


def avatar_turn(db: Session, uid: str) -> None:
    """Keep, use, delete and taking the agreement back wait for each other, for this person only: a deleted avatar can't come back through a request that was under way."""
    db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"), {"k": f"avatar:{uid}"})


def withdrawn(db: Session, uid: str) -> list[str]:
    """The person took the agreement back: the avatar that came from their photos goes, with its kept pictures. One made only by hand stays, and so do its pictures. The caller has the lock; after its commit it erases the files named here."""
    from .avatar_use import forget
    return forget(db, uid) if db.execute(delete(M.KV).where(M.KV.ns == K.NS, M.KV.key == uid, M.KV.value["made"].as_string() == "photo")).rowcount else []


def offered(db: Session, u: M.User) -> dict:
    wear = value(db, u, "wear"); return {k: [x for x in WEAR[k] if wear or not x["festival"]] for k in ("clothes", "grounds")}


@router.get("/me/avatar")
def get_mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    ready(db, u); from .consents import state
    f = state(db, u.id)["face"]
    # agreed: to the text in force. gave: to any text, so it can be taken back
    return {"mine": mine(db, u.id), "agreed": f["accepted"], "gave": bool(f["acceptedVersion"]), "photos": value(db, u, "photos"), "styles": value(db, u, "styles") or ["Soft"], "levels": value(db, u, "levels") or ["light"], "keepDays": value(db, u, "keepDays"), **offered(db, u)}


@router.put("/me/avatar")
def keep(b: AvatarIn, u: M.User = Depends(write_limit("pref")), db: Session = Depends(get_db)):
    ready(db, u); avatar_turn(db, u.id); old = mine(db, u.id); r = b.recipe.model_dump()
    # an edit names the row it began from: one that is gone, or was changed elsewhere, is never written again
    if b.was != (old or {}).get("at"): raise HTTPException(409, "Your avatar was changed or deleted somewhere else. Here is how it is now.")
    made = "photo" if b.made == "photo" or (old or {}).get("made") == "photo" else "hand"      # what came from photos keeps saying so, whatever is changed by hand later
    if made == "photo" and not agreed(db, u.id): raise HTTPException(403, "First agree that your photos may be looked at on your phone")
    if b.quality:
        if b.made != "photo" or not b.own: raise HTTPException(400, "Please say that it is your own face")
        if b.quality.photos > value(db, u, "photos"): raise HTTPException(400, "Too many photos")
    elif made == "photo" and (old or {}).get("made") != "photo": raise HTTPException(400, "The report about the photos is missing")
    if r["style"] not in (value(db, u, "styles") or ["Soft"]): raise HTTPException(400, "This style is not offered")
    if K.LEVELS[b.level - 1] not in (value(db, u, "levels") or ["light"]): raise HTTPException(400, "This is not offered")
    l = offered(db, u); b.wear.clothes, b.wear.ground = (WAS.get(w, w) for w in (b.wear.clothes, b.wear.ground))
    for k, x in (("clothes", l["clothes"]), ("ground", l["grounds"])):
        if (w := getattr(b.wear, k)) and w not in {q["id"] for q in x}: raise HTTPException(400, "This is not in the list")
    for k in ("skin", "hairColour", "lips", "eyes", "cloth"): r[k] = rough(r[k])
    now = max(M.now_ms(), ((old or {}).get("at") or 0) + 1); v = {"recipe": r, "wear": b.wear.model_dump(), "level": b.level, "made": made, "quality": b.quality.model_dump() if b.quality else (old or {}).get("quality"), "at": now, "used": now}
    kv_put(db, K.NS, u.id, v); db.commit(); return {"mine": v}


@router.post("/me/avatar/used")
def used(u: M.User = Depends(write_limit("pref")), db: Session = Depends(get_db)):
    ready(db, u); avatar_turn(db, u.id); v = mine(db, u.id)
    if not v: raise HTTPException(404, "You have no avatar yet")
    db.execute(update(M.KV).where(M.KV.ns == K.NS, M.KV.key == u.id).values(value={**v, "used": M.now_ms()})); db.commit(); return {"ok": True}


class PictureIn(Strict): url: str = Field(max_length=200, pattern=r"^/media/[A-Za-z0-9_-]{1,64}(\.[a-z0-9]{1,8})?$")


@router.post("/me/avatar/picture")
def picture(b: PictureIn, u: M.User = Depends(write_limit("pref")), db: Session = Depends(get_db)):
    """The page of the avatar has just uploaded a picture of it: that one file is marked, so a post with it says so (ai_label.py). Only a file of one's own."""
    ready(db, u); mid = b.url.split("/")[-1].split(".")[0]; m = db.get(M.MediaFile, mid)
    if not m or m.owner_id != u.id: raise HTTPException(404, "Not found")
    from .avatar_use import AVATAR, mark, marks
    mark(db, u.id, mid, AVATAR, *marks(db, [mid])); db.commit(); return {"ok": True}      # what the file already says stays


@router.delete("/me/avatar")
def remove(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .avatar_use import _erase, forget
    avatar_turn(db, u.id); n = db.execute(delete(M.KV).where(M.KV.ns == K.NS, M.KV.key == u.id)).rowcount; names = forget(db, u.id); db.commit(); _erase(db, names); return {"deleted": bool(n)}


@router.get("/me/avatar/export")
def export(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not (v := mine(db, u.id)): raise HTTPException(404, "You have no avatar yet")
    from .avatar_use import kept
    k = kept(db, u.id); pics = [{"clothes": w or "own", "pictures": 4, "at": s["at"]} for w, s in (k.get("sets") or {}).items()]
    return JSONResponse({"what": "Your own avatar: steps, colours and choices, and what was said about the photos it came from (light, angle, how many, whether they differed), if any. No photo is kept. keptPictures: the drawn pictures of it that our server keeps for your films and stickers, after your yes; they are among your files.", **v, "keptPictures": pics, "keptPicturesYes": k.get("yes")}, headers={"Content-Disposition": 'attachment; filename="my-avatar.json"', "Cache-Control": "private, no-store"})


@router.get("/admin/my-avatar")
def counts(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    """How many, and nothing about anyone."""
    from . import engine_packs as EP
    by = {"photo": 0, "hand": 0}; total = 0; words = {"good": 0, "fair": 0, "weak": 0}
    for v, w in db.execute(select(M.KV.value["made"].as_string(), M.KV.value["quality"]["word"].as_string()).where(M.KV.ns == K.NS)):
        total += 1; by[v if v in by else "hand"] += 1
        if v == "photo" and w in words: words[w] += 1
    return {"total": total, "fromPhotos": by["photo"], "byHand": by["hand"], "words": words if sum(words.values()) >= 10 and not any(0 < n < 3 for n in words.values()) else None, "files": all(EP.wanted(db, p) and EP.here(p) for p in ("eye", "face"))}


_last = 0.0
def sweep(db: Session) -> int:
    """About once an hour: avatars nobody used for the admin's number of days go."""
    global _last
    if time.monotonic() - _last < 3600 and _last: return 0
    _last = time.monotonic(); return tidy(db)


def tidy(db: Session, step: int = 500) -> int:
    """Goes through all of them by key, so none waits behind others. A row that was used in the meantime stays: its date is asked again where it is deleted."""
    from .avatar_use import _erase, forget
    n = 0; now = M.now_ms(); last = ""
    while keys := db.scalars(select(M.KV.key).where(M.KV.ns == K.NS, M.KV.key > last, kv_ms("used") < now - 30 * DAY).order_by(M.KV.key).limit(step)).all():
        for key in keys:
            avatar_turn(db, key); gone = db.execute(delete(M.KV).where(M.KV.ns == K.NS, M.KV.key == key, kv_ms("used") < now - int(value(db, db.get(M.User, key), "keepDays") or 365) * DAY)).rowcount; names = forget(db, key) if gone else []
            n += gone; db.commit(); _erase(db, names)      # one at a time: each lock is let go at once
        last = keys[-1]
    return n
