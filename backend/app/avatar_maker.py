"""R164 avatar maker (tab vibeloop6): a drawn avatar made from parts, drawn on the server as a PNG with Pillow (no outside service, no cost).
features.avatarMaker (strict OFF; per user / place / account / plan through the usual layers). The spec is checked part by part; nothing the
person types is drawn, so the picture can't carry words. The PNG is private like any upload; the app then sets it as the photo. Unused ones are tidied (_tidy)."""
import hashlib, io, os, secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user
from .ratelimit import write_limit

router = APIRouter(tags=["avatar"])
SKIN = ["#F6D7C3", "#EBC0A0", "#D9A07A", "#B97E56", "#8D5B3B", "#5E3A25"]
HAIR = ["#1B1B1B", "#4A2F1D", "#7A4B2A", "#B8863B", "#9C9C9C", "#6D28D9"]
BG = ["#173B66", "#0E7C86", "#6D28D9", "#E5484D", "#FFB020", "#2FB67C"]
SIZE = 512


class Spec(BaseModel):
    skin: int = 0; hair: Literal["none", "short", "long", "bun", "curly"] = "short"; hairColour: int = 0
    eyes: Literal["dots", "smile", "wide"] = "dots"; mouth: Literal["smile", "flat", "grin"] = "smile"
    extra: Literal["none", "glasses", "bindi", "beard"] = "none"; bg: int = 0
    model_config = {"extra": "forbid"}


def _pick(xs: list, i: int, what: str) -> str:
    if not 0 <= i < len(xs): raise HTTPException(400, f"Unknown {what}")
    return xs[i]


def draw(s: Spec) -> bytes:
    """The PNG for a spec. The same spec always gives the same picture."""
    from PIL import Image, ImageDraw
    skin, hair, bg = _pick(SKIN, s.skin, "skin tone"), _pick(HAIR, s.hairColour, "hair colour"), _pick(BG, s.bg, "background")
    im = Image.new("RGB", (SIZE, SIZE), bg); d = ImageDraw.Draw(im); c = SIZE // 2
    if s.hair == "long": d.rounded_rectangle((c - 150, c - 150, c + 150, c + 210), 80, fill=hair)
    if s.hair == "bun": d.ellipse((c - 55, c - 225, c + 55, c - 115), fill=hair)
    d.ellipse((c - 130, c - 140, c + 130, c + 150), fill=skin)                                   # face
    if s.hair in ("short", "long", "bun"): d.chord((c - 135, c - 150, c + 135, c - 20), 180, 360, fill=hair)
    if s.hair == "curly":
        for k in range(-120, 121, 40): d.ellipse((c + k - 38, c - 175, c + k + 38, c - 95), fill=hair)
    ey = c - 15
    for x in (c - 50, c + 50):
        if s.eyes == "dots": d.ellipse((x - 12, ey - 12, x + 12, ey + 12), fill="#1B1B1B")
        elif s.eyes == "wide": d.ellipse((x - 20, ey - 20, x + 20, ey + 20), fill="#FFFFFF"); d.ellipse((x - 9, ey - 9, x + 9, ey + 9), fill="#1B1B1B")
        else: d.arc((x - 18, ey - 12, x + 18, ey + 14), 200, 340, fill="#1B1B1B", width=7)
    if s.extra == "glasses":
        for x in (c - 50, c + 50): d.ellipse((x - 32, ey - 30, x + 32, ey + 30), outline="#1B1B1B", width=7)
        d.line((c - 18, ey, c + 18, ey), fill="#1B1B1B", width=7)
    if s.extra == "bindi": d.ellipse((c - 9, c - 75, c + 9, c - 57), fill="#C81E3A")
    if s.extra == "beard": d.chord((c - 120, c - 10, c + 120, c + 160), 0, 180, fill=hair)
    my = c + 60
    if s.mouth == "smile": d.arc((c - 45, my - 30, c + 45, my + 25), 20, 160, fill="#7A2E2E", width=8)
    elif s.mouth == "grin": d.chord((c - 50, my - 25, c + 50, my + 35), 0, 180, fill="#7A2E2E")
    else: d.line((c - 35, my + 5, c + 35, my + 5), fill="#7A2E2E", width=8)
    out = io.BytesIO(); im.save(out, "PNG", optimize=True); return out.getvalue()


