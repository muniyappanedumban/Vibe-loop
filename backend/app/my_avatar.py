"""My own avatar (features.myAvatar, OFF; adults only, checked here). The phone works out everything about a face (eye_page.py ?do=face); no photo and no points of a face are ever sent to us.
What comes here is a recipe: whole steps from -8 to 8, colours made rough, and choices from lists. It belongs to one person, nobody else can read or change it, and one tap deletes it.
  GET    /me/avatar          the recipe or null, what the admin offers, the clothes and backgrounds, and whether the person agreed
  PUT    /me/avatar          keep it; one made from photos needs the person's agreement ("face" in consents.py) and their word that it is their own face
  POST   /me/avatar/used     it was used: the days it is kept start again
  DELETE /me/avatar          gone at once; works when the switch is off too, like the export
  GET    /me/avatar/export   the same facts as a file
  GET    /admin/my-avatar    counts only: never a face, a recipe or a name
Taking the agreement back deletes an avatar made from photos (consents.py calls withdrawn)."""
import json, pathlib, time
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from . import avatar_keys as K, models as M
from .db import get_db
from .kvutil import kv_put
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["avatar"])
WEAR = json.loads((pathlib.Path(__file__).parent / "data/avatar_wear.json").read_text(encoding="utf-8")); CLOTHES, GROUNDS = ({x["id"] for x in WEAR[k]} for k in ("clothes", "grounds"))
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


class Wear(Strict): clothes: str | None = Field(None, max_length=24); ground: str | None = Field(None, max_length=24)


class Quality(Strict):
    word: Literal["good", "fair", "weak"]; light: Literal["good", "fair", "weak"]; angle: Literal["good", "fair", "weak"]; photos: int = Field(ge=1, le=5); mixed: bool = False


class AvatarIn(Strict):
    recipe: Recipe; wear: Wear = Field(default_factory=Wear); level: Literal[1, 2] = 1; made: Literal["photo", "hand"] = "hand"; quality: Quality | None = None; own: bool = False


def value(db, u, k):
    from .user_app import setting
    return setting(db, K.P + k, u)


def ready(db: Session, u: M.User) -> None:
    from .adult import need_adult
    from .realtime import feature
    if not feature(db, u, K.KEY): raise HTTPException(404, "Not available")
    need_adult(u, "Your own avatar is for people of 18 and over")


def agreed(db: Session, uid: str) -> bool:
    from .consents import state
    return state(db, uid)["face"]["accepted"]


def mine(db: Session, uid: str) -> dict | None: r = db.get(M.KV, (K.NS, uid)); return r.value if r else None


def rough(h: str) -> str:
    """A colour in steps of 8: near enough to look right, and no longer the exact measure of one skin."""
    return "#" + "".join(f"{min(248, round(int(h[i:i + 2], 16) / 8) * 8):02X}" for i in (1, 3, 5))


def withdrawn(db: Session, uid: str) -> bool:
    """The person took the agreement back: the avatar that came from their photos goes. One made only by hand stays."""
    if (v := mine(db, uid)) and v.get("made") == "photo": db.execute(delete(M.KV).where(M.KV.ns == K.NS, M.KV.key == uid)); return True
    return False


@router.get("/me/avatar")
def get_mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    ready(db, u); wear = value(db, u, "wear"); v = mine(db, u.id)
    return {"mine": v, "agreed": agreed(db, u.id), "photos": value(db, u, "photos"), "styles": value(db, u, "styles") or ["Soft"], "levels": value(db, u, "levels") or ["light"], "keepDays": value(db, u, "keepDays"),
            "clothes": WEAR["clothes"] if wear else [c for c in WEAR["clothes"] if not c["festival"]], "grounds": WEAR["grounds"] if wear else [g for g in WEAR["grounds"] if not g["festival"]]}


