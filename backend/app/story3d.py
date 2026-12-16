"""The 3D story (owner's yes 16 Dec 2026), a part of the Story maker (maker.py). features.story3d and story3dInvite, both OFF.

The phone draws the 3D places itself (mobile/src/lib/scene3d.ts, the engine of the 3D city) and the server joins the pictures into a video on the film path
of the map video (city3d.py). No model, no outside service, nothing bought. Words become a story by fixed rules on the phone; nothing is ever invented.
The admin decides everything here: each design on or off and who it is for (free, with a plan, free after an ad), each part, each place it can be used in,
what else is needed besides the title, videos a day and the longest one. Free ones a day, the price and the plans without a limit stand with the other
makers (maker.rules, tool "scene"). What is off is not sent to the app, and the server refuses it.
  GET  /maker/story/3d                        what is open for this person, their own choices and their stories
  PUT  /me/story3d {show, move, sound}         their own on and off
  POST /maker/story/3d/items                   keep one (a file of one's own, or only the words to go on with later)
  DELETE /maker/story/3d/items/{id}            with its invitation and all answers
  POST /maker/story/3d/items/{id}/invite       an invitation link {days, reply}; DELETE ends it; GET .../answers who comes
  GET  /invitation/{token}                     the guest's page (public site: never indexed, never cached); POST .../reply and .../report
  GET/PUT /admin/story3d · POST /admin/story3d/reports/{hash} {fine}"""
import datetime as dt
import hashlib, secrets
from typing import Literal
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from . import public_site as S
from .config_resolver import BASE
from .db import get_db
from .feature_center import META
from .kvutil import kv_lock
from .perms import is_staff, perm
from .ratelimit import ip_limit, write_limit
from .security import audit, current_user

router = APIRouter(tags=["maker"])
for _k, _needs in (("story3d", ["storyMaker"]), ("story3dInvite", ["story3d"])): BASE["features"].setdefault(_k, False); META.setdefault(_k, ("glow", "vibeloop3", "normal", _needs))
DESIGNS = {"temple": "Temple gate", "palace": "Palace court", "beach": "Beach evening", "diwali": "Street of lamps", "shop": "Shop opening", "product": "Product stage", "feast": "Banana leaf feast", "home": "House on a turntable",
           "birthday": "Birthday table", "fair": "Village fair", "rocket": "Rocket start", "village": "Harvest morning"}
PATTERNS = ("Kolam", "Mandala", "Paisley", "Lotus", "Jaali", "Ikat", "Warli", "Bandhani", "Waves", "Temple", "Marigold", "Plain")
SHAPES = {"story": (720, 1280), "post": (864, 1080), "square": (960, 960), "wide": (1280, 720), "home": (1280, 640), "store": (1280, 512), "adwide": (1200, 628), "card": (810, 1080), "poster": (760, 1064)}      # the same list as mobile/src/lib/story3d.ts
PARTS = {"words": "Type or say what you want", "photos": "Own photos", "video": "Save as a video", "raji": "RAJI changes it when asked", "voice": "RAJI reads it aloud", "reply": "Guests can answer", "sound": "Music from the approved library"}
PLACES = {"story": "Stories and posts", "invite": "Invitation links", "store": "Store banners", "ads": "Ads", "admin": "Home banners and promotions (staff)"}
NEEDS = ("line", "date", "place", "photo")      # the title is always needed; these only when the admin asks
WHO = ("free", "plan", "ad")
LENGTHS = (10, 15, 20, 30, 45, 60)
NS, CARD, REPLY, REPORT, ME = "story3d", "story3d_card", "story3d_reply", "story3d_report", "story3d_me"
KEEP, DAY, REPLIES_MAX = 30, 86_400_000, 1000
ME0 = {"show": True, "move": True, "sound": False}