# ---------- 3D people (features.avatarPeople, OFF; needs avatarMaker). Invented people made with tools/people3d; recipes, source and licence: assets/people/CREDITS.md and assets.json ----------
from .user_app import AVATAR_PEOPLE as PEOPLE
_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "people")
def _file(pid: str) -> bytes:
    with open(os.path.join(_DIR, pid + ".webp"), "rb") as f: return f.read()
PICTURES = {i: _file(i) for i in PEOPLE}
MARK = hashlib.sha256(b"".join(hashlib.sha256(PICTURES[i]).digest() for i in PEOPLE)).hexdigest()[:12]


def approved(db: Session) -> set[str]:
    """The people whose rights record a reviewer approved and has not taken back; all of ours while the admin has switched that rule off."""
    from . import rights
    return set(PEOPLE) & rights.usable_ids(db, "avatar") if "avatar" in getattr(rights, "TYPES", ()) and rights.settings(db)["enforce"] else set(PEOPLE)


def offered(db: Session, u: M.User) -> list[str]:
    """The people the admin offers, the chosen one first."""
    from .user_app import setting
    on, first = setting(db, "defaults.avatar.people", u), setting(db, "defaults.avatar.peopleFirst", u); ids = [i for i in PEOPLE if i in (on or [])]
    ok = approved(db); ids = [i for i in ids if i in ok]
    return [i for i in ids if i == first] + [i for i in ids if i != first]


class PersonIn(BaseModel):
    person: str = Field(max_length=30); bg: int = 0
    model_config = {"extra": "forbid"}


def draw_person(p: PersonIn) -> bytes:
    from PIL import Image
    if p.person not in PICTURES: raise HTTPException(400, "Unknown person")
    im = Image.new("RGB", (SIZE, SIZE), _pick(BG, p.bg, "background")); who = Image.open(io.BytesIO(PICTURES[p.person])).convert("RGBA"); im.paste(who, (0, 0), who)
    out = io.BytesIO(); im.save(out, "PNG", optimize=True); return out.getvalue()


def _people(db: Session, u: M.User) -> list[str]:
    from .realtime import feature
    if not feature(db, u, "avatarMaker") or not feature(db, u, "avatarPeople"): raise HTTPException(404, "Not available")
    return offered(db, u)


