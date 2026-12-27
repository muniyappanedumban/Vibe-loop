"""Travel ideas not built elsewhere (owner 21 Dec, vl3's rows taken by vibeloop8; all OFF, admin + per-person through travel.closed_by).
Already there, so not built again: ticket wallet = travelTickets, day planner = travelPlan, safe arrival = safe_arrival,
packing list = packingKits + rajiPacker, cost split = expenseCards, memory book = travelSheet, guide chat = shopHomeGuide.
New here: a language card per state (phrases our staff type), hidden gems from our own places, and a trip plan from a post's words.
No outside service, no model, nothing paid."""
import re
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from . import map_notes as MN
from . import travel as T
from .db import get_db
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["travel"])
NS = "travelphrases"
T.PARTS |= {"travelPhrases": "Language card: everyday words of a state, typed by our team (owner 21 Dec)",
            "travelGems": "Hidden gems: good places near you that few people saved yet, from our own map (owner 21 Dec)",
            "travelReelPlan": "Plan from a post: the places named in a post become your trip stops (owner 21 Dec)"}
for _k in ("travelPhrases", "travelGems", "travelReelPlan"): T.BASE["features"].setdefault(_k, False)
T.KEYS = ("travel", *T.PARTS)


class Phrase(BaseModel): en: str = Field(min_length=1, max_length=80); local: str = Field(min_length=1, max_length=120); say: str = Field("", max_length=120)
class PhrasesIn(BaseModel): phrases: list[Phrase] = Field(max_length=60)


def _state(s: str) -> str:
    s = " ".join(s.split()).lower()
    if not s or len(s) > 40: raise HTTPException(422, "Give a state name")
    return s


@router.get("/travel/phrases/{state}")
def phrases(state: str, side: T.Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    T._need(db, u, "travelPhrases", side); r = db.get(M.KV, (NS, _state(state)))
    return {"phrases": (r.value or {}).get("phrases", []) if r else []}   # the asked words are not sent back (a sweep may ask with a person's id)


@router.get("/admin/travel/phrases/{state}")
def phrases_admin(state: str, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, _state(state))); return {"phrases": (r.value or {}).get("phrases", []) if r else []}


