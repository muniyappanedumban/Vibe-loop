"""Town wall (features.townWall, OFF; owner yes 26 Dec 2026, engine 16): one picture that a whole town makes together. Everybody puts a few coloured tiles on it each day; when the day of the
wall is over, it is kept in the gallery and a new one can begin. Staff start a wall for a town, a state or everybody, choose its size, its colours and its end, and can wipe a corner.
  GET /wall               the wall that is open for me: size, tiles, my tiles left today · GET /wall/{w} one of the gallery
  PUT /wall/{w} {x, y, c} one tile · GET /wall/{w}/since?at= what changed (the page asks while it is on the screen)
  Staff (content): GET|POST /admin/walls · PUT /admin/walls/{w} {ends?, state?} · POST /admin/walls/{w}/wipe {x, y, w, h, reason}
No name is ever shown on a tile. Who put a tile is kept only while the wall is open, so that staff can wipe one person's rude drawing; then it goes.
KV wall {w} {title, where, size, colours, day, starts, ends, state, tiles: text of size² letters, at}; walltile {w}:{x}.{y} {by, at, c}; wallday {uid} the day's count."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from . import models as M, near_base as N
from .db import get_db
from .kvutil import kv_lock, kv_ms
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

KEY, NS, TILE = "townWall", "wall", "walltile"
INK = "abcdefghijklmnop"      # sixteen colours, '.' is an empty tile
router = APIRouter(tags=["town-wall"])


def _fits(u: M.User, where: str) -> bool:
    """"" everybody, "TN" a state, "TN|salem" a town."""
    if not where: return True
    st, _, city = where.partition("|"); return (u.state or "").upper() == st and (not city or N.norm(u.city) == city)

def _day(db: Session, u: M.User) -> tuple[int, int]:
    """(tiles left today, tiles each day)."""
    most = N.count(db, u, "limits.wallTilesDay", 10, 1, 500); v = N.get(db, "wallday", u.id); return max(0, most - (v.get("n", 0) if v.get("day") == N.today() else 0)), most

def _j(db: Session, u: M.User, r: M.KV) -> dict:
    v = r.value; left, most = _day(db, u); on = v["state"] == "open" and v["ends"] > M.now_ms()
    return {"id": r.key, "title": v["title"], "where": v["where"], "size": v["size"], "colours": v["colours"], "ends": v["ends"], "open": on, "tiles": v["tiles"], "at": v["at"], "left": left if on else 0, "each": most, "done": sum(c != "." for c in v["tiles"])}

@router.get("/wall")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    N.need(db, u, KEY); rows = [r for r in db.scalars(select(M.KV).where(M.KV.ns == NS).order_by(kv_ms("ends").desc()).limit(200)) if _fits(u, r.value["where"]) and r.value["state"] != "off"]; now = M.now_ms()
    live = sorted((r for r in rows if r.value["state"] == "open" and r.value["ends"] > now), key=lambda r: -len(r.value["where"]))      # the wall of my town comes before the one for everybody
    return {"wall": _j(db, u, live[0]) if live else None, "others": [{"id": r.key, "title": r.value["title"]} for r in live[1:]],
            "gallery": [{"id": r.key, "title": r.value["title"], "ends": r.value["ends"], "size": r.value["size"], "colours": r.value["colours"], "tiles": r.value["tiles"]} for r in rows if r.value["ends"] <= now][:12]}

def _get(db: Session, u: M.User, w: str) -> M.KV:
    N.need(db, u, KEY); r = db.get(M.KV, (NS, w[:40]))
    if not r or r.value["state"] == "off" or not _fits(u, r.value["where"]): raise HTTPException(404, "Not found")
    return r

@router.get("/wall/{w}")
def one(w: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _j(db, u, _get(db, u, w))

@router.get("/wall/{w}/since")
def since(w: str, at: int = Query(ge=0), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = _get(db, u, w); rows = db.scalars(select(M.KV).where(M.KV.ns == TILE, M.KV.key.startswith(f"{r.key}:", autoescape=True), kv_ms("at") > at).order_by(kv_ms("at")).limit(2001)).all() if r.value["at"] > at else []
    if len(rows) > 2000: return {"all": r.value["tiles"], "at": r.value["at"], "tiles": []}
    return {"at": rows[-1].value["at"] if rows else at, "tiles": [[*map(int, x.key.split(":", 1)[1].split(".")), x.value["c"]] for x in rows]}

class TileIn(BaseModel): x: int = Field(ge=0, le=199); y: int = Field(ge=0, le=199); c: str = Field(pattern=r"^[a-p.]$")

@router.put("/wall/{w}")
def put(w: str, b: TileIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    r = _get(db, u, w); n = r.value["size"]
    if b.x >= n or b.y >= n or (b.c != "." and INK.index(b.c) >= len(r.value["colours"])): raise HTTPException(422, "This tile is not on the wall")
    if r.value["state"] != "open" or r.value["ends"] <= M.now_ms(): raise HTTPException(409, "This wall is finished")
    N.once_more(db, "wallday", u.id, N.count(db, u, "limits.wallTilesDay", 10, 1, 500), "Your tiles for today are on the wall. New ones come tomorrow")
    r = kv_lock(db, NS, r.key, {}); v = dict(r.value); i = b.y * n + b.x; now = max(M.now_ms(), v["at"] + 1)
    if v["tiles"][i] == b.c: db.rollback(); return {"at": v["at"], "left": _day(db, u)[0]}      # the same colour again costs nothing
    r.value = {**v, "tiles": v["tiles"][:i] + b.c + v["tiles"][i + 1:], "at": now}; db.merge(M.KV(ns=TILE, key=f"{r.key}:{b.x}.{b.y}", value={"by": u.id, "at": now, "c": b.c})); db.commit()
    return {"at": now, "left": _day(db, u)[0]}


# ---------------------------------------------------------------- staff
COLOURS = ["#1B1B1F", "#FFFFFF", "#E5484D", "#F76B15", "#FFC53D", "#46A758", "#12A594", "#0090FF", "#3E63DD", "#8E4EC6", "#E93D82", "#AD7F58", "#8D8D93", "#FFD8C2", "#B5E3C8", "#BFD6FF"]
class WallIn(BaseModel):
    title: str = Field(min_length=3, max_length=60); state: str = Field("", max_length=4); city: str = Field("", max_length=60); size: int = Field(48, ge=16, le=120); days: int = Field(7, ge=1, le=60)
    colours: list[str] = Field(default_factory=lambda: list(COLOURS), min_length=2, max_length=16); reason: str = Field(min_length=5, max_length=200)

@router.get("/admin/walls")
def admin_list(a: M.User = Depends(perm("content.read")), db: Session = Depends(get_db)):
    return {"colours": COLOURS, "items": [{"id": r.key, **{k: r.value[k] for k in ("title", "where", "size", "colours", "ends", "state", "tiles", "at")}, "live": r.value["state"] == "open" and r.value["ends"] > M.now_ms()} for r in db.scalars(select(M.KV).where(M.KV.ns == NS).order_by(kv_ms("ends").desc()).limit(100))]}

@router.post("/admin/walls")
def admin_new(b: WallIn, a: M.User = Depends(perm("content.write")), db: Session = Depends(get_db)):
    import re
    if any(not re.fullmatch(r"#[0-9A-Fa-f]{6}", c) for c in b.colours): raise HTTPException(422, "A colour looks like #E5484D")
    if b.city.strip() and not b.state.strip(): raise HTTPException(422, "A town needs its state")
    now = M.now_ms(); w = M.nid("wl"); where = b.state.strip().upper() + (f"|{N.norm(b.city)}" if b.city.strip() else "")
    db.add(M.KV(ns=NS, key=w, value={"title": b.title.strip(), "where": where, "size": b.size, "colours": b.colours, "starts": now, "ends": now + b.days * N.DAY, "state": "open", "tiles": "." * b.size ** 2, "at": now}))
    audit(db, a.handle, "wall.new", f"{w} {b.title}: {b.reason}"[:300]); db.commit(); return {"id": w}

class WallPut(BaseModel): ends: int | None = None; state: str | None = Field(None, pattern="^(open|off)$"); reason: str = Field(min_length=5, max_length=200)

@router.put("/admin/walls/{w}")
def admin_put(w: str, b: WallPut, a: M.User = Depends(perm("content.write")), db: Session = Depends(get_db)):
    r = kv_lock(db, NS, w[:40], {})
    if not r.value: db.rollback(); raise HTTPException(404, "Not found")
    r.value = {**r.value, **({"ends": b.ends} if b.ends is not None else {}), **({"state": b.state} if b.state else {})}; audit(db, a.handle, "wall.change", f"{w}: {b.reason}"[:300]); db.commit(); return {"ok": True}

class WipeIn(BaseModel): x: int = Field(ge=0, le=199); y: int = Field(ge=0, le=199); w: int = Field(ge=1, le=200); h: int = Field(ge=1, le=200); person: bool = False; reason: str = Field(min_length=5, max_length=200)

@router.post("/admin/walls/{w}/wipe")
def admin_wipe(w: str, b: WipeIn, a: M.User = Depends(perm("content.write")), db: Session = Depends(get_db)):
    """Empties a corner. person: also every other tile of the people who drew there, on this wall."""
    r = kv_lock(db, NS, w[:40], {})
    if not r.value: db.rollback(); raise HTTPException(404, "Not found")
    v = dict(r.value); n = v["size"]; t = list(v["tiles"]); now = max(M.now_ms(), v["at"] + 1); spots = {(x, y) for x in range(b.x, min(n, b.x + b.w)) for y in range(b.y, min(n, b.y + b.h))}
    rows = {tuple(map(int, x.key.split(":", 1)[1].split("."))): x for x in N.many(db, TILE, f"{r.key}:")}
    if b.person: who = {rows[s].value["by"] for s in spots if s in rows and rows[s].value.get("by")}; spots |= {s for s, x in rows.items() if x.value.get("by") in who}
    k = 0
    for x, y in spots:
        if t[y * n + x] != ".": t[y * n + x] = "."; k += 1
        if (x, y) in rows: rows[(x, y)].value = {"by": "", "at": now, "c": "."}
    r.value = {**v, "tiles": "".join(t), "at": now}; audit(db, a.handle, "wall.wipe", f"{w} {k} tiles: {b.reason}"[:300]); db.commit(); return {"wiped": k}

def sweep(db: Session) -> int:
    """When a wall is over, who put which tile goes; the picture stays in the gallery."""
    n = 0
    for w in list(db.scalars(select(M.KV.key).where(M.KV.ns == NS, kv_ms("ends") < M.now_ms() - N.DAY))): n += db.execute(delete(M.KV).where(M.KV.ns == TILE, M.KV.key.startswith(f"{w}:", autoescape=True))).rowcount
    db.commit(); return n

def _report_target():
    """The report says which row and column. Nobody is named behind a tile: staff look at the wall on its own page and empty that corner there."""
    from .routes_speakup import register_target
    def visible(db, u, w): r = db.get(M.KV, (NS, w[:40])); return bool(r and r.value["state"] != "off" and _fits(u, r.value["where"]))
    register_target("wall", info=lambda db, w: {"label": f"Town wall: {v['title']}. Look and clean it in Admin, Town walls", "userId": None} if (v := N.get(db, NS, w)) else None, visible=visible)
_report_target()