@router.get("/me/avatar-maker/people")
def people(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return {"people": [{"id": i, "image": f"/avatar-people/{MARK}/{i}.webp"} for i in _people(db, u)]}


FLOWERS = {"marigold", "lotus", "hibiscus", "blossom", "tulip", "lily", "konna"}


def place_of(look: dict | None) -> str | None:
    """The place for moving people that fits a festival's own, confirmed day (festival_looks.current): lamps, flowers, lanterns, snow, or none. By what its look already shows; a quiet or serious day has none."""
    from .festival_looks import book
    if not look or not look.get("main"): return None
    x = book()["by"].get(look.get("id") or "") or look; scene, art = str(x.get("scene") or "").removeprefix("page:"), x.get("art")
    if x.get("calm") or scene in ("calm", "quiet", "none"): return None
    if scene == "snowlights" or art == "snowflake": return "Snow"
    if scene in ("lantern", "lanterns", "starpaper", "greenlight", "geostar"): return "Lanterns"
    if "lamp" in scene or scene in ("diya", "candles") or x.get("fall") == "diyas" or art in ("diya", "candle"): return "Lamps"
    return "Flowers" if x.get("fall") == "petals" or art in FLOWERS else None


@router.get("/me/avatar-maker/moves")
def moves(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """For the page of moving people (features.avatarMove): who and which movements the admin offers, for one and for two, and whether the person's own avatar and voice may be used, and the place that fits today when it is a festival of theirs (it is only offered first). What somebody makes with them never comes here."""
    from .realtime import feature
    from .adult import is_known_adult
    from .festival_looks import current
    from .user_app import AVATAR_DUO, AVATAR_MOVES, setting
    if not feature(db, u, "avatarMove"): raise HTTPException(404, "Not available")
    ids = _people(db, u); on = setting(db, "defaults.avatar.moves", u) or []; own = setting(db, "defaults.avatar.moveOwn", u) is True and feature(db, u, "myAvatar") and is_known_adult(u)      # the recipe itself: GET /me/avatar, with its own rules
    look = current(db, u); place = place_of(look)
    return {"people": [{"id": i, "image": f"/avatar-people/{MARK}/{i}.webp"} for i in ids], "moves": [m for m in AVATAR_MOVES if m in on],
            "two": [m for m in AVATAR_DUO if m in (setting(db, "defaults.avatar.moveTwo", u) or [])] if len(ids) > 1 else [], "own": own, "sound": setting(db, "defaults.avatar.moveSound", u) is True, "place": {"name": place, "festival": look["name"]} if place else None}


@router.get("/avatar-people/{mark}/{pid}.webp")
def person_picture(mark: str, pid: str, db: Session = Depends(get_db)):
    """The picture itself, see-through: like a font it says nothing about anybody, so it needs no sign-in. The name is looked up in a list, never on the disk, and only an approved person is given; kept for a day, so one that is taken back goes."""
    if mark != MARK or pid not in PICTURES or pid not in approved(db): raise HTTPException(404, "Not available")
    return Response(PICTURES[pid], media_type="image/webp", headers={"cache-control": "public, max-age=86400", "x-content-type-options": "nosniff"})


@router.post("/me/avatar-maker/person")
def make_person(p: PersonIn, u: M.User = Depends(write_limit("search")), db: Session = Depends(get_db)):
    if p.person not in _people(db, u): raise HTTPException(400, "Unknown person")
    return _keep(db, u, draw_person(p))


KEEP = 3   # made but not used: the newest few stay (a person may go back to one), older ones go


def _tidy(db: Session, u: M.User, new: str):
    """Avatars made earlier that are neither photo: only the newest KEEP stay, so pressing again and again leaves nothing behind."""
    from sqlalchemy import select
    used = {(x or "").split("/")[-1].split(".")[0] for x in (u.avatar_social, u.avatar_chat)}
    old = db.scalars(select(M.MediaFile).where(M.MediaFile.owner_id == u.id, M.MediaFile.name == "avatar.png", M.MediaFile.id != new).order_by(M.MediaFile.at.desc())).all()
    gone = [f for f in old if f.id not in used][KEEP - 1:]
    for f in gone: db.delete(f)
    if gone:
        from . import storage; storage.erase([f"{f.id}.png" for f in gone], db)   # the local copy and, with S3, the object


def _keep(db: Session, u: M.User, png: bytes) -> dict:
    """Stores the finished picture as the person's own private file."""
    from .render import media_dir
    mid = secrets.token_hex(12); path = os.path.join(media_dir(), f"{mid}.png")
    with open(path, "wb") as f: f.write(png)
    db.add(M.MediaFile(id=mid, owner_id=u.id, mime="image/png", size=len(png), kind="image", scan_status="clean", name="avatar.png"))   # private like any upload until it is the photo
    _tidy(db, u, mid); db.commit()
    from . import storage; storage.commit(path, f"{mid}.png", "image/png")   # s3 mode: the row first, then the bucket
    return {"url": f"/media/{mid}.png"}


@router.post("/me/avatar-maker")
def make(s: Spec, u: M.User = Depends(write_limit("search")), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "avatarMaker"): raise HTTPException(404, "Not available")
    return _keep(db, u, draw(s))


@router.post("/me/avatar-maker/preview")
def preview(s: Spec, u: M.User = Depends(write_limit("search")), db: Session = Depends(get_db)):
    """The picture as it would be, nothing saved."""
    from .realtime import feature
    if not feature(db, u, "avatarMaker"): raise HTTPException(404, "Not available")
    import base64
    return {"image": "data:image/png;base64," + base64.b64encode(draw(s)).decode()}