@router.put("/admin/travel/phrases/{state}")
def phrases_put(state: str, b: PhrasesIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    k = _state(state); db.merge(M.KV(ns=NS, key=k, value={"phrases": [p.model_dump() for p in b.phrases], "by": a.id, "at": M.now_ms()}))
    audit(db, a.handle, "travel.phrases", f"{k}: {len(b.phrases)}"); db.commit(); return {"state": k, "count": len(b.phrases)}


@router.get("/travel/gems")
def gems(lat: float = Query(ge=-90, le=90), lng: float = Query(ge=-180, le=180), side: T.Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    T._need(db, u, "travelGems", side); P, S = T.TravelPlace, T.TravelSave; d = 0.15
    saved = select(func.lower(S.place).label("n"), func.count().label("c")).group_by(func.lower(S.place)).subquery()
    rows = db.execute(select(P, func.coalesce(saved.c.c, 0)).outerjoin(saved, saved.c.n == func.lower(P.name))
                      .where(P.lat.between(lat - d, lat + d), P.lng.between(lng - d, lng + d), P.kind.not_in({"area", *T.hidden_kinds(db, u, (side,))}), P.about != "")
                      .order_by(func.coalesce(saved.c.c, 0), P.name).limit(20)).all()
    return {"gems": [{"id": p.id, "name": p.name, "kind": p.kind, "lat": p.lat, "lng": p.lng, "about": p.about, "saves": int(c)} for p, c in rows if c < 5]}


class PostText(BaseModel): text: str = Field(min_length=1, max_length=4000)
WORDS = re.compile(r"[A-Za-z\u0900-\u0DFF][\w\u0900-\u0DFF'.-]*")


@router.post("/travel/plan-from-post")
def plan_from_post(b: PostText, side: T.Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The phone sends the words of a post the person is looking at; we find our own places named in them, in the order they come."""
    T._need(db, u, "travelReelPlan", side); w = WORDS.findall(b.text); grams = []
    for n in (3, 2, 1):
        grams += [" ".join(w[i:i + n]).lower().strip(".'-") for i in range(len(w) - n + 1)]
    grams = [g for g in dict.fromkeys(grams) if len(g) >= 4][:400]
    if not grams: return {"stops": []}
    P = T.TravelPlace; rows = db.scalars(select(P).where(func.lower(P.name).in_(grams), P.kind.not_in(T.hidden_kinds(db, u, (side,)))).limit(60)).all()
    low = b.text.lower(); seen, stops = set(), []
    for p in sorted(rows, key=lambda p: low.find(p.name.lower())):
        if p.name.lower() not in seen: seen.add(p.name.lower()); stops.append({"id": p.id, "name": p.name, "kind": p.kind, "lat": p.lat, "lng": p.lng})
    return {"stops": stops[:15]}


# ---------- trip story as a video (routeStoryVideo, OFF; needs routeStory too) ----------
# The server draws the moving line of the person's own trip story (map_notes.story_of rebuilds it from their posts) with Pillow and joins
# the pictures with ffmpeg through city3d.join. No map tiles, no model, nothing paid. A daily limit is an admin number (limits.routeStoryVideos).
from .config_resolver import BASE as _BASE  # noqa: E402
from .feature_registry import META as _META  # noqa: E402
_BASE["features"].setdefault("routeStoryVideo", False); _META["routeStoryVideo"] = ("glow", "vibeloop8", "privacy", ["routeStory"])
VW, VH, SEC = 720, 1280, 8


def frames(ts: dict, d: str, fps: int) -> int:
    import os
    from PIL import Image, ImageDraw
    from .city3d import _font
    st = ts["stops"]; la = [s["lat"] for s in st]; lo = [s["lng"] for s in st]
    a0, a1, o0, o1 = min(la), max(la), min(lo), max(lo); span = max(a1 - a0, o1 - o0, 0.01); m = 90
    xy = [(m + (s["lng"] - o0) / span * (VW - 2 * m), VH - 260 - (s["lat"] - a0) / span * (VH - 520)) for s in st]
    seg = [((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5 for (x1, y1), (x2, y2) in zip(xy, xy[1:])]; total = sum(seg) or 1
    big, small, n = _font(40), _font(26), SEC * fps; head = ts["title"] or f"{ts['km']} km · {len(st)} stops"
    for i in range(n):
        f = min(1.0, i / (n * 0.85)); left = f * total; pts = [xy[0]]; shown = 1
        for k, L in enumerate(seg):
            if left >= L: pts.append(xy[k + 1]); left -= L; shown = k + 2
            else:
                t = left / L if L else 0; pts.append((xy[k][0] + (xy[k + 1][0] - xy[k][0]) * t, xy[k][1] + (xy[k + 1][1] - xy[k][1]) * t)); break
        im = Image.new("RGB", (VW, VH), (14, 20, 38)); g = ImageDraw.Draw(im)
        g.line(xy, fill=(60, 72, 100), width=4); g.line(pts, fill=(255, 176, 64), width=8)
        for k, (x, y) in enumerate(xy[:shown]):
            g.ellipse((x - 10, y - 10, x + 10, y + 10), fill="white")
            if st[k].get("place"): g.text((x + 16, y - 14), st[k]["place"][:28], font=small, fill="white")
        x, y = pts[-1]; g.ellipse((x - 16, y - 16, x + 16, y + 16), fill=(255, 176, 64))
        g.text((40, 80), head[:40], font=big, fill="white"); g.text((40, VH - 140), f"{ts['days']} days · {ts['km']} km · {ts['mode']}", font=small, fill=(200, 210, 230))
        im.save(os.path.join(d, f"f{i:04d}.jpg"), quality=85)
    return n


@router.post("/me/route-story/video")
def route_video(body: MN.StoryIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    import base64, shutil, tempfile
    from .city3d import FPS, join
    from .user_app import setting
    MN._on(db, u, "routeStory"); MN._on(db, u, "routeStoryVideo")
    if body.kind != "loop": raise HTTPException(400, "The video is made from the loop map. Pick the loop map to save a video.")      # 27 Dec: the timeline kinds are drawn in the app only
    ts = MN.story_of(db, u, body)
    day = M.now_ms() // 86_400_000; key = f"{u.id}:{day}"; used = (db.get(M.KV, ("tripvideo", key)) or M.KV(value={})).value or {}
    most = int(setting(db, "limits.routeStoryVideos", u) or 3)
    if used.get("n", 0) >= most: raise HTTPException(429, f"You've made today's {most} trip videos. Please come back tomorrow.")
    d = tempfile.mkdtemp(prefix="tripvid")
    try: mp4 = join(d, frames(ts, d, FPS), [], None, None, (VW, VH))
    finally: shutil.rmtree(d, ignore_errors=True)
    db.merge(M.KV(ns="tripvideo", key=key, value={"n": used.get("n", 0) + 1})); db.commit()
    return {"mp4": base64.b64encode(mp4).decode(), "seconds": SEC, "left": max(0, most - used.get("n", 0) - 1)}