# ---------------------------------------------------------------- the admin's rules
def rules(db: Session) -> dict:
    r = db.get(M.KV, ("settings", "story3d")); v = r.value if r is not None and isinstance(r.value, dict) else {}
    part = lambda k, all_: {x: (v.get(k) or {}).get(x) is not False for x in all_} if isinstance(v.get(k, {}), dict) else dict.fromkeys(all_, True)      # noqa: E731
    num = lambda k, lo, hi, d: v[k] if type(v.get(k)) is int and lo <= v[k] <= hi else d      # noqa: E731
    ds = v.get("designs") if isinstance(v.get("designs"), dict) else {}
    return {"designs": {d: {"on": (ds.get(d) or {}).get("on") is not False, "for": (ds.get(d) or {}).get("for") if (ds.get(d) or {}).get("for") in WHO else "free"} for d in DESIGNS},
            "parts": part("parts", PARTS), "places": part("places", PLACES), "needs": [n for n in v.get("needs", []) if n in NEEDS] if isinstance(v.get("needs"), list) else [],
            "perDay": num("perDay", 0, 100, 3), "maxSec": num("maxSec", 10, 60, 20), "inviteDays": num("inviteDays", 1, 365, 60), "reports": num("reports", 1, 100, 3)}

def is_on(db: Session, u: M.User) -> bool:
    from .maker import tool_on
    return tool_on(db, u, "scene")

def need(db: Session, u: M.User) -> dict:
    if not is_on(db, u): raise HTTPException(404, "Not available")
    return rules(db)

def design_may(db: Session, u: M.User, d: dict) -> bool:
    """A design "with a plan" is for the plans the admin ticked for 3D stories; staff always."""
    if d["for"] != "plan": return d["on"]
    from . import maker
    return d["on"] and maker.unlimited(db, u, maker.rules(db)["scene"], "scene")

def check_design(db: Session, u: M.User, r: dict, design: str):
    d = r["designs"].get(design)
    if not d or not d["on"]: raise HTTPException(422, "That design isn't open any more. Choose another one.")
    if not design_may(db, u, d): raise HTTPException(403, "That design comes with a plan")

def film_open(db: Session, u: M.User, design: str, lock: bool = False) -> dict:
    """For city3d's film path: may this person make a 3D video, and how many are left today."""
    from . import maker
    r = need(db, u)
    if not r["parts"]["video"]: raise HTTPException(404, "Not available")
    check_design(db, u, r, design)
    if lock: db.get(M.User, u.id, with_for_update=True)
    now = M.now_ms(); n = maker.used(db, u.id, "film3d", now)
    return {"maxSec": r["maxSec"], "key": maker._key(u.id, "film3d", now), "used": n, "left": max(0, r["perDay"] - n)}


# ---------------------------------------------------------------- the person
def _hash(t: str) -> str: return hashlib.sha256(t.encode()).hexdigest()[:40]      # kv.key holds 80 letters, and an answer has two of them in one

def _rows(db: Session, uid: str) -> list[M.KV]:
    return list(db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(uid + ":", autoescape=True))))

def _mine(db: Session, u: M.User, iid: str, lock: bool = False) -> M.KV:
    q = select(M.KV).where(M.KV.ns == NS, M.KV.key == f"{u.id}:{iid}"); r = db.scalar(q.with_for_update() if lock else q)
    if r is None: raise HTTPException(404, "Not found")
    return r

def _sign(url: str | None) -> str | None:
    """A fresh short-lived address to show one's own file."""
    from .routes_media import signed_attachment
    return signed_attachment({"url": url})["url"] if url else None

def _out(db: Session, r: M.KV) -> dict:
    v = r.value; c = v.get("card") or None
    return {"id": r.key.split(":", 1)[1], **{k: v[k] for k in ("story", "url", "kind", "at")}, "show": _sign(v["url"]), "photos": [_sign(p["url"]) for p in v["story"]["photos"]], "invite": {"path": f"/invitation/{c['token']}", "until": c["until"], "reply": c["reply"], "stopped": db.get(M.KV, (CARD, _hash(c["token"]))) is None} if c else None}

def me(db: Session, uid: str) -> dict:
    r = db.get(M.KV, (ME, uid)); v = r.value if r is not None and isinstance(r.value, dict) else {}
    return {k: v[k] if isinstance(v.get(k), bool) else d for k, d in ME0.items()}

