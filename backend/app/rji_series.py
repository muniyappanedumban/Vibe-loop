"""RAJI series posts (owner 28 Dec 2026, the last feature of 1.0): "7 days, 7 juices". A person asks RAJI in their own words for a series on a topic;
RAJI plans the cards (a day title, a drawing, labelled items, the maker's handle, "swipe for more", a closing "save this post" card) and a caption, draws every
card on OUR picture server (rji_pictures: the same server, limits and team check), and the person posts the cards as a carousel, a story or a short video
through the ordinary Create screen: no second maker, no paid model, no real photo of anybody.

features.rajiSeries   OFF; needs rji, rjiStudio, rajiPictures (and the picture server's passed test, as every picture does). Per person through feature().
Topic packs (admin, KV rji/series): health, food, fitness, travel, study, festival, each on/off with a prompt template, text rules, never-words, card count,
drawing style, title word, swipe line and closing line. The admin can change every word; a pack that is off is not offered.
Text: our own server model writes the plan (rji_models.server_reply; JSON); without it a plain plan is made from the person's own words. Every line then
passes the writing helper's rules (studio_write: safety words, no number or claim the person did not write, pack never-words) and the content checks
(safety_rules.check, as a post), before anything is drawn. A failing plan is refused with one plain line; nothing is kept.
A series is one job of RAJI Studio's queue (kind "series"); each card is a MediaFile that waits for a person of our staff (the pictures' own lists), then
the person sees it. Limits: perDay a person (own), plus the picture server's own day and queue limits."""
import base64, io, json, logging, os, re, secrets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, rji_pictures as P, rji_studio as ST
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

log = logging.getLogger("vibeloop.rji"); router = APIRouter(tags=["rji"]); NS = "rji"; KEY = "series"
BASE["features"].setdefault("rajiSeries", False); META["rajiSeries"] = ("rji", "vibeloop10", "high", ["rji", "rjiStudio", "rajiPictures"])

STYLE = "flat illustration, soft colours, clean background, no people, no text, no letters"
def _pack(name: str, prompt: str, hero: str, title: str, never: list[str], cards: int = 7, items: int = 3, colour: str = "#f6efe4", ink: str = "#2b2118") -> dict:
    return {"on": True, "name": name, "prompt": prompt, "hero": hero, "title": title, "swipe": "Swipe for more", "closing": "Save this post", "never": never, "cards": cards, "items": items,
            "rules": "One short line an item, plain words, nothing that is not in the person's words. No cure, no promise, no number the person did not give.", "colour": colour, "ink": ink}
PACKS = {
    "health": _pack("Health and home recipes", "A {n}-part series of simple home recipes or habits on: {words}. One card a day.", STYLE + ", one fresh drink or dish in the middle", "Day", ["cure", "cures", "heal", "heals", "detox", "lose weight", "fat burn", "miracle", "guaranteed", "doctor"]),
    "food": _pack("Food and cooking", "A {n}-part series of dishes on: {words}. One card a dish.", STYLE + ", one plated dish in the middle", "Day", ["guaranteed", "best in", "authentic only"], colour="#fff3e6"),
    "fitness": _pack("Fitness and movement", "A {n}-part series of simple exercises or routines on: {words}. One card a day.", STYLE + ", one simple exercise drawn as shapes, no people", "Day", ["lose weight", "fat burn", "guaranteed", "six pack", "burn"], colour="#e8f4f1"),
    "travel": _pack("Travel and places", "A {n}-part series of places or stops on: {words}. One card a place.", STYLE + ", one landmark or landscape in the middle", "Stop", ["guaranteed", "cheapest", "best in the world"], colour="#e9f0fa"),
    "study": _pack("Study and learning", "A {n}-part series of small lessons or tips on: {words}. One card a lesson.", STYLE + ", one object of study in the middle", "Lesson", ["guaranteed", "rank", "topper", "100%"], colour="#f3eefa"),
    "festival": _pack("Festivals and days", "A {n}-part series for the days of: {words}. One card a day.", STYLE + ", one festive object in the middle", "Day", ["guaranteed"], colour="#fdf0e6"),
}
DEFAULTS = {"perDay": 2, "maxCards": 10, "packs": PACKS}
SIZE = 1080; HERO = 768