@router.put("/me/avatar")
def keep(b: AvatarIn, u: M.User = Depends(write_limit("pref")), db: Session = Depends(get_db)):
    ready(db, u); old = mine(db, u.id) or {}; r = b.recipe.model_dump()
    # an avatar that came from photos keeps saying so, whatever is changed by hand later
    made = "photo" if b.made == "photo" or old.get("made") == "photo" else "hand"
    if b.made == "photo":
        if not b.own: raise HTTPException(400, "Please say that it is your own face")
        if not b.quality: raise HTTPException(400, "The report about the photos is missing")
        if b.quality.photos > value(db, u, "photos"): raise HTTPException(400, "Too many photos")
    if made == "photo" and not agreed(db, u.id): raise HTTPException(403, "First agree that your photos may be looked at on your phone")
    if r["style"] not in (value(db, u, "styles") or ["Soft"]): raise HTTPException(400, "This style is not offered")
    if K.LEVELS[b.level - 1] not in (value(db, u, "levels") or ["light"]): raise HTTPException(400, "This is not offered")
    offered = get_mine(u, db)
    for k, l in (("clothes", offered["clothes"]), ("ground", offered["grounds"])):
        if (w := getattr(b.wear, k)) and w not in {x["id"] for x in l}: raise HTTPException(400, "This is not in the list")
    for k in ("skin", "hairColour", "lips", "eyes", "cloth"): r[k] = rough(r[k])
    now = M.now_ms(); v = {"recipe": r, "wear": b.wear.model_dump(), "level": b.level, "made": made, "quality": b.quality.model_dump() if b.quality and b.made == "photo" else old.get("quality"), "at": now, "used": now}
    kv_put(db, K.NS, u.id, v); db.commit(); return {"mine": v}


@router.post("/me/avatar/used")
def used(u: M.User = Depends(write_limit("pref")), db: Session = Depends(get_db)):
    ready(db, u); v = mine(db, u.id)
    if not v: raise HTTPException(404, "You have no avatar yet")
    kv_put(db, K.NS, u.id, {**v, "used": M.now_ms()}); db.commit(); return {"ok": True}


@router.delete("/me/avatar")
def remove(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    n = db.execute(delete(M.KV).where(M.KV.ns == K.NS, M.KV.key == u.id)).rowcount; db.commit(); return {"deleted": bool(n)}


@router.get("/me/avatar/export")
def export(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not (v := mine(db, u.id)): raise HTTPException(404, "You have no avatar yet")
    return JSONResponse({"what": "Your own avatar: steps, colours and choices. No photo is kept.", **v}, headers={"Content-Disposition": 'attachment; filename="my-avatar.json"', "Cache-Control": "private, no-store"})


@router.get("/admin/my-avatar")
def counts(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    """How many, and nothing about anyone."""
    from . import engine_packs as EP
    by = {"photo": 0, "hand": 0}; total = 0
    for (v,) in db.execute(select(M.KV.value["made"].as_string()).where(M.KV.ns == K.NS)): total += 1; by[v if v in by else "hand"] += 1
    return {"total": total, "fromPhotos": by["photo"], "byHand": by["hand"], "files": all(EP.wanted(db, p) and EP.here(p) for p in ("eye", "face"))}


_last = 0.0
def sweep(db: Session) -> int:
    """About once an hour: avatars nobody used for the admin's number of days go."""
    global _last
    if time.monotonic() - _last < 3600 and _last: return 0
    _last = time.monotonic(); return tidy(db)


def tidy(db: Session) -> int:
    from .kvutil import kv_ms
    n = 0; now = M.now_ms()
    for key, at in db.execute(select(M.KV.key, kv_ms("used")).where(M.KV.ns == K.NS, kv_ms("used") < now - 30 * DAY).limit(5000)).all():
        if (at or 0) < now - int(value(db, db.get(M.User, key), "keepDays") or 365) * DAY: n += db.execute(delete(M.KV).where(M.KV.ns == K.NS, M.KV.key == key)).rowcount
    db.commit(); return n
