"""Game maker (features.gameMaker, OFF; owner yes 26 Dec 2026, engine 25): a person makes a small game without code (catch, jump, tap fast, quiz race), with drawn figures or their own photos,
and shares it in a chat or on Glow. Plays on top of the games that exist (chatGames); the rounds run on the phone (mobile/src/engines/play.ts), here are only the game's own words and pictures.
  GET|POST /games/made · GET|DELETE /games/made/{id} · POST /games/made/{id}/score {points} · POST /games/made/{id}/post {audience}
  Staff: GET|PUT /admin/made-games/settings {kinds, review} · GET /admin/made-games?state= · POST /admin/made-games/{id} {ok, note}
Whoever has the game's id may play it; a list of all games exists only for staff. A post for everybody waits for a yes of our staff while `review` is on.
Points come from the phone and can be made up, so nothing is ever won with them; the table shows the person, the maker and the person's friends, nobody else.
KV madegame {id} {by, title, kind, hero, thing, bad, look, speed, secs, asks, at, state, public, plays}; madegamescore {id}:{uid} {by, best, at}; madegamecfg cfg."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from . import models as M, near_base as N
from .db import get_db
from .kvutil import kv_lock, kv_ms, kv_put
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

KEY, NS, SC, CFG = "gameMaker", "madegame", "madegamescore", "madegamecfg"
KINDS = {"catch": "Catch what falls", "jump": "Jump over it", "tap": "Tap fast", "quiz": "Quiz race"}
FIGURES = ("star", "heart", "ball", "mango", "diya", "auto", "elephant", "peacock", "kite", "coconut", "lotus", "drum", "cat", "dog", "fish", "cloud", "stone", "cactus", "cracker", "ghost")
LOOKS = ("dawn", "beach", "night", "field", "city", "paper")
router = APIRouter(tags=["made-games"])


def cfg(db: Session) -> dict: v = N.get(db, CFG, "cfg"); return {"kinds": [k for k in KINDS if k in (v.get("kinds") or KINDS)], "review": v.get("review", True) is True}
def _on(db: Session, u: M.User) -> None: N.need(db, u, "chatGames"); N.need(db, u, KEY)

class Ask(BaseModel): q: str = Field(min_length=3, max_length=140); options: list[str] = Field(min_length=2, max_length=4); right: int = Field(ge=0, le=3)
class GameIn(BaseModel):
    title: str = Field(min_length=2, max_length=40); kind: Literal["catch", "jump", "tap", "quiz"]; hero: str = Field(max_length=200); thing: str = Field("star", max_length=200); bad: str = Field("stone", max_length=200)
    look: Literal["dawn", "beach", "night", "field", "city", "paper"] = "dawn"; speed: int = Field(2, ge=1, le=3); secs: int = Field(30, ge=15, le=90); asks: list[Ask] = Field(default_factory=list, max_length=10); peopleSaidYes: bool = False

def _figure(db: Session, u: M.User, v: str) -> str:
    """A drawn figure by name, or the person's own uploaded photo."""
    if v in FIGURES: return v
    from .town_common import own_file
    if own_file(db, u, v).kind != "image": raise HTTPException(400, "Only a photo can be a figure")
    return v.split("?")[0]

def _j(db: Session, u: M.User, i: str, v: dict) -> dict:
    return {"id": i, **{k: v[k] for k in ("title", "kind", "hero", "thing", "bad", "look", "speed", "secs", "asks", "at", "plays")}, "kindName": KINDS[v["kind"]], "by": N.person(db, v["by"]), "mine": v["by"] == u.id, "state": v["state"] if v["by"] == u.id else "open", "note": v.get("note") if v["by"] == u.id else None}

def _get(db: Session, u: M.User, i: str) -> dict:
    from .leaving import blocked_between, gone_for
    v = N.get(db, NS, i)
    if not v or v["by"] != u.id and (v["state"] == "off" or gone_for(u, db.get(M.User, v["by"])) or blocked_between(db, u.id, v["by"])): raise HTTPException(404, "Not found")
    return v