def config(db: Session) -> dict:
    v = (r.value if (r := db.get(M.KV, (NS, KEY))) else None) or {}
    packs = {k: {**p, **((v.get("packs") or {}).get(k) or {})} for k, p in PACKS.items()}
    for k, p in (v.get("packs") or {}).items():
        if k not in packs and isinstance(p, dict) and p.get("name"): packs[k] = {**_pack(p["name"], p.get("prompt") or PACKS["health"]["prompt"], p.get("hero") or STYLE, p.get("title") or "Day", []), **p}
    return {**DEFAULTS, **{k: v[k] for k in ("perDay", "maxCards") if k in v}, "packs": packs}

def open_for(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return P.open_for(db, u) and feature(db, u, "rajiSeries") is True

# ---------------------------------------------------------------- the plan
def _words(t: str) -> list[str]: return [w.strip(" .;") for w in re.split(r",|\band\b|\n|/", t) if w.strip(" .;")]

def plain_plan(pack: dict, words: str, n: int) -> dict:
    """Without a model: the person's own words, one a card, nothing added."""
    its = _words(words) or [words]; cards = []
    for i in range(n):
        name = its[i % len(its)]; cards.append({"title": f"{pack['title']} {i + 1}", "hero": name, "items": [{"name": name[:40], "line": ""}]})
    return {"title": " ".join(words.split())[:60], "cards": cards, "caption": f"{' '.join(words.split())[:120]}. {n} cards, one a day. Made with RAJI."}

def model_plan(db: Session, u: M.User, pack: dict, words: str, n: int) -> dict | None:
    from .rji_models import config as mcfg, server_reply
    ask = (pack["prompt"].replace("{n}", str(n)).replace("{words}", words) + f" Answer only JSON: {{\"title\": str, \"caption\": str, \"cards\": [{{\"title\": str, \"hero\": str, \"items\": [{{\"name\": str, \"line\": str}}]}}]}} with exactly {n} cards and at most {pack['items']} items a card. "
           f"Rules: {pack['rules']} The hero is what to draw, in English, no people. Never use these words: {', '.join(pack['never'])}.")
    try:
        cfg = {**mcfg(db), "_feature": "rajiSeries"}
        t = server_reply(cfg, [{"from": "system", "text": ask}, {"from": "user", "text": words}])
        if not t: return None
        d = json.loads(t[t.index("{"):t.rindex("}") + 1]); cards = d.get("cards")
        if not isinstance(cards, list) or len(cards) != n: return None
        out = []
        for i, c in enumerate(cards):
            its = [{"name": str(x.get("name", ""))[:40], "line": str(x.get("line", ""))[:60]} for x in (c.get("items") or []) if isinstance(x, dict) and x.get("name")][:pack["items"]]
            out.append({"title": str(c.get("title") or f"{pack['title']} {i + 1}")[:40], "hero": str(c.get("hero") or words)[:200], "items": its or [{"name": words[:40], "line": ""}]})
        return {"title": str(d.get("title") or words)[:60], "cards": out, "caption": str(d.get("caption") or "")[:600] or plain_plan(pack, words, n)["caption"]}
    except Exception: log.info("series plan: model answer not usable"); return None

def checked(db: Session, u: M.User, pack: dict, words: str, plan: dict) -> str | None:
    """The writing helper's rules over every line, then the content checks as for a post. The reason when something fails, else None."""
    from .studio_write import allowed, claims
    never = re.compile(r"\b(?:%s)\b" % "|".join(re.escape(w) for w in pack["never"]), re.I) if pack["never"] else None
    had = claims(words); lines = [plan["title"], plan["caption"]] + [x for c in plan["cards"] for x in [c["title"], c["hero"], *[i["name"] + " " + i["line"] for i in c["items"]]]]
    for t in lines:
        if not t.strip(): continue
        if never and never.search(t): return "RAJI will not write that for this topic. Change the words."
        if not allowed(db, t): return "Those words can't go in a post."
        if not claims(t) <= had | {str(i) for i in range(1, 32)}: return "RAJI wrote a claim or a number you did not give. Try plainer words."
    from .safety_rules import check
    check(db, u, "glow", " ".join(lines), [], "post")      # raises 403 with the person's words when a rule matches
    return None

# ---------------------------------------------------------------- making
def _font(text: str, px: int):
    from PIL import ImageFont
    from .timeline_render import font_for
    try:
        p = font_for(text); return ImageFont.truetype(p, px) if p else ImageFont.load_default(px)
    except Exception: return ImageFont.load_default(px)

def _rgb(h: str) -> tuple: h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) if len(h) == 6 else (246, 239, 228)