@router.get("/maker/story/3d")
def state(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not is_on(db, u): return {"on": False}
    from . import maker
    from .city3d import FPS, PART_MAX
    from .realtime import feature
    from .render import FFMPEG
    r = rules(db); now = M.now_ms(); p = r["parts"]; left = max(0, r["perDay"] - maker.used(db, u.id, "film3d", now))
    places = {k: v for k, v in r["places"].items() if k not in ("admin", "invite")} | {"invite": r["places"]["invite"] and feature(db, u, "story3dInvite"), "admin": r["places"]["admin"] and is_staff(u)}
    return {"on": True, "designs": [{"id": k, "for": d["for"], "may": design_may(db, u, d)} for k, d in r["designs"].items() if d["on"]], "needs": r["needs"],
            "parts": {**p, "raji": p["raji"] and feature(db, u, "rji"), "voice": p["voice"] and feature(db, u, "rji"), "reply": p["reply"] and places["invite"]}, "places": places,
            "film": {"ready": bool(FFMPEG), "left": left, "lengths": [x for x in LENGTHS if x <= r["maxSec"]], "fps": FPS, "partMax": PART_MAX}, "inviteDays": r["inviteDays"],
            "use": maker.status(db, u, "scene", now), "me": me(db, u.id), "items": [_out(db, x) for x in sorted(_rows(db, u.id), key=lambda x: -x.value["at"])]}

class MeIn(BaseModel): show: bool; move: bool; sound: bool

@router.put("/me/story3d")
def put_me(b: MeIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u); r = kv_lock(db, ME, u.id, dict(ME0)); r.value = b.model_dump(); db.commit(); return me(db, u.id)

class Photo(BaseModel): url: str = Field(pattern=r"^/media/[\w.-]+$", max_length=120); w: int = Field(ge=1, le=20000); h: int = Field(ge=1, le=20000)
class Story(BaseModel):
    model_config = ConfigDict(extra="forbid")
    design: Literal["temple", "palace", "beach", "diwali", "shop", "product", "feast", "home", "birthday", "fair", "rocket", "village"]; hour: Literal["day", "evening", "night"]
    pattern: Literal["Kolam", "Mandala", "Paisley", "Lotus", "Jaali", "Ikat", "Warli", "Bandhani", "Waves", "Temple", "Marigold", "Plain"]; letters: Literal["simple", "classic", "flowing"]
    shape: Literal["story", "post", "square", "wide", "home", "store", "adwide", "card", "poster"]
    title: str = Field(min_length=1, max_length=60); line: str = Field("", max_length=90); day: str = Field("", pattern=r"^(\d{4}-\d\d-\d\d)?$"); time: str = Field("", pattern=r"^(([01]\d|2[0-3]):[0-5]\d)?$")
    place: str = Field("", max_length=80); photos: list[Photo] = Field(default_factory=list, max_length=3)

class ItemIn(BaseModel):
    """id: the one to write over. url and kind: the finished picture or video, uploaded by the person; none = only the words are kept."""
    id: str | None = Field(None, pattern=r"^[\w-]{8,40}$"); story: Story; url: str | None = Field(None, pattern=r"^/media/[\w.-]+$", max_length=120); kind: Literal["image", "video"] | None = None

def _own_file(db: Session, u: M.User, url: str) -> M.MediaFile:
    f = db.get(M.MediaFile, url.split("/")[-1].split(".")[0])
    if f is None or f.owner_id != u.id or f.view_once: raise HTTPException(404, "That file can't be used here")
    return f

@router.post("/maker/story/3d/items")
def keep(b: ItemIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    r = need(db, u); check_design(db, u, r, b.story.design); s = b.story
    if not s.title.strip(): raise HTTPException(422, "Write a title")
    lacks = [n for n in r["needs"] if not {"line": s.line.strip(), "date": s.day, "place": s.place.strip(), "photo": s.photos}[n]]
    if b.url and lacks: raise HTTPException(422, "Please fill in: " + ", ".join(lacks))
    if s.photos and not r["parts"]["photos"]: raise HTTPException(422, "Own photos are turned off")
    if s.day:
        try: dt.date.fromisoformat(s.day)
        except ValueError: raise HTTPException(422, "That day doesn't exist")
    for p in s.photos: _own_file(db, u, p.url)
    if b.url:
        if not b.kind: raise HTTPException(422, "Say if it is a picture or a video")
        if _own_file(db, u, b.url).kind != b.kind: raise HTTPException(422, "That file is something else")
    db.get(M.User, u.id, with_for_update=True)      # two at once: the limit below is counted one after the other
    if b.id: row = _mine(db, u, b.id, True); old = row.value
    else:
        if len(_rows(db, u.id)) >= KEEP: raise HTTPException(409, f"You can keep {KEEP} stories. Remove one first.")
        row = M.KV(ns=NS, key=f"{u.id}:{secrets.token_hex(8)}", value={}); db.add(row); old = {}
    if old.get("card"):      # its invitation is open: what guests see now is checked like a new one, and an old "this page is fine" ends
        from .job_board import _clean
        _clean(s.title, s.line, s.place)
        if b.url: _may_show(db, u, b.url)
        if rep := db.get(M.KV, (REPORT, _hash(old["card"]["token"]))): rep.value = {k: x for k, x in rep.value.items() if k != "fine"}
    row.value = {**old, "owner": u.id, "story": s.model_dump(), "url": b.url or old.get("url"), "kind": b.kind if b.url else old.get("kind"), "at": M.now_ms()}; db.commit(); return _out(db, row)

def _may_show(db: Session, u: M.User, url: str):
    """The same answer as for anything shown to others: one's own file, never given to anybody in private, and checked."""
    from .media_publish import may_publish
    f = _own_file(db, u, url)
    if why := may_publish(db, f, u.id): raise HTTPException(400, why)
    if f.scan_status != "clean": raise HTTPException(409, "Your file is still being checked. Please try again in a minute.")

def _end_card(db: Session, v: dict):
    if c := v.get("card"):
        h = _hash(c["token"])
        for ns in (CARD, REPORT):
            if row := db.get(M.KV, (ns, h)): db.delete(row)
        for x in db.scalars(select(M.KV).where(M.KV.ns == REPLY, M.KV.key.startswith(h + ":", autoescape=True))): db.delete(x)

@router.delete("/maker/story/3d/items/{iid}")
def drop(iid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Also while the switch is off: a person's own things can always be taken away."""
    r = _mine(db, u, iid, True); _end_card(db, r.value); db.delete(r); db.commit(); return {"ok": True}

# ---------------------------------------------------------------- the invitation
class InviteIn(BaseModel): days: int = Field(ge=1, le=365); reply: bool = True

def invite_on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return is_on(db, u) and feature(db, u, "story3dInvite") and rules(db)["places"]["invite"]

@router.post("/maker/story/3d/items/{iid}/invite")
def invite(iid: str, b: InviteIn, req: Request, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    """A new secret link. The one before it stops, with its answers. Its picture or video stays a private file: the guest's page opens it with an address that ends by itself."""
    from .job_board import _clean
    from .routes_trust import assert_not_restricted
    if not invite_on(db, u): raise HTTPException(404, "Not available")
    assert_not_restricted(u); r = rules(db); row = _mine(db, u, iid, True); v = row.value; s = v["story"]
    if not v.get("url"): raise HTTPException(409, "Make the picture or the video first")
    _clean(s["title"], s["line"], s["place"]); _may_show(db, u, v["url"]); _end_card(db, v); db.flush()
    t = secrets.token_urlsafe(18); until = M.now_ms() + min(b.days, r["inviteDays"]) * DAY; reply = b.reply and r["parts"]["reply"]
    db.add(M.KV(ns=CARD, key=_hash(t), value={"owner": u.id, "item": row.key, "until": until, "reply": reply})); row.value = {**v, "card": {"token": t, "until": until, "reply": reply}}
    audit(db, u.handle, "story3d.invite", iid); db.commit(); return {**_out(db, row), "link": S.cfg(req)["base"] + f"/invitation/{t}"}

@router.delete("/maker/story/3d/items/{iid}/invite")
def end_invite(iid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = _mine(db, u, iid, True); _end_card(db, r.value); r.value = {k: x for k, x in r.value.items() if k != "card"}; db.commit(); return _out(db, r)

@router.get("/maker/story/3d/items/{iid}/answers")
def answers(iid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Who comes. Only the person who made the invitation sees this."""
    c = _mine(db, u, iid).value.get("card")
    if not c: return {"yes": 0, "no": 0, "people": 0, "items": []}
    v = [x.value for x in db.scalars(select(M.KV).where(M.KV.ns == REPLY, M.KV.key.startswith(_hash(c["token"]) + ":", autoescape=True)))]; v.sort(key=lambda x: -x["at"])
    return {"yes": sum(x["yes"] for x in v), "no": sum(not x["yes"] for x in v), "people": sum(x["n"] for x in v if x["yes"]), "items": [{k: x[k] for k in ("name", "yes", "n", "at")} for x in v]}

def _card(db: Session, token: str) -> tuple[str, dict, dict, M.User] | None:
    """The card, its story and its owner, when all of it may still be shown."""
    if not 10 <= len(token) <= 64: return None
    h = _hash(token); c = db.get(M.KV, (CARD, h))
    if c is None or c.value["until"] <= M.now_ms(): return None
    u = db.get(M.User, c.value["owner"]); item = db.get(M.KV, (NS, c.value["item"]))
    if u is None or u.suspended or (u.settings or {}).get("deletedAt") or item is None or not invite_on(db, u): return None
    rep = db.get(M.KV, (REPORT, h))
    if rep is not None and not rep.value.get("fine") and len(rep.value["by"]) >= rules(db)["reports"]: return None      # enough reports: hidden until a person has looked
    f = db.get(M.MediaFile, (item.value.get("url") or "/").split("/")[-1].split(".")[0])
    return (h, c.value, item.value, u) if f is not None and f.scan_status == "clean" else None

def _day(s: dict) -> str:
    if not s["day"]: return ""
    d = dt.date.fromisoformat(s["day"]); t = ""
    if s["time"]: hh, mm = map(int, s["time"].split(":")); t = f", {hh % 12 or 12}:{mm:02d} {'am' if hh < 12 else 'pm'}"
    return f"{d:%A}, {d.day} {d:%B %Y}{t}"

def _show(req: Request, token: str, got: tuple, note: str = "", status: int = 200) -> HTMLResponse:
    _, c, v, _u = got; s = v["story"]; E = S.E; src = E(_sign(v["url"])); here = f"{S.cfg(req)['base']}/invitation/{E(token)}"
    pic = f'<video src="{src}" controls playsinline preload="metadata" style="width:100%;max-height:82vh;border-radius:18px;background:#111"></video>' if v["kind"] == "video" else f'<img src="{src}" alt="{E(s["title"])}" style="width:100%;max-height:82vh;object-fit:contain;border-radius:18px">'
    lines = "".join(f'<p style="font-size:18px;margin:6px 0">{E(x)}</p>' for x in (s["line"], _day(s), s["place"]) if x); field = 'style="padding:12px 14px;border-radius:12px;border:1px solid #9AA3BC;font:inherit;width:100%;margin:4px 0 12px"'; btn = 'style="min-height:46px;padding:0 20px;border-radius:999px;border:0;font:inherit;font-weight:700;cursor:pointer;margin:0 8px 8px 0;'
    ask = f'<form method="post" action="{here}/reply" class="card" style="margin-top:16px"><h2>Will you come?</h2><label>Your name<input name="name" required maxlength="40" autocomplete="name" {field}></label><label>How many people<input name="n" type="number" min="1" max="20" value="1" {field}></label><button name="yes" value="1" {btn}background:#1D4ED8;color:#fff">Yes, I’ll come</button><button name="yes" value="0" {btn}background:#E7EBF6;color:#0E1838">Sorry, I can’t</button><p class="muted">Only the person who sent this sees your answer.</p></form>' if c["reply"] and not note else ""
    said = f'<p class="card" role="status"><b>{E(note)}</b></p>' if note else ""
    body = f'<div style="max-width:560px;margin:0 auto">{said}{pic}<h1 style="margin:14px 0 4px">{E(s["title"])}</h1>{lines}{ask}<form method="post" action="{here}/report" style="margin-top:20px"><button style="background:none;border:0;padding:12px 0;font:inherit;text-decoration:underline;cursor:pointer;color:inherit">Something is wrong with this page</button></form></div>'
    out = S.page(req, f"{s['title']} · LoopVib", " · ".join(x for x in (s["line"], _day(s), s["place"]) if x) or s["title"], body, "/invitation", index=False, status=status)
    out.headers["Cache-Control"] = "no-store"; out.headers["X-Robots-Tag"] = "noindex, nofollow"; out.headers["Referrer-Policy"] = "no-referrer"; return out

@S.router.get("/invitation/{token}", response_class=HTMLResponse)
def guest(token: str, req: Request, db: Session = Depends(get_db)):
    got = _card(db, token); return _show(req, token, got) if got else S.not_found(req)

@S.router.post("/invitation/{token}/reply", response_class=HTMLResponse, dependencies=[Depends(ip_limit("story3d_guest"))])
def reply(token: str, req: Request, name: str = Form("", max_length=80), n: int = Form(1), yes: Literal["0", "1"] = Form("1"), db: Session = Depends(get_db)):
    got = _card(db, token)
    if not got or not got[1]["reply"]: return S.not_found(req)
    who = " ".join(name.split())[:40]
    if not who or not 1 <= n <= 20: return _show(req, token, got, "Please write your name and how many come (1 to 20).", 422)
    db.scalar(select(M.KV).where(M.KV.ns == CARD, M.KV.key == got[0]).with_for_update())      # answers are counted one after the other
    key = f"{got[0]}:{_hash(who.lower())[:24]}"; row = db.get(M.KV, (REPLY, key))      # the same name again changes that answer
    if row is None and db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == REPLY, M.KV.key.startswith(got[0] + ":", autoescape=True))) >= REPLIES_MAX: return _show(req, token, got, "No more answers fit here. Please tell them yourself.", 409)
    val = {"owner": got[1]["owner"], "name": who, "yes": yes == "1", "n": n, "at": M.now_ms()}
    if row is None: db.add(M.KV(ns=REPLY, key=key, value=val))
    else: row.value = val
    db.commit(); return _show(req, token, got, "Thank you. Your answer is sent." if yes == "1" else "Thank you for telling them.")

@S.router.post("/invitation/{token}/report", response_class=HTMLResponse, dependencies=[Depends(ip_limit("story3d_guest"))])
def report(token: str, req: Request, db: Session = Depends(get_db)):
    from .ratelimit import client_ip, net
    got = _card(db, token)
    if not got: return S.not_found(req)
    by = _hash(got[0] + net(client_ip(req) or ""))[:16]; r = kv_lock(db, REPORT, got[0], {"owner": got[1]["owner"], "by": [], "at": M.now_ms()})      # one for each network, and not the address itself
    if by not in r.value["by"]: r.value = {**r.value, "by": [*r.value["by"], by][:100], "at": M.now_ms()}
    db.commit(); return _show(req, token, got, "Thank you. A person on our team will look at this page.")


# ---------------------------------------------------------------- going away
def erase(db: Session, uid: str):
    for r in _rows(db, uid): _end_card(db, r.value); db.delete(r)
    for ns in (CARD, REPLY, REPORT):
        for x in db.scalars(select(M.KV).where(M.KV.ns == ns, M.KV.value["owner"].as_string() == uid)): db.delete(x)
    if x := db.get(M.KV, (ME, uid)): db.delete(x)

def sweep(db: Session, now: int | None = None, most: int = 500) -> int:
    """Invitations past their last day go, with the guests' names."""
    from .kvutil import kv_ms
    n = 0
    for c in list(db.scalars(select(M.KV).where(M.KV.ns == CARD, kv_ms("until") <= (now or M.now_ms())).limit(most))):
        row = db.scalar(select(M.KV).where(M.KV.ns == NS, M.KV.key == c.value["item"]).with_for_update())
        if row is not None and (row.value.get("card") or {}).get("token") and _hash(row.value["card"]["token"]) == c.key: _end_card(db, row.value); row.value = {k: x for k, x in row.value.items() if k != "card"}
        else: db.delete(c)
        n += 1
    db.commit(); return n


# ---------------------------------------------------------------- the admin
class DesignIn(BaseModel): on: bool; who: Literal["free", "plan", "ad"]
class RulesIn(BaseModel):
    designs: dict[str, DesignIn] = Field(max_length=40); parts: dict[str, bool] = Field(max_length=20); places: dict[str, bool] = Field(max_length=20); needs: list[Literal["line", "date", "place", "photo"]] = Field(max_length=4)
    perDay: int = Field(ge=0, le=100); maxSec: int = Field(ge=10, le=60); inviteDays: int = Field(ge=1, le=365); reports: int = Field(ge=1, le=100)

def _view(db: Session) -> dict:
    from .config_resolver import resolve
    f = resolve(db, None)["features"]; r = rules(db); rep = []
    for x in db.scalars(select(M.KV).where(M.KV.ns == REPORT).limit(200)):
        if x.value.get("fine"): continue
        c = db.get(M.KV, (CARD, x.key)); item = db.get(M.KV, (NS, c.value["item"])) if c else None; u = db.get(M.User, x.value["owner"])
        if item: rep.append({"id": x.key, "title": item.value["story"]["title"], "line": item.value["story"]["line"], "url": _sign(item.value.get("url")), "kind": item.value.get("kind"), "by": u.handle if u else None, "n": len(x.value["by"]), "hidden": len(x.value["by"]) >= r["reports"], "at": x.value["at"]})
    return {"switches": {k: f.get(k) is True for k in ("storyMaker", "story3d", "story3dInvite")}, "rules": r, "names": {"designs": DESIGNS, "parts": PARTS, "places": PLACES}, "reports": sorted(rep, key=lambda x: -x["n"])}

@router.get("/admin/story3d")
def admin_get(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)): return _view(db)

@router.put("/admin/story3d")
def admin_put(b: RulesIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    for got, have in ((b.designs, DESIGNS), (b.parts, PARTS), (b.places, PLACES)):
        if set(got) != set(have): raise HTTPException(422, "Send every line of the list")
    v = {**b.model_dump(), "designs": {k: {"on": d.on, "for": d.who} for k, d in b.designs.items()}}
    r = kv_lock(db, "settings", "story3d", {}); r.value = v
    audit(db, a.handle, "story3d.rules", f"{sum(d.on for d in b.designs.values())} designs, {b.perDay} videos a day, {b.maxSec} s"); db.commit(); return _view(db)

class LookIn(BaseModel): fine: bool      # true: the page is all right and comes back; false: the invitation is closed for good

@router.post("/admin/story3d/reports/{h}")
def looked(h: str, b: LookIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    r = db.get(M.KV, (REPORT, h)); c = db.get(M.KV, (CARD, h))
    if r is None or c is None: raise HTTPException(404, "Not found")
    from .staff_security import outside_zones, staff_zones
    if (who := r.value["owner"]) == a.id: raise HTTPException(403, "Somebody else must decide about your own invitation")
    if (z := staff_zones(db, a)) and outside_zones(db, z, who): raise HTTPException(403, "Your admin access doesn't cover this person's state")
    if b.fine: r.value = {**r.value, "fine": True}
    else:
        row = db.scalar(select(M.KV).where(M.KV.ns == NS, M.KV.key == c.value["item"]).with_for_update())
        if row is not None and row.value.get("card"): _end_card(db, row.value)      # the maker's own list keeps the story and says the invitation was stopped
        else: db.delete(c); db.delete(r)
    audit(db, a.handle, "story3d.report", f"{h[:12]} {'fine' if b.fine else 'closed'}"); db.commit(); return _view(db)

def staff_items(db: Session, a: M.User) -> list[dict]:
    """The finished 3D stories of this member of staff, for Make and send (its library)."""
    if not is_on(db, a) or not rules(db)["places"]["admin"]: return []
    return [_out(db, x) for x in sorted(_rows(db, a.id), key=lambda x: -x.value["at"]) if x.value.get("url")]