@router.get("/games/made")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); c = cfg(db)
    return {"kinds": [{"id": k, "name": KINDS[k]} for k in c["kinds"]], "figures": list(FIGURES), "looks": list(LOOKS), "review": c["review"], "items": [_j(db, u, r.key, r.value) for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["by"].as_string() == u.id).order_by(kv_ms("at").desc()).limit(50))]}

@router.post("/games/made")
def make(b: GameIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    _on(db, u)
    if b.kind not in cfg(db)["kinds"]: raise HTTPException(422, "This kind of game is not open now")
    title = N.words(b.title, 2); asks = [{"q": N.words(a.q, 3), "options": [N.words(o) for o in a.options], "right": a.right} for a in b.asks]
    if b.kind == "quiz" and len(asks) < 3: raise HTTPException(422, "Write three questions or more")
    if any(a["right"] >= len(a["options"]) or len({N.norm(o) for o in a["options"]}) < len(a["options"]) for a in asks): raise HTTPException(422, "Each question needs different answers, and one of them right")
    pics = [_figure(db, u, x) for x in (b.hero, b.thing, b.bad)]
    if any(p not in FIGURES for p in pics) and not b.peopleSaidYes: raise HTTPException(422, "Ask the people in the photos first, then say so here")
    from .safety_rules import check
    check(db, u, "glow", " ".join([title, *(a["q"] for a in asks), *(o for a in asks for o in a["options"])]), [], "post")
    if len(N.rows(db, NS, "by", u.id, 200)) >= (most := N.count(db, u, "limits.madeGames", 20, 1, 200)): raise HTTPException(409, f"You can keep {most} games. Take one away first")
    i = M.nid("mg"); db.add(M.KV(ns=NS, key=i, value={"by": u.id, "title": title, "kind": b.kind, "hero": pics[0], "thing": pics[1], "bad": pics[2], "look": b.look, "speed": b.speed, "secs": b.secs, "asks": asks if b.kind == "quiz" else [], "at": M.now_ms(), "state": "open", "public": False, "plays": 0}))
    audit(db, u.handle, "game.made", i); db.commit(); return _j(db, u, i, N.get(db, NS, i))

@router.get("/games/made/{i}")
def one(i: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); return {**_j(db, u, i, v := _get(db, u, i)), "table": table(db, u, i, v)}

def table(db: Session, u: M.User, i: str, v: dict) -> list[dict]:
    from .leaving import blocked_between, gone_for
    ids = {u.id, v["by"], *db.scalars(select(M.Friend.friend_id).where(M.Friend.user_id == u.id))}; out = []
    for r in db.scalars(select(M.KV).where(M.KV.ns == SC, M.KV.key.in_([f"{i}:{x}" for x in ids]))):
        o = db.get(M.User, r.value["by"])
        if o and (o.id == u.id or not gone_for(u, o) and not blocked_between(db, u.id, o.id)): out.append({"who": N.person(db, o.id), "best": r.value["best"], "me": o.id == u.id})
    return sorted(out, key=lambda x: -x["best"])[:20]

@router.delete("/games/made/{i}")
def take_away(i: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    v = N.get(db, NS, i)
    if not v or v["by"] != u.id: raise HTTPException(404, "Not found")
    db.execute(delete(M.KV).where(M.KV.ns == SC, M.KV.key.startswith(f"{i}:", autoescape=True))); db.execute(delete(M.KV).where(M.KV.ns == NS, M.KV.key == i)); db.commit(); return {"ok": True}

class ScoreIn(BaseModel): points: int = Field(ge=0, le=9999)

@router.post("/games/made/{i}/score")
def score(i: str, b: ScoreIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    _on(db, u); _get(db, u, i); r = kv_lock(db, SC, f"{i}:{u.id}", {}); best = max(b.points, (r.value or {}).get("best", 0)); new = b.points > (r.value or {}).get("best", -1); r.value = {"by": u.id, "best": best, "at": M.now_ms()}
    g = kv_lock(db, NS, i, {}); g.value = {**g.value, "plays": g.value.get("plays", 0) + 1}; db.commit()
    return {"best": best, "new": new, "table": table(db, u, i, g.value)}

class PostIn(BaseModel): audience: Literal["circle", "public"] = "circle"

@router.post("/games/made/{i}/post")
def post(i: str, b: PostIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    """One Drop with the game in it. For everybody only after a yes of our staff, while the review is on."""
    _on(db, u); r = kv_lock(db, NS, i, {}); v = dict(r.value or {})
    if not v or v["by"] != u.id: db.rollback(); raise HTTPException(404, "Not found")
    if b.audience == "public" and cfg(db)["review"] and not v["public"]:
        if v["state"] == "off": raise HTTPException(409, "This game was not allowed for everybody")
        r.value = {**v, "state": "wait"}; db.commit(); return {"id": None, "waits": True}
    p = M.Post(author_id=u.id, kind="thought", text=v["title"], audience=b.audience, canvas={"madeGame": {"id": i, **{k: v[k] for k in ("title", "kind", "hero", "thing", "look")}}}); db.add(p); db.commit(); return {"id": p.id, "waits": False}


# ---------------------------------------------------------------- staff
class CfgIn(BaseModel): kinds: list[str] = Field(min_length=1, max_length=8); review: bool; reason: str = Field(min_length=5, max_length=200)

@router.get("/admin/made-games/settings")
def settings(a: M.User = Depends(perm("moderation.read")), db: Session = Depends(get_db)): return {**cfg(db), "all": [{"id": k, "name": n} for k, n in KINDS.items()]}

@router.put("/admin/made-games/settings")
def set_settings(b: CfgIn, a: M.User = Depends(perm("moderation.write")), db: Session = Depends(get_db)):
    if bad := [k for k in b.kinds if k not in KINDS]: raise HTTPException(422, f"Unknown kind: {bad[0][:20]}")
    kv_put(db, CFG, "cfg", {"kinds": b.kinds, "review": b.review}); audit(db, a.handle, "games.settings", b.reason); db.commit(); return settings(a, db)

@router.get("/admin/made-games")
def admin_list(state: str = Query("wait", pattern="^(wait|open|off)$"), a: M.User = Depends(perm("moderation.read")), db: Session = Depends(get_db)):
    from .routes_addons import who
    return {"items": [{"id": r.key, "by": who(db, r.value["by"]), **{k: r.value.get(k) for k in ("title", "kind", "hero", "thing", "bad", "asks", "plays", "at", "state", "public", "note")}} for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["state"].as_string() == state).order_by(kv_ms("at").desc()).limit(200))]}

class DecideIn(BaseModel): ok: bool; note: str = Field(min_length=3, max_length=200)

@router.post("/admin/made-games/{i}")
def decide(i: str, b: DecideIn, a: M.User = Depends(perm("moderation.write")), db: Session = Depends(get_db)):
    r = kv_lock(db, NS, i[:40], {})
    if not r.value: db.rollback(); raise HTTPException(404, "Not found")
    v = r.value = {**r.value, "state": "open" if b.ok else "off", "public": b.ok, "note": b.note}; audit(db, a.handle, "games.decided", f"{i} {'yes' if b.ok else 'no'}: {b.note}"); db.commit()
    N.tell(v["by"], "Your game is allowed for everybody" if b.ok else "Your game was not allowed", b.note, "GameMaker", {"id": i}); return {"state": v["state"]}

def _report_target():
    """A game can be reported from its own page; staff take it down from the report, and its maker can appeal."""
    from .routes_speakup import register_target
    def info(db, i): v = N.get(db, NS, i); return {"label": f"Game: {v['title']}", "userId": v["by"], "hidden": v["state"] == "off"} if v else None
    def visible(db, u, i):
        try: return bool(_get(db, u, i))
        except HTTPException: return False
    def remove(db, i):
        r = kv_lock(db, NS, i[:40], {})
        if not r.value: return None
        r.value = {**r.value, "state": "off", "public": False, "note": "Taken down after a report"}; return f"took down the game {i}"
    register_target("madegame", others_only=True, keep=True, info=info, visible=visible, remove=remove)
_report_target()