def card(pack: dict, plan: dict, i: int, hero: bytes | None, handle: str) -> bytes:
    """One card: title band, the drawing, labelled items, the handle, the swipe line; the last card closes the series. PNG."""
    from PIL import Image, ImageDraw
    n = len(plan["cards"]); closing = i >= n; im = Image.new("RGB", (SIZE, SIZE), _rgb(pack["colour"])); d = ImageDraw.Draw(im); ink = _rgb(pack["ink"]); pad = 64
    if closing:
        d.text((pad, 300), pack["closing"], font=_font(pack["closing"], 96), fill=ink); d.text((pad, 440), plan["title"][:60], font=_font(plan["title"], 48), fill=ink)
        d.text((pad, 540), f"{n} cards · @{handle}", font=_font(handle, 40), fill=ink); d.text((pad, SIZE - pad - 40), "Made with RAJI on LoopVib", font=_font("a", 32), fill=ink); out = io.BytesIO(); im.save(out, "PNG"); return out.getvalue()
    c = plan["cards"][i]; d.text((pad, pad), c["title"][:40], font=_font(c["title"], 72), fill=ink); d.text((pad, pad + 96), plan["title"][:60], font=_font(plan["title"], 36), fill=ink)
    if hero:
        h = Image.open(io.BytesIO(hero)).convert("RGB"); h.thumbnail((HERO - 160, 520)); im.paste(h, ((SIZE - h.width) // 2, 220))
    y = 780
    for it in c["items"][:pack["items"]]:
        d.text((pad, y), it["name"], font=_font(it["name"], 44), fill=ink); y += 54
        if it["line"]: d.text((pad, y), it["line"], font=_font(it["line"], 32), fill=ink); y += 42
    d.text((pad, SIZE - pad - 36), f"@{handle}", font=_font(handle, 32), fill=ink)
    sw = pack["swipe"] if i < n - 1 else pack["closing"]; f = _font(sw, 32); w = d.textbbox((0, 0), sw, font=f)[2]; d.text((SIZE - pad - w, SIZE - pad - 36), sw + " →", font=f, fill=ink)
    out = io.BytesIO(); im.save(out, "PNG"); return out.getvalue()

def work(db: Session, r: M.KV, j: dict) -> None:
    """One series job, marked running by rji_studio._try: every card drawn on our picture server, each kept as it is done (a restart goes on from there)."""
    from .render import media_dir
    key = r.key; cfg = P.config(db); pack = config(db)["packs"].get(j["pack"]) or PACKS["health"]; plan = j["plan"]; owner = db.get(M.User, j["owner"]); handle = owner.handle if owner else "loopvib"
    outs = list(j.get("outs") or []); total = len(plan["cards"]) + 1; db.commit()
    while len(outs) < total:
        i = len(outs); hero = None
        if i < len(plan["cards"]):
            from . import picture_style
            try: hero = P._ask(cfg, picture_style.styled(db, f"{pack['hero']}: {plan['cards'][i]['hero']}", owner), HERO, HERO, float(cfg["timeoutSec"]))
            except Exception as e:
                log.info("series %s card %s: %s", j["id"], i, type(e).__name__); P._said(db, cfg, False, "The server stopped answering while it made a series.")
                j.update(status="queued", tries=max(0, int(j["tries"]) - 1), error=None, outs=outs)
                if M.now_ms() - int(j["at"]) > 86_400_000: j.update(status="failed", error="The series couldn't be made. Please try again later.")
                if db.scalar(select(M.KV.key).where(M.KV.ns == NS, M.KV.key == key)): r = db.get(M.KV, (NS, key), populate_existing=True); r.value = dict(j); db.commit()
                return
        png = card(pack, plan, i, hero, handle); mid = secrets.token_hex(12); out = os.path.join(media_dir(), f"{mid}.jpg")
        with open(out, "wb") as f: f.write(P.marked(png))
        if not ST._ours(db, key, j, out): return
        db.add(M.MediaFile(id=mid, owner_id=j["owner"], mime="image/jpeg", size=os.path.getsize(out), kind="image", scan_status="pending", name=P.NAME))
        outs.append(f"/media/{mid}.jpg"); r = db.get(M.KV, (NS, key), populate_existing=True); j.update(outs=outs, out=outs[0]); r.value = dict(j); db.commit()
    j.update(status="checking", doneAt=M.now_ms()); r = db.get(M.KV, (NS, key), populate_existing=True); r.value = dict(j); db.commit()

# ---------------------------------------------------------------- the person
def _out(j: dict) -> dict:
    done = j["status"] == "done"
    return {"id": j["id"], "pack": j["pack"], "words": j["script"], "title": j["plan"]["title"], "caption": j["plan"]["caption"], "at": j["at"], "status": j["status"], "say": P.SAYS.get(j["status"], ""),
            "why": j.get("error") if j["status"] in ("failed", "hidden") else None, "cards": list(j.get("outs") or []) if done else [], "made": len(j.get("outs") or []), "of": len(j["plan"]["cards"]) + 1}

def _door(u: M.User = Depends(current_user), db: Session = Depends(get_db)) -> M.User:
    if not open_for(db, u): raise HTTPException(404, "Not available")
    return u

def _mine(db: Session, u: M.User) -> list[dict]: return sorted((j for j in ST._mine(db, u) if j.get("kind") == "series"), key=lambda j: -j["at"])
def _left(db: Session, u: M.User, cfg: dict) -> int:
    from .rji_ai import usage
    return max(0, int(cfg["perDay"]) - int(usage(db, u.id).get("series") or 0))

@router.get("/raji/series")
def mine(u: M.User = Depends(_door), db: Session = Depends(get_db)):
    cfg = config(db)
    return {"left": _left(db, u, cfg), "perDay": cfg["perDay"], "maxCards": cfg["maxCards"], "clips": P.open_for(db, u, "rajiPictureClips"),
            "packs": [{"key": k, "name": p["name"], "cards": p["cards"]} for k, p in cfg["packs"].items() if p.get("on")], "items": [_out(j) for j in _mine(db, u)[:30]]}

class MakeIn(BaseModel): pack: str = Field(min_length=2, max_length=24, pattern=r"^[a-z][a-z0-9_-]*$"); words: str = Field(min_length=5, max_length=300); cards: int | None = Field(None, ge=2, le=12)

@router.post("/raji/series")
def make(b: MakeIn, _d: M.User = Depends(_door), u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    from .ai_stop import refuse, refuse_own
    from .rji_ai import count_use
    refuse_own(u); refuse(db); words = " ".join(b.words.split()); cfg = config(db); pcfg = P.config(db); pack = cfg["packs"].get(b.pack)
    if not pack or not pack.get("on"): raise HTTPException(422, "Choose one of the topics shown")
    if why := P.refused(words, pcfg): raise HTTPException(422, why)
    n = min(int(b.cards or pack["cards"]), int(cfg["maxCards"]))
    if _left(db, u, cfg) <= 0: raise HTTPException(429, "You have made your series for today. More tomorrow.")
    plan = model_plan(db, u, pack, words, n) or plain_plan(pack, words, n)
    if why := checked(db, u, pack, words, plan): raise HTTPException(422, why)
    day = kv_lock(db, NS, "picture-day", {}); d = P._today(); k = int(day.value.get("n") or 0) if day.value.get("day") == d else 0
    if k + n + 1 > int(pcfg["perDayAll"]): raise HTTPException(429, "RAJI has made all the pictures it can today. Try again tomorrow.")
    day.value = {"day": d, "n": k + n + 1}; count_use(db, u.id, "series")
    j = {"id": "rs_" + secrets.token_hex(8), "owner": u.id, "kind": "series", "script": words, "pack": b.pack, "plan": plan, "shape": "square", "lang": "en", "sec": 0, "status": "queued", "at": M.now_ms(), "tries": 0, "ai": True, "outs": []}
    db.add(M.KV(ns=NS, key=f"studio:{u.id}:{j['id']}", value=j)); db.commit(); return {**_out(j), "left": _left(db, u, cfg)}

def _one(db: Session, u: M.User, sid: str) -> M.KV:
    r = db.get(M.KV, (NS, f"studio:{u.id}:{sid}"))
    if not r or (r.value or {}).get("kind") != "series": raise HTTPException(404, "No such series")
    return r

class VideoIn(BaseModel): secEach: int = Field(4, ge=2, le=10)

@router.post("/raji/series/{sid}/video")
def video(sid: str, b: VideoIn, _d: M.User = Depends(_door), u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    """The cards as one short video: the story maker's own slideshow (maker_video), nothing kept."""
    from .maker_video import slideshow
    if not P.open_for(db, u, "rajiPictureClips"): raise HTTPException(404, "Not available")
    j = _one(db, u, sid).value
    if j["status"] != "done": raise HTTPException(409, "This series isn't ready yet")
    from PIL import Image
    def png(o: str) -> bytes: f = io.BytesIO(); Image.open(io.BytesIO(P._bytes(o))).convert("RGB").save(f, "PNG"); return f.getvalue()      # the cards are kept as JPEG; the slideshow takes PNG
    raw = [png(o) for o in j["outs"]]; db.commit(); return {"mp4": base64.b64encode(slideshow(raw, b.secEach)).decode(), "seconds": b.secEach * len(raw)}

@router.delete("/raji/series/{sid}")
def remove(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = _one(db, u, sid); P._drop(db, r.value); db.delete(r); db.commit(); return {"ok": True}

# ---------------------------------------------------------------- the admin
class PackIn(BaseModel):
    on: bool | None = None; name: str | None = Field(None, min_length=2, max_length=40); prompt: str | None = Field(None, min_length=10, max_length=600); hero: str | None = Field(None, max_length=200)
    title: str | None = Field(None, min_length=1, max_length=20); swipe: str | None = Field(None, max_length=40); closing: str | None = Field(None, max_length=40); never: list[str] | None = Field(None, max_length=100)
    cards: int | None = Field(None, ge=2, le=12); items: int | None = Field(None, ge=1, le=4); rules: str | None = Field(None, max_length=400); colour: str | None = Field(None, pattern=r"^#[0-9a-fA-F]{6}$"); ink: str | None = Field(None, pattern=r"^#[0-9a-fA-F]{6}$")
class CfgIn(BaseModel): perDay: int | None = Field(None, ge=0, le=50); maxCards: int | None = Field(None, ge=2, le=12); packs: dict[str, PackIn] | None = None

@router.get("/admin/raji/series")
def admin_get(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    from .realtime import feature
    cfg = config(db); n: dict[str, int] = {}
    for s in db.scalars(select(M.KV.value["status"].as_string()).where(M.KV.ns == NS, M.KV.key.like("studio:%"), M.KV.value["kind"].as_string() == "series")): n[s] = n.get(s, 0) + 1
    return {**cfg, "on": feature(db, None, "rajiSeries") is True, "ready": P.ready(P.config(db)), "jobs": n,
            "note": "A person asks RAJI for a series in their own words; RAJI plans the cards and draws them on your picture server. Your staff look at every card in the pictures list before the person sees it. The person posts it themselves."}

@router.put("/admin/raji/series")
def admin_put(b: CfgIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    d = b.model_dump(exclude_none=True); row = kv_lock(db, NS, KEY, {}); v = dict(row.value or {})
    if "packs" in d:
        packs = dict(v.get("packs") or {})
        for k, p in d["packs"].items():
            if not re.fullmatch(r"[a-z][a-z0-9_-]{1,23}", k): raise HTTPException(422, "A topic key is small letters, digits, - or _")
            p = {x: y for x, y in p.items() if y is not None}
            if "never" in p: p["never"] = sorted({" ".join(w.split()).lower()[:40] for w in p["never"] if w.strip()})
            if k not in PACKS and k not in packs and not p.get("name"): raise HTTPException(422, "A new topic needs a name")
            packs[k] = {**(packs.get(k) or {}), **p}
        d["packs"] = packs
    row.value = {**v, **d}; audit(db, a.handle, "rji.series", ",".join(sorted(d))); db.commit(); return admin_get(a, db)
