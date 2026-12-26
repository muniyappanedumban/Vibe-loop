"""Festivals of every Indian state that dress the app by themselves (owner 26 Dec). features.festivalLooks, OFF, needs festivalCalendar.

The ONE catalogue: data/festivals.json (names, states, colours, drawing, greetings) with data/festival_dates.json (days read in public lists, each with its source).
No day shows before a named member of staff confirmed it. A fixed day is confirmed once for all years; a moving day, or one the lists do not agree on, needs two different people (the owner alone may do both; that is written down).
A quiet day (mourning, remembrance) goes before everything else, also while it still waits for its check: then no cheerful look shows, unless staff decide otherwise for that day.
What staff change (KV festival_looks/all) lies over the file; every change keeps the version before it, so any of them can be put back.
The app gets it inside its settings (config_resolver): `festival` = {now, next}, only while the switch is on for that person. The theme itself and its hash stay as they are.

  GET/PUT  /me/festivals                 the next days of this person, and their own choice   POST /me/festivals/used  one count, no name
  GET      /me/festivals/words?id=       ready words to send, only checked ones          POST /me/festivals/sticker  its scene among their own stickers
  GET/PUT  /admin/festivals              the year, the checks, the switches     POST /admin/festivals/dates | words | back     GET /admin/festivals/see
"""
import datetime as dt, functools, hashlib, json, pathlib, re
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE, contrast
from .db import get_db
from .feature_registry import META
from .geo_india import STATES
from .india_states import codes, hit
from .kvutil import kv_lock, kv_put
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user
from .live_page import MARK, PICS

KEY = "festivalLooks"; BASE["features"].setdefault(KEY, False); META[KEY] = ("both", "LoopVib15", "normal", ["festivalCalendar"])
router = APIRouter(tags=["festival-looks"]); NS, ME = "festival_looks", "state_season_me"
READ, WRITE = perm("config.read"), perm("config.write")
DAY, IST = 86_400_000, 19_800_000; KEEP = 20      # versions kept to go back to
KINDS = ("festival", "national", "state", "remembrance", "observance"); CLASSES = ("public", "optional", "bank", "cultural", "observance", "education")
FALLS = ("", "petals", "rain", "diyas", "confetti", "stars"); MODES = ("region", "india", "one", "original", "still"); WHO = ("person", "creator", "business", "organisation")
HEX = re.compile(r"^#[0-9A-Fa-f]{6}$"); DATA = pathlib.Path(__file__).parent / "data"
LOOK = ("deep", "mid", "main", "second", "light"); EDIT = {"look", "fall", "icon", "states", "before", "after"}


@functools.lru_cache(1)
def book() -> dict:
    d = json.loads((DATA / "festivals.json").read_text("utf-8")); rows = [{**x, "colors": colors(x["look"])} for x in d["festivals"]]
    return {**d, "festivals": rows, "by": {x["id"]: x for x in rows}}
@functools.lru_cache(1)
def almanac() -> dict: return json.loads((DATA / "festival_dates.json").read_text("utf-8"))
@functools.lru_cache(1)
def differ() -> dict:
    """{(festival, day, states): the other days the lists name for the same place and year}. Two lists that do not agree are never confirmed in one go: a named member of staff decides that day."""
    out, by = {}, {}
    for r in almanac()["rows"]: by.setdefault((r["id"], r["date"][:4]), []).append(r)
    for rows in by.values():
        for r in rows:
            a = set(r.get("states") or ())
            if o := [q for q in rows if q["date"] != r["date"] and (not a or not q.get("states") or a & set(q["states"]))]: out[(r["id"], r["date"], tuple(r.get("states", [])))] = [{"date": q["date"], "src": q["src"], "states": q.get("states", [])} for q in o]
    return out
def two(i: str) -> bool:
    """Does this festival's day need two people? A moving one always; a fixed one when its own note doubts it, or a list names another day."""
    x = book()["by"][i]; return not x.get("day") or bool(x.get("doubt")) or any(r["id"] == i and r["date"][5:] != x["day"] for r in almanac()["rows"]) or any(k[0] == i for k in differ())
def ready(r: dict | None, i: str) -> bool: return bool(r and r.get("by") and (r.get("by2") or not two(i)))
def _norm(s: str) -> str: return re.sub(r"[^a-z]", "", s.lower())

@functools.lru_cache(4096)
def find(name: str, state: str = "") -> str | None:
    """The festival a name means, first in that state: the older lists (state_season, Support hours, the ads planner) hold names, not ids."""
    n = _norm(name); rows = [x for x in book()["festivals"] if n and n in {_norm(x["id"]), _norm(x["name"]), _norm(re.sub(r"\(.*?\)", "", x["name"])), *map(_norm, x.get("alias", []))}]
    return next((x["id"] for x in sorted(rows, key=lambda x: (not (state and hit(state, x.get("states"))), bool(x.get("states")))) if not state or not x.get("states") or hit(state, x["states"])), None)


# ---------------------------------------------------------------- colours
def _mix(a: str, b: str, k: float) -> str: return "#" + "".join(f"{max(0, min(255, int(x + (y - x) * k + .5))):02x}" for x, y in ((int(a[i:i + 2], 16), int(b[i:i + 2], 16)) for i in (1, 3, 5)))
def readable(c: str, on: str, need: float) -> str:
    """The same colour, only as far towards black or white as words on that ground need."""
    to = "#000000" if contrast("#000000", on) > contrast("#ffffff", on) else "#ffffff"; return next((q for q in (_mix(c, to, k / 25) for k in range(26)) if contrast(q, on) >= need), to)

SEEN = {"dark": ("#ffffff", .10), "light": ("#000000", .08)}; RED = {"dark": "#ff6b7a", "light": "#c80013"}      # the worst the picture behind a page can do to its ground (mobile FestBack draws it with these two numbers); the app's own red
WORDS = (("text", 7), ("soft", 4.5), ("main", 4.5), ("second", 4.5), ("danger", 4.5))
def ground(bg: str, m: str) -> str: return _mix(bg, *SEEN[m])
@functools.lru_cache(2048)
def _tokens(deep: str, mid: str, main: str, second: str, light: str) -> dict:
    dark_bg, pale = _mix(deep, "#07070c", .45), _mix(light, "#ffffff", .5); card, card2 = _mix(dark_bg, mid, .28), _mix(dark_bg, mid, .5)
    d = {"bg": dark_bg, "card": card, "card2": card2, "text": readable(_mix(light, "#ffffff", .4), card2, 7), "soft": readable(_mix(light, mid, .35), card2, 4.5), "main": readable(main, card2, 4.5), "second": readable(second, card2, 4.5), "danger": readable(RED["dark"], card2, 4.5), "line": _mix(card2, main, .18)}
    for k, need in WORDS: d[k] = readable(d[k], ground(d["bg"], "dark"), need)      # words also stand straight on the page, over the picture
    d["onMain"] = "#0b0b12" if contrast("#0b0b12", d["main"]) >= contrast("#ffffff", d["main"]) else "#ffffff"; l2 = _mix(pale, main, .12)
    l = {"bg": pale, "card": "#ffffff", "card2": l2, "text": readable(_mix(deep, "#000000", .3), l2, 7), "soft": readable(_mix(deep, mid, .6), l2, 4.5), "main": readable(_mix(mid, main, .5), l2, 4.5), "second": readable(second, l2, 4.5), "danger": readable(RED["light"], l2, 4.5), "line": _mix(l2, mid, .16)}
    for k, need in WORDS: l[k] = readable(l[k], ground(l["bg"], "light"), need)
    l["onMain"] = "#ffffff" if contrast("#ffffff", l["main"]) >= 4.5 else "#0b0b12"; return {"dark": d, "light": l}

def tokens(look: list[str]) -> dict:
    """The one maker of a festival's theme (the rules of the owner's festival page): five colours in; ground, cards, words and buttons for night and day out, each mended until it can be read."""
    return _tokens(*(c.lower() for c in look))
PAIRS = (("text", "bg", 7), ("text", "card", 7), ("text", "card2", 7), ("soft", "bg", 4.5), ("soft", "card", 4.5), ("soft", "card2", 4.5), ("main", "card", 4.5), ("second", "card", 4.5), ("main", "card2", 4.5), ("second", "card2", 4.5), ("danger", "card", 4.5), ("danger", "card2", 4.5), ("onMain", "main", 4.5), ("onMain", "second", 4.5))
def unreadable(look: list[str]) -> list[str]: t = tokens(look); return [*(f"{m}: {a} on {b}" for m in t for a, b, need in PAIRS if contrast(t[m][a], t[m][b]) < need - .005), *(f"{m}: {a} over the picture" for m in t for a, need in WORDS if contrast(t[m][a], ground(t[m]["bg"], m)) < need - .005)]
def colors(look: list[str]) -> list[str]: l = tokens(look)["light"]; return [l["main"].upper(), l["second"].upper(), look[4]]      # what lists, frames and ads read: white words fit on the first two


# ---------------------------------------------------------------- what staff set, and the days
def today() -> dt.date: return dt.datetime.fromtimestamp((M.now_ms() + IST) / 1000, dt.timezone.utc).date()
def ms(d: dt.date) -> int: return (d - dt.date(1970, 1, 1)).days * DAY - IST      # midnight in India

def pack(db: Session) -> dict:
    """What staff set: `dates` are the days that may show, `half` those that wait for a (second) person; a day typed in the older lists is a first check only. Read once with the settings, then kept with them (config_resolver._meta)."""
    r = db.get(M.KV, (NS, "all")); v = dict(r.value or {}) if r else {}; own = v.get("dates") or []; have = {(x["id"], x["date"][:4], s) for x in own for s in x["states"] or [""]}; old = []
    s = db.get(M.KV, ("state_season", "festival_dates"))
    for st, names in ((s.value or {}) if s else {}).items():
        for n, d in names.items():
            if (i := find(n, st)) and (i, str(d)[:4], st) not in have: old.append({"id": i, "date": d, "states": [st], "by": "", "at": 0, "source": "State season list"})
    for x in db.scalars(select(M.KV).where(M.KV.ns == "adFestival")):
        d, _, n = x.key.partition("|"); c = x.value or {}
        if (i := find(n)) and not any((i, d[:4], q) in have for q in c.get("states") or [""]): old.append({"id": i, "date": d, "states": c.get("states") or [], "by": c.get("by", ""), "at": c.get("at", 0), "source": c.get("source", "Ads planner")})
    rows = [x for x in [*own, *old] if x["id"] in book()["by"]]; out = {**v, "dates": [x for x in rows if ready(x, x["id"])], "half": [x for x in rows if not ready(x, x["id"])]}; out["looked"] = sorted(i for i in {q["id"] for q in [*([v["hand"]] if v.get("hand") else []), *(v.get("plans") or [])]} if i in book()["by"] and looked(db, v, i)); return {**out, "h": hashlib.sha256(json.dumps(out, sort_keys=True).encode()).hexdigest()[:16]}

def looked(db: Session, v: dict, i: str) -> bool:
    """Has a named person said of this look, as it is now, that it is fine (look_checks.seen)? A changed colour, effect or icon asks again."""
    from .look_checks import SEEN, _look
    s = db.scalar(select(M.KV.value).where(M.KV.ns == SEEN, M.KV.key == f"festival:{i}")); return bool(s) and s.get("ok") is True and all(s.get(k) == w for k, w in _look(row(v, i)).items())
def need_look(db: Session, v: dict, i: str) -> None:
    if not looked(db, v, i): raise HTTPException(409, f"First look at {book()['by'][i]['name']} as it is now, and say that it is fine")

def row(v: dict, i: str) -> dict:
    x = book()["by"][i]; o = (v.get("over") or {}).get(i)
    if not o: return x
    b, a = x.get("span", [0, 0]); return {**x, **({"colors": colors(o["look"])} if o.get("look") else {}), **{k: o[k] for k in o if k not in ("before", "after", "greet")}, "greet": {**x["greet"], **{l: t for l, t in o.get("greet", {}).items() if l != "en" or f"{i}|en" in (v.get("okay") or {})}}, "span": [o.get("before", b), o.get("after", a)]}

def _day(s: str) -> dt.date | None:
    try: return dt.date.fromisoformat(s)
    except (ValueError, TypeError): return None

def days(v: dict, x: dict, st: str, year: int) -> list[tuple[dt.date, dict | None]]:
    """The days of one festival in one state and year: the state's own confirmed ones, else the confirmed ones for all, else its fixed day once that is confirmed."""
    got = [(d, r) for r in (v["ix"].get(x["id"], ()) if "ix" in v else [r for r in v.get("dates") or [] if r["id"] == x["id"]]) if (d := _day(r["date"])) and d.year == year]
    if own := [g for g in got if st and hit(st, g[1]["states"])]: return own
    if all_ := [g for g in got if not g[1]["states"]]: return all_
    d = _day(f"{year}-{x['day']}") if x.get("day") and ready((v.get("fixed") or {}).get(x["id"]), x["id"]) else None; return [(d, None)] if d else []

def _by_id(v: dict) -> dict:
    ix: dict = {}
    for r in v.get("dates") or []: ix.setdefault(r["id"], []).append(r)
    return {**v, "ix": ix}

def guesses(v: dict, x: dict, st: str, year: int) -> list[tuple[dt.date, dict]]:
    """Days that still wait for a check, for one state and year: its fixed day, a first check, and what the lists suggest. None once a day is sure."""
    if days(v, x, st, year): return []
    out = {d: {"src": ""} for d in [_day(f"{year}-{x['day']}") if x.get("day") else None] if d}
    for r in [*(v.get("half") or []), *almanac()["rows"]]:
        if r["id"] == x["id"] and r["date"][:4] == str(year) and (not r.get("states") or hit(st, r["states"])) and (d := _day(r["date"])): out.setdefault(d, r)
    return sorted(out.items(), key=lambda q: q[0])

def _quiet(v: dict, st: str, d: dt.date) -> str:
    if v.get("stop"): return ""
    out = ""
    for f in book()["festivals"]:
        if not f.get("calm") or f["id"] in (v.get("off") or ()): continue
        x = row(v, f["id"]); b, a = x.get("span", [0, 0])
        if x.get("states") and not hit(st, x["states"]): continue
        for y in {(d - dt.timedelta(a)).year, (d + dt.timedelta(b)).year}:
            for on, _r in [*days(v, x, st, y), *guesses(v, x, st, y)]:
                if -b <= (d - on).days <= a:
                    if ((v.get("clash") or {}).get(f"{x['id']}|{on.isoformat()}") or {}).get("to") != "festival": return "quiet"
                    out = "soft"
    return out
def quiet(v: dict, places: list[str], d: dt.date) -> str:
    """Is this a quiet day in one of these places, sure or still to be checked? "quiet": no festival look at all. "soft": staff said the festival of the same day may show, then without falling shapes."""
    got = {_kept("quiet", _quiet, v, s, d) for s in dict.fromkeys(places or [""])}; return "quiet" if "quiet" in got else "soft" if "soft" in got else ""

_KEPT: dict = {}      # (what staff set, state, day) -> the festivals: the same for everyone of a state, so it is worked out once, not per person

def _kept(what: str, f, v: dict, st: str, d: dt.date):
    if not v.get("h"): return f(v, st, d)
    if (k := (what, v["h"], st, d)) not in _KEPT:
        if len(_KEPT) > 2000: _KEPT.clear()
        _KEPT[k] = f(_by_id(v), st, d)
    return _KEPT[k]
def live(v: dict, st: str, d: dt.date) -> list[dict]: return list(_kept("live", _live, v, st, d))

def own_day(v: dict, i: str, places: list[str], d: dt.date) -> bool:
    """Is this the festival's own, confirmed day in one of these places? A look staff put on or planned for another day is only a look: nobody is greeted for it."""
    if i not in book()["by"] or i in (v.get("off") or ()): return False
    x = row(v, i); return any(on == d for s in places if not x.get("states") or hit(s, x["states"]) for on, _r in days(v, x, s, d.year))

def _live(v: dict, st: str, d: dt.date) -> list[dict]:
    """The festivals of one day in one state, the first one leads: its own day before the days around it, a national day first, then the state's own, then the order staff set."""
    if v.get("stop"): return []
    out, off, order = [], set(v.get("off") or ()), {i: n for n, i in enumerate(v.get("order") or [])}
    for f in book()["festivals"]:
        if f["id"] in off or f["scene"] == "none": continue
        x = row(v, f["id"]); own = bool(x.get("states"))
        if own and not hit(st, x["states"]): continue
        b, a = x.get("span", [0, 0])
        for y in {(d - dt.timedelta(a)).year, (d + dt.timedelta(b)).year}:
            for on, r in days(v, x, st, y):
                if -b <= (n := (d - on).days) <= a: out.append({"x": x, "on": on, "n": n, "r": r, "sort": (n != 0, x["kind"] != "national", not own, order.get(x["id"], 999), CLASSES.index(x["cls"]), abs(n), x["id"])})
    if (h := v.get("hand")) and h["date"] == d.isoformat() and h["id"] in (v.get("looked") or ()) and (not (x := row(v, h["id"])).get("states") or hit(st, x["states"])) and not x.get("calm"):      # staff put it on for today, by name, and somebody looked at it as it is now
        out = [{"x": x, "on": d, "n": 0, "r": {"hand": True}, "own": own_day(v, x["id"], [st], d), "sort": (-1,)}, *(o for o in out if o["x"]["id"] != x["id"])]
    return sorted(out, key=lambda o: o["sort"])

def langs(v: dict, st: str, lang: str = "") -> list[str]:
    return list(dict.fromkeys(l for l in (lang, *(book()["langs"].get(next((c for c in codes(st) if c in book()["langs"]), ""), []))) if l and l != "en"))

def shown_words(v: dict, x: dict, lang: str) -> str | None:
    """A greeting in that language, only when it is a well-known one or a named member of staff approved it."""
    return x["greet"].get(lang) if lang == "en" or f"{x['id']}|{lang}" in (v.get("okay") or {}) else None

def pic(x: dict) -> str:
    """The scene as a still picture (scripts/festival_pictures.py), beside the live engine's page. Not when staff gave the festival other colours: then the small drawing stands in."""
    i = x.get("like") or x["id"]; return f"live-engine/{MARK}/fest/{i}.webp" if i in PICS and x["look"] == book()["by"][i]["look"] else ""

# the six things drawn in 3D (tools/people3d/things.py), by what a festival's own scene and small drawing already show. A festival without one of them, and a quiet day, has none.
THINGS = {"pot": ("pot", "potboil", "pongal", "pongalpot", "panapot", "curdpot", "bonampot", "smokepots", "kalasha"), "lamp": ("diya", "lampstick", "lamprows", "riverlamps", "waterlamps", "ghatlamps", "fieldlamp", "earthlamps", "butterlamps", "palmlamps"),
          "drum": ("dhol", "drums", "hundreddrums"), "kite": ("kite", "kites", "nightkites"), "star": ("starpaper", "firework"), "basket": ("basket", "marigold", "flowerstack", "pookalam", "flowerfans", "doorflowers", "garland")}
def things(x: dict) -> list[str]:
    from .live_page import FILES
    seen = {x["scene"].removeprefix("page:"), x["art"]} if not x.get("calm") and x["kind"] != "remembrance" else set(); return [f"live-engine/{MARK}/a/t_{k}.webp" for k, words in THINGS.items() if seen & set(words) and f"a/t_{k}.webp" in FILES][:2]

@functools.lru_cache(1)
def _moon() -> set: return {(r["id"], r["date"]) for r in almanac()["rows"] if r.get("moon")}
def why(x: dict, on: dt.date, r: dict | None) -> dict:
    """Why the app looks like this today, in facts: the kind of day, where its date was checked (a short public name; what staff typed stays with staff), and whether the moon may still move it."""
    said = {"source": almanac()["sources"].get(r.get("src") or "", {}).get("say") or "LoopVib's team"} if r else {}      # a fixed day has no list: it is the same every year
    return {"cls": x["cls"], "states": x.get("states", []), **said, **({"moon": True} if (x["id"], on.isoformat()) in _moon() else {})}

def _name(x: dict, st: str) -> str: return next((n for s, n in (x.get("local") or {}).items() if hit(st, [s])), x["name"])      # Khichdi in Uttar Pradesh, Sankranti in Andhra

def payload(v: dict, hits: list[dict], st: str, d: dt.date, lang: str = "") -> dict | None:
    if not hits: return None
    h = hits[0]; x = h["x"]; own = next(((l, w) for l in langs(v, st, lang) if (w := shown_words(v, x, l))), None)
    part = (x.get("parts") or {}).get(str(h["n"]))
    return {"id": x["id"], "name": _name(x, st), "kind": x["kind"], "colors": x["colors"], "look": x["look"], "theme": tokens(x["look"]), "fall": x.get("fall", ""), "art": x["art"], "pat": x["pat"],
            "scene": x["scene"], "frame": x["frame"], "icon": x.get("icon", ""), "type": x.get("type", ""), "greet": x["greet"]["en"], **({"own": own[1], "lang": own[0]} if own else {}), **({"part": part} if part else {}), "main": h["n"] == 0 and h.get("own", True), **({"local": True} if x.get("like") else {}),
            "pic": pic(x), **({"things": t} if (t := things(x)) else {}), "why": why(x, h["on"], h["r"]), "also": [o["x"]["name"] for o in hits[1:4]], "startAt": ms(d), "endAt": ms(h["on"] + dt.timedelta(x.get("span", [0, 0])[1] + 1))}

def _hand(c: dict) -> dict:
    """A theme staff made by hand: it goes before everything, in its own colours."""
    from .config_resolver import expand_theme_layer
    s = (expand_theme_layer(c.get("theme") or {}) or {}).get("social") or {}; g = [x for x in (s.get("accent"), *(s.get("gradient") or [])) if isinstance(x, str) and HEX.match(x)] or ["#A8450A"]; i = find(str(c.get("name") or c["key"])); x = book()["by"].get(i or "", {})
    a, b = g[0], g[-1]; look = [_mix(a, "#0a0a14", .76), _mix(a, "#101020", .45), _mix(a, "#ffffff", .2), _mix(b, "#ffffff", .2), x["look"][4] if x else "#FFF0D6"]
    return {"id": i or c["key"], "name": c.get("name") or c["key"], "kind": x.get("kind", "festival"), "colors": colors(look), "look": look, "theme": tokens(look), "fall": "" if x.get("calm") else x.get("fall", ""), "art": x.get("art", "star"),
            "pat": x.get("pat", [8, 3, 0]), "scene": x.get("scene", "page:diya"), "frame": x.get("frame", "line"), "icon": x.get("icon", ""), "type": x.get("type", ""), "greet": (x.get("greet") or {}).get("en") or c.get("name") or c["key"], "main": True, "also": [], "hand": True, "startAt": c["startAt"], "endAt": c["endAt"]}

def mine(db: Session, uid: str) -> dict: r = db.get(M.KV, (ME, uid)); return dict(r.value or {}) if r else {}

def wants(p: dict, x: dict) -> bool:
    """Is this festival one the person takes: not hidden, and inside the communities they chose themselves? A district they chose only adds its own days, it takes none away"""
    return not (x["id"] in (p.get("hide") or ()) or p.get("mode") == "one" and x["id"] != p.get("one") or p.get("communities") and x.get("community") and x["community"] not in p["communities"])

def person(v: dict, p: dict, st: str, d: dt.date, more=()) -> dict | None:
    """One day as this person sees it: their state (or none), the state they call home, and only what they chose themselves. On a quiet day (mourning, remembrance): nothing at all, the original look."""
    mode = p.get("mode", "region"); own = [st, *([p["home"]] if p.get("home") else [])]
    if p.get("noFestivals") or mode == "original" or (q := quiet(v, own, d)) == "quiet": return None
    places = [""] if mode == "india" else own
    if mode == "one" and (s := row(v, p["one"]).get("states") if p.get("one") in book()["by"] else None) and not any(hit(o, s) for o in own if o): places = list(book()["langs"])      # their own state's day first; elsewhere's only when it is not kept at home
    hits = [o for o in (() if mode == "india" else more) if wants(p, o["x"])]      # days of their own district (festival_more.local)
    for s in dict.fromkeys(places):
        for o in live(v, s, d):
            if not o["x"].get("calm") and wants(p, o["x"]) and not any(h["x"]["id"] == o["x"]["id"] for h in hits): hits.append(o)
    hits.sort(key=lambda o: o["sort"]); where = next((s for s in (st, p.get("home")) if s and hits and (not hits[0]["x"].get("states") or hit(s, hits[0]["x"]["states"]))), (hits[0]["x"].get("states") or [st])[0] if hits else st)
    out = payload(v, hits, where, d, p.get("lang") or ""); return {**out, "fall": ""} if out and (q or mode == "still") else out

def by_hand(v: dict, p: dict, st: str, d: dt.date, camp: dict) -> dict | None:
    """A theme staff made by hand goes before the calendar, never before a quiet day or what the person chose."""
    mode = p.get("mode", "region"); q = quiet(v, [st, *([p["home"]] if p.get("home") else [])], d)
    if v.get("stop") or p.get("noFestivals") or mode == "original" or q == "quiet": return None
    h = _hand(camp); x = book()["by"].get(h["id"], {"id": h["id"]})
    if not wants(p, x) or mode == "india" and x.get("states"): return None
    h = {**h, "main": own_day(v, h["id"], [st, *([p["home"]] if p.get("home") else [])], d)}; return {**h, "fall": ""} if q or mode == "still" else h

def for_config(db: Session, v: dict, user, camp: dict | None, on=lambda k: False) -> dict:
    """{now, next}: today's look and tomorrow's, so the app changes at midnight in India by itself, without asking again. `on`: is this part of festival_more.py on for this person?"""
    from . import festival_more as X
    p = mine(db, user.id) if user else {}; st = (getattr(user, "state", "") or "").upper(); d = today()
    if v.get("stop"): return {"now": None, "next": None}
    plans, t, last = on("festivalPlans"), M.now_ms(), ms(d + dt.timedelta(2)); near = lambda q: X.local(v, p, q, st) if on("festivalDistricts") else ()      # noqa: E731
    def at(t: int) -> dict | None:
        q = dt.datetime.fromtimestamp((t + IST) / 1000, dt.timezone.utc).date()
        if camp and camp["endAt"] > t and (h := by_hand(v, p, st, q, camp)): return h
        return (plans and X.planned(v, p, st, user, t)) or person(v, p, st, q, near(q))
    # every moment until the end of tomorrow at which the look can change: midnight, a planned look that starts or ends, the end of a theme made by hand. Each stretch is asked on its own day, so none runs over a quiet day
    cuts = sorted({c for c in (ms(d + dt.timedelta(1)), last, *([camp["endAt"]] if camp else []), *(w[k] for w in (v.get("plans") or [] if plans else ()) for k in ("startAt", "endAt"))) if t < c <= last}); parts, s = [], t
    same = lambda a, b: a and b and all(a.get(k) == b.get(k) for k in ("id", "name", "hand", "main", "fall", "part", "own"))      # noqa: E731
    for c in cuts:
        x = at(s)
        if x and parts and same(parts[-1], x) and parts[-1]["endAt"] == s: parts[-1]["endAt"] = c
        elif x: parts.append({**x, "endAt": c, **({"startAt": s} if s > t else {})})
        s = c
    for x, y in zip(parts[-2::-1], parts[:0:-1]):      # until: when this festival is over, also where its later days differ a little (a borrowed app icon goes back then)
        if x["id"] == y["id"] and x["endAt"] == y["startAt"]: x["until"] = y.get("until", y["endAt"])
    a = parts[0] if parts and parts[0]["startAt"] <= t else None; b = next((x for x in parts if x is not a), None)
    dress = lambda x: x and {**x, **({"raji": True} if x["main"] and p.get("raji") is not False and on("festivalRaji") else {}), **({"move": X.MOVES.get(x["fall"], "fade")} if on("festivalMotion") else {})}      # noqa: E731
    return {"now": dress(a), "next": dress(b)}

def current(db: Session, u) -> dict | None:
    """Today's look of this person, for the frame of a post, the Glow list, RAJI and the ready words. None while the switch is off for them."""
    from .realtime import feature
    from . import config_resolver as R
    if not feature(db, u, "festivalLooks"): return None
    camps = (R.kv(db, "appcfg", "themeCampaigns") or {}).get("items", [])
    return for_config(db, pack(db), u, R.active_campaign(camps, R.zone_for("IN", R.zones(db), u.state or "")), lambda k: feature(db, u, k) is True)["now"]

def ahead(v: dict, places: list[str], d: dt.date, n: int = 366, hide=()) -> list[dict]:
    """The coming days that are sure (fixed, or confirmed), each once, in order."""
    out, end = {}, d + dt.timedelta(n); v = _by_id(v)
    for f in [] if v.get("stop") else book()["festivals"]:
        if f["id"] in (v.get("off") or ()) or f["kind"] == "day": continue      # a day the banks are closed is no festival
        x = row(v, f["id"])
        for st in places:
            if x.get("states") and not hit(st, x["states"]): continue
            for y in (d.year, d.year + 1):
                for on, _r in days(v, x, st, y):
                    if d <= on + dt.timedelta(x.get("span", [0, 0])[1]) and on < end: out.setdefault((on, x["id"]), {"id": x["id"], "name": x["name"], "date": on.isoformat(), "kind": x["kind"], "why": why(x, on, _r), "pic": pic(x), "states": x.get("states", []), "colors": x["colors"], "look": x["look"], "calm": bool(x.get("calm")), "art": x["art"], "pat": x["pat"], "type": x.get("type", ""), **({"districts": x["districts"]} if x.get("districts") else {}), "hidden": x["id"] in hide})
    return [out[k] for k in sorted(out)]


# ---------------------------------------------------------------- the person
def _need(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "festivalLooks"): raise HTTPException(404, "Not available")

class Mine(BaseModel):
    noFestivals: bool | None = None; mode: str | None = Field(None, pattern="^(" + "|".join(MODES) + ")$"); one: str | None = Field(None, max_length=40); home: str | None = Field(None, max_length=2)
    hide: list[str] | None = Field(None, max_length=300); communities: list[str] | None = Field(None, max_length=60); district: str | None = Field(None, max_length=60); districtState: str | None = Field(None, max_length=2); lang: str | None = Field(None, max_length=3); raji: bool | None = None      # false: RAJI says no first line

@router.get("/me/festivals")
def my_festivals(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); v, p, st = pack(db), mine(db, u.id), (u.state or "").upper(); d = today()
    def scene(i): x = row(v, i); own = next((w for l in langs(v, st, p.get("lang") or "") if (w := shown_words(v, x, l))), None); return {"scene": x["scene"], "greet": x["greet"]["en"], **({"own": own} if own else {})}
    from . import festival_more as X; from .realtime import feature; from .state_holidays import closed
    here = [{"id": f"local:{r['k']}", "hidden": f"local:{r['k']}" in (p.get("hide") or ()), "local": True, "name": r["name"], "date": r["date"], "kind": "state", "states": [r["state"]], "colors": row(v, r["like"])["colors"], "pat": row(v, r["like"])["pat"], "greet": r["name"], "scene": row(v, r["like"])["scene"]} for r in X.chosen(v, p, st) if r["date"] >= d.isoformat()] if feature(db, u, "festivalDistricts") is True else []
    return {"state": st, "closed": closed(v, st), "now": current(db, u), "mine": {k: p[k] for k in Mine.model_fields if k in p}, "states": sorted(book()["langs"]), "communities": sorted({x["community"] for x in book()["festivals"] if x.get("community")}),
            "pics": f"live-engine/{MARK}/fest/", "names": [[x["id"], x["name"], x.get("states", []), x["id"] in PICS, bool(x.get("calm"))] for x in book()["festivals"] if x["scene"] != "none"], "items": sorted([*here, *({**x, **scene(x["id"])} for x in ahead(v, list(dict.fromkeys([st, *([p["home"]] if p.get("home") else [])])), d, hide=set(p.get("hide") or ()))[:80])], key=lambda x: x["date"])}

@router.put("/me/festivals")
def put_festivals(b: Mine, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    """Only what the person typed or tapped is kept; a community, a district or a language is never worked out about anyone."""
    _need(db, u); new = b.model_dump(exclude_unset=True); by = book()["by"]; mine_ = mine(db, u.id)
    where = new.pop("districtState", None)
    if "district" in new: new["districtState"] = (where or mine_.get("home") or u.state or "") if new["district"] else None      # two states have a district of the same name: it is kept with its state
    if any(new.get(k) and not hit(new[k].upper(), book()["langs"]) for k in ("home", "districtState")): raise HTTPException(422, "Unknown state")
    if any(i not in by and not LOCAL.match(i) for i in [*(new.get("hide") or []), *([new["one"]] if new.get("one") else [])]): raise HTTPException(422, "Unknown festival")
    r = kv_lock(db, ME, u.id); v = dict(r.value or {}); was = set(v.get("hide") or ())
    for k, val in new.items(): v.pop(k, None) if val in (None, "", []) else v.__setitem__(k, val.upper() if k in ("home", "districtState") else val)
    r.value = v
    for i in {i for i in v.get("hide") or () if i in by} - was: _count(db, i, "hidden")
    db.commit(); return my_festivals(u, db)

LOCAL = re.compile(r"^local:[0-9a-f]{1,12}$")
class One(BaseModel): id: str = Field(max_length=40)

@router.post("/me/festivals/sticker")
def sticker(b: One, u: M.User = Depends(write_limit("photo_sticker")), db: Session = Depends(get_db)):
    """The scene of a festival, round, among the person's own stickers (social_more photoSticker): sent only when they tap it, and only where stickers may go."""
    import os, secrets
    import cv2, numpy as np
    from . import render, storage
    from .social_more import MOST_STICKERS, STICK, _kv, _stickers, need
    _need(db, u); need(db, u, "photoSticker"); x = book()["by"].get(b.id)
    if not x or b.id not in PICS or x.get("calm"): raise HTTPException(404, "No sticker for this day")
    if len(_kv(db, STICK, u.id).get("ids") or []) >= MOST_STICKERS: raise HTTPException(409, f"Up to {MOST_STICKERS} stickers. Remove one first")
    img = cv2.imdecode(np.frombuffer(PICS[b.id], np.uint8), cv2.IMREAD_COLOR); h, w = img.shape[:2]; img = cv2.resize(img[(h - w) // 2:(h + w) // 2], (512, 512), interpolation=cv2.INTER_CUBIC)
    mask = np.zeros((512, 512), np.uint8); cv2.circle(mask, (256, 256), 252, 255, -1, cv2.LINE_AA); cv2.circle(img, (256, 256), 248, (255, 255, 255), 9, cv2.LINE_AA); tmp = os.path.join(render.media_dir(), f"stick-{secrets.token_hex(6)}.png")
    if not cv2.imwrite(tmp, np.dstack([img, mask])): raise HTTPException(503, "Busy just now. Please try again in a moment")
    new, url = render._new_media(db, u.id, tmp, "image", "image/png", "png", None); new.public = False; new.name = "sticker.png"; db.flush()
    row_ = kv_lock(db, STICK, u.id); row_.value = {"ids": [new.id, *((row_.value or {}).get("ids") or [])][:MOST_STICKERS]}; _count(db, b.id, "sticker"); db.commit()
    name = url.split("/")[-1]; storage.commit(os.path.join(render.media_dir(), name), name, "image/png"); return _stickers(db, u)[0]

class Used(BaseModel): id: str = Field(max_length=40); what: str = Field(pattern="^(card|words|icon|poster)$")

def _count(db: Session, i: str, what: str): r = kv_lock(db, "festival_use", i); r.value = {**(r.value or {}), what: (r.value or {}).get(what, 0) + 1}

@router.post("/me/festivals/used")
def used(b: Used, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    _need(db, u)
    if LOCAL.match(b.id): return {"ok": True}      # a day of a district is not counted: few people live there
    if b.id not in book()["by"]: raise HTTPException(422, "Unknown festival")
    _count(db, b.id, b.what); db.commit(); return {"ok": True}      # a number for the festival, never who

def _text(v: dict, who: str, lang: str) -> tuple[str, bool]:
    """(the words, may they be shown). English comes checked; any other language waits for a named member of staff."""
    own = ((v.get("texts") or {}).get(f"{who}|{lang}") or {}).get("text"); t = own or book()["texts"][who].get(lang, "")
    return t, bool(t) and (lang == "en" and not own or f"text:{who}|{lang}" in (v.get("okay") or {}))

def words(v: dict, x: dict, st: str, name: str = "", lang: str = "") -> list[dict]:
    out = []
    for l in ("en", *langs(v, st, lang)):
        g = shown_words(v, x, l)
        for who in () if x.get("calm") or x["kind"] == "day" else WHO:      # no greeting on a quiet day, nor when the banks are closed
            t, ok = _text(v, who, l)
            if g and ok: out.append({"who": who, "lang": l, "text": t.replace("{greeting}", g).replace("{festival}", x["name"]).replace("{name}", name or "LoopVib")})
    return out

@router.get("/me/festivals/words")
def my_words(id: str = Query(max_length=40), lang: str = Query("", max_length=3), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); v = pack(db)
    if id not in book()["by"]: raise HTTPException(404, "Unknown festival")
    x = row(v, id); at = {k.split("|")[1] for k in (v.get("texts") or {}) if "|" in k} | {l for w in WHO for l in book()["texts"][w]}
    can = ["en", *sorted(l for l in x["greet"] if l != "en" and l in at and shown_words(v, x, l) and any(_text(v, w, l)[1] for w in WHO))] if not x.get("calm") else []      # every language with a greeting and a text somebody approved: no other is offered, and none is ever translated by a machine
    got = words(v, x, u.state or "", u.name or "", lang or mine(db, u.id).get("lang") or ""); return {"items": [w for w in got if w["lang"] == lang] if lang else got, "langs": can, "calm": bool(x.get("calm"))}


# ---------------------------------------------------------------- the admin
def problems(v: dict, x: dict, d: dt.date) -> list[dict]:
    """The check before a festival may show: what is wrong and how to mend it, each under a fixed key the shared checks name it by. `stop`: it does not show, or shows wrongly, until that is done."""
    out = []; add = lambda key, what, fix, stop=False: out.append({"key": key, "what": what, "fix": fix, "stop": stop})
    if x["scene"] == "none": return out
    if not any(on >= d for st in x.get("states") or [""] for y in (d.year, d.year + 1) for on, _r in days(v, x, st, y)): add("day", *(("Waits for a second person", "Somebody else checks the day and confirms it too") if ((v.get("fixed") or {}).get(x["id"]) or any(r["id"] == x["id"] and r.get("by") for r in v.get("half") or [])) else ("No confirmed day ahead", "Check the day in an official list and confirm it")), True)
    if bad := unreadable(x["look"]): add("contrast", f"Hard to read: {', '.join(bad[:3])}", "Choose a lighter light colour or a darker deep colour", True)
    if x.get("calm") and x.get("fall"): add("calm", "A day of remembrance with falling shapes", "Set the effect to none", True)
    if x.get("fall") not in (None, *FALLS): add("effect", "Unknown effect", "Choose one from the list", True)
    if x.get("calm"): return [p for p in out if p["stop"]]      # on this day the app keeps its original look: no colours, words or effect to check
    if wait := [l for l in x["greet"] if l != "en" and f"{x['id']}|{l}" not in (v.get("okay") or {})]: add("speaker", f"Words wait for a native speaker: {', '.join(wait)}", "Approve them after someone who speaks the language has read them")
    if not x.get("calm") and (none := [s for s in x.get("states", []) if not any(shown_words(v, x, l) for l in langs(v, s))]): add("language", f"Only English is shown in {', '.join(none)}", "Add the greeting in the state's language")
    return out

def clashes(v: dict, d: dt.date, n: int = 800) -> list[dict]:
    """Quiet days ahead that fall on a festival of the same state, sure or suggested: staff decide each; until then the quiet day wins."""
    v = v if "ix" in v else _by_id(v); end = d + dt.timedelta(n); out = []; langs_ = list(book()["langs"]); off = set(v.get("off") or ()); rows = [row(v, f["id"]) for f in book()["festivals"] if f["id"] not in off and f["scene"] != "none"]
    def on(x, s): return {q for y in range(d.year, end.year + 1) for q, _r in [*days(v, x, s, y), *guesses(v, x, s, y)] if d <= q < end}
    fair = {}      # state -> {day: names}
    for s in langs_:
        for x in rows:
            if x.get("calm") or x.get("states") and not hit(s, x["states"]): continue
            for q in {q + dt.timedelta(k) for q in on(x, s) for k in range(-x.get("span", [0, 0])[0], x.get("span", [0, 0])[1] + 1)}: fair.setdefault((s, q), []).append(x["id"])
    for x in rows:
        if not x.get("calm"): continue
        got: dict = {}
        for s in langs_:
            if x.get("states") and not hit(s, x["states"]): continue
            for q in on(x, s):
                for k in range(-x.get("span", [0, 0])[0], x.get("span", [0, 0])[1] + 1):
                    for i in fair.get((s, q + dt.timedelta(k)), ()): got.setdefault(q, {}).setdefault(i, set()).add(s)
        for q, w in got.items(): key = f"{x['id']}|{q.isoformat()}"; out.append({"key": key, "id": x["id"], "name": x["name"], "date": q.isoformat(), "with": [{"id": i, "name": book()["by"][i]["name"], "states": sorted(ss) if len(ss) < len(langs_) else []} for i, ss in w.items()], "to": ((v.get("clash") or {}).get(key) or {}).get("to", ""), "by": ((v.get("clash") or {}).get(key) or {}).get("by", "")})
    return sorted(out, key=lambda c: c["date"])

def _all(v: dict) -> dict: return {k: v[k] for k in ("stop", "order", "off", "over", "dates", "fixed", "clash", "texts", "okay", "hand", "plans", "local", "hols") if k in v}

def _save(db: Session, a: M.User, what, change) -> None:
    """Every change of staff goes through here: the version before is kept, the settings are read afresh, the audit log says who and what."""
    from .routes_config import bump
    r = kv_lock(db, NS, "all"); was = dict(r.value or {}); now = json.loads(json.dumps(was)); change(now); what = what() if callable(what) else what
    h = kv_lock(db, NS, "past"); items = (h.value or {}).get("items", []); n = (items[0]["v"] if items else 0) + 1
    h.value = {"items": [{"v": n, "at": M.now_ms(), "by": a.handle, "what": what[:120], "value": _all(was)}, *items][:KEEP]}
    r.value = _all(now); bump(db); audit(db, a.handle, "festival.looks", what[:300]); db.commit()

@router.get("/admin/festivals")
def admin_all(year: int = Query(0, ge=0, le=2100), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    v, d = _by_id(pack(db)), today(); y = year or d.year; use = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == "festival_use"))}; al = almanac(); past = db.get(M.KV, (NS, "past"))
    sure = {(r["id"], r["date"][:4], s) for r in v["dates"] for s in r["states"] or [""]}
    half = {(r["id"], r["date"], tuple(sorted(r["states"]))): r["by"] for r in v["half"] if r.get("by")}
    ask = [{**r, "states": r.get("states", []), **({"half": h} if (h := half.get((r["id"], r["date"], tuple(sorted(r.get("states", [])))))) else {}), **({"differ": o} if (o := differ().get((r["id"], r["date"], tuple(r.get("states", []))))) else {})} for r in al["rows"] if r["date"] >= d.isoformat() and not all((r["id"], r["date"][:4], s) in sure for s in r.get("states") or [""])]
    items = []; day0 = [f["id"] for f in book()["festivals"] if f.get("day") and f["scene"] != "none" and not ready((v.get("fixed") or {}).get(f["id"]), f["id"])]
    for f in book()["festivals"]:
        x = row(v, f["id"]); on = sorted({(z.isoformat(), tuple(r["states"]) if r else ()) for st in x.get("states") or ["", *{s for r in v["dates"] if r["id"] == x["id"] for s in r["states"]}] for z, r in days(v, x, st, y)})
        items.append({**{k: x[k] for k in ("id", "name", "kind", "cls", "colors", "look", "scene", "art", "pat", "frame", "greet")}, "states": x.get("states", []), "fixed": x.get("day", ""), "months": x.get("months", []), "span": x.get("span", [0, 0]), "fall": x.get("fall", ""), "icon": x.get("icon", ""), "calm": bool(x.get("calm")),
                      "districts": x.get("districts", []), "community": x.get("community", ""), "note": x.get("note", ""), "care": x.get("care", ""), "doubt": x.get("doubt", ""), "two": two(x["id"]), "sure": (v.get("fixed") or {}).get(x["id"]), "local": x.get("local", {}), "other": x.get("other", {}), "check": x.get("check", []), "on": f["id"] not in (v.get("off") or ()), "changed": f["id"] in (v.get("over") or {}), "days": [{"date": z, "states": list(s)} for z, s in on], "use": use.get(f["id"], {}), "problems": problems(v, x, d)})
    seen = {r.key[9:]: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == "look_seen", M.KV.key.startswith("festival:")))}
    for x in items: s = seen.get(x["id"]); x["seen"] = {"by": s["by"], "at": s["at"], "ok": s["ok"], "same": all(s.get(k) == x[k] for k in ("look", "fall", "icon"))} if s else None
    how = dict(db.execute(select(M.KV.value["mode"].as_string().label("how"), func.count()).where(M.KV.ns == ME).group_by("how")).all())
    return {"year": y, "stop": bool(v.get("stop")), "hand": h if (h := v.get("hand")) and h["date"] == d.isoformat() else None, "pics": f"live-engine/{MARK}/fest/", "order": v.get("order", []), "items": items, "ask": ask, "dates": v["dates"], "half": v["half"], "wait": [i for i in day0 if not two(i)], "doubted": [i for i in day0 if two(i)], "clash": clashes(v, d), "sources": al["sources"], "read": al["read"], "falls": FALLS, "langs": book()["langs"], "names": {x[0]: x[1] for x in STATES}, "okay": v.get("okay", {}),
            "icons": sorted({x["icon"] for x in book()["festivals"] if x.get("icon")}), "texts": [{"who": w, "lang": l, "text": _text(v, w, l)[0], "ok": _text(v, w, l)[1]} for w, t in book()["texts"].items() for l in t], "modes": {str(k or "region"): n for k, n in how.items()},
            "past": [{k: p[k] for k in ("v", "at", "by", "what")} for p in ((past.value or {}).get("items", []) if past else [])]}

class Put(BaseModel): clash: dict[str, str] | None = Field(None, max_length=100); stop: bool | None = None; hand: str | None = Field(None, max_length=40); order: list[str] | None = Field(None, max_length=400); on: dict[str, bool] | None = None; over: dict[str, dict | None] | None = None

def _over(i: str, o: dict) -> dict:
    if bad := set(o) - EDIT: raise HTTPException(422, f"Can't change {sorted(bad)[0]}")
    c, f, b = o.get("look"), o.get("fall"), book()["by"][i]
    if c is not None and not (isinstance(c, list) and len(c) == 5 and all(isinstance(x, str) and HEX.match(x) for x in c)): raise HTTPException(422, "Five colours like #A8450A")
    if c and (bad := unreadable(c)): raise HTTPException(422, f"Hard to read: {bad[0]}. Choose a lighter light colour or a darker deep colour.")
    if f is not None and f not in FALLS: raise HTTPException(422, "Unknown effect")
    if f and b.get("calm"): raise HTTPException(422, "A day of remembrance stays calm: no falling shapes")
    if "states" in o and not (isinstance(o["states"], list) and all(isinstance(s, str) and hit(s, book()["langs"]) for s in o["states"])): raise HTTPException(422, "Unknown state")
    if any(not isinstance(o.get(k, 0), int) or not 0 <= o.get(k, 0) <= 15 for k in ("before", "after")): raise HTTPException(422, "0 to 15 days")
    if "icon" in o and not (isinstance(o["icon"], str) and re.match(r"^[A-Za-z]{0,30}$", o["icon"])): raise HTTPException(422, "Unknown icon")
    return {**o, **({"states": [s.upper() for s in o["states"]]} if "states" in o else {})}

def _known(*ids: str):
    if bad := next((i for i in ids if i not in book()["by"]), None): raise HTTPException(422, f"Unknown festival: {bad[:40]}")

@router.put("/admin/festivals")
def admin_put(b: Put, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    _known(*(b.order or []), *(b.on or {}), *(b.over or {}), *([b.hand] if b.hand else []))
    if b.hand and (book()["by"][b.hand].get("calm") or book()["by"][b.hand]["scene"] == "none"): raise HTTPException(422, "A quiet day keeps the original look")
    over = {i: _over(i, o) if o else None for i, o in (b.over or {}).items()}
    for k, to in (b.clash or {}).items():
        i, _, on = k.partition("|"); _known(i)
        if not book()["by"][i].get("calm") or not _day(on) or to not in ("festival", "quiet", ""): raise HTTPException(422, "Choose the festival or the quiet day")
    def change(v):
        for k, to in (b.clash or {}).items(): v.setdefault("clash", {}).pop(k, None); to and v["clash"].__setitem__(k, {"to": to, "by": a.handle, "at": M.now_ms()})
        if b.stop is not None: v["stop"] = b.stop
        if b.hand is not None: v.pop("hand", None); b.hand and v.__setitem__("hand", {"id": b.hand, "date": today().isoformat(), "by": a.handle})
        if b.order is not None: v["order"] = list(dict.fromkeys(b.order))
        if b.on: v["off"] = sorted((set(v.get("off") or ()) | {i for i, on in b.on.items() if not on}) - {i for i, on in b.on.items() if on})
        for l in [f"{i}|{l}" for i, o in over.items() if o is None for l in ((v.get("over") or {}).get(i) or {}).get("greet", {})]: v.get("okay", {}).pop(l, None)      # changed words go back too, and their approval with them
        for i, o in over.items(): v.setdefault("over", {}).pop(i, None) if o is None else v.setdefault("over", {}).__setitem__(i, {**v["over"].get(i, {}), **o})
        if b.hand: need_look(db, v, b.hand)      # stopping, switching off and the quiet day never wait for this
    _save(db, a, "; ".join(x for x in ("all stopped" if b.stop else "running" if b.stop is False else "", f"{b.hand} put on for today" if b.hand else "taken off" if b.hand == "" else "", "order" if b.order is not None else "", ", ".join(f"{i} {'on' if on else 'off'}" for i, on in (b.on or {}).items()), "changed " + ", ".join(over) if over else "", ", ".join(f"{k}: {to or 'open again'}" for k, to in (b.clash or {}).items())) if x), change)
    return admin_all(0, a, db)

class DateRow(BaseModel): id: str = Field(max_length=40); date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$"); states: list[str] = Field(default_factory=list, max_length=40); source: str = Field("", max_length=300)
class Dates(BaseModel):
    rows: list[DateRow] = Field(default_factory=list, max_length=400); src: str | None = Field(None, max_length=20); year: int | None = None; drop: list[DateRow] = Field(default_factory=list, max_length=400)
    fixed: bool = False; fixed_ids: list[str] = Field(default_factory=list, max_length=300); fixed_off: list[str] = Field(default_factory=list, max_length=300)      # `fixed`: every fixed day nobody doubts, in one tap

@router.post("/admin/festivals/dates")
def admin_dates(b: Dates, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Confirms days: one by one, moved, for some states only, or all of one source. The name is the one signed in, never typed. A moving or disputed day needs a second, different person;
    only the owner may be both, and then `alone` stands beside it."""
    al, d = almanac(), today(); rows = [r.model_dump() for r in b.rows]; own = a.role == "owner"; sign = {"by": a.handle, "at": M.now_ms()}; many = bool(b.src or b.fixed)
    if b.src:
        if b.src not in al["sources"]: raise HTTPException(422, "Unknown source")
        rows += [{"id": r["id"], "date": r["date"], "states": r.get("states", []), "source": al["sources"][b.src]["name"]} for r in al["rows"] if r["src"] == b.src and r["date"] >= d.isoformat() and (not b.year or r["date"][:4] == str(b.year)) and (r["id"], r["date"], tuple(r.get("states", []))) not in differ()]      # days the lists do not agree on are left for one decision each
    _known(*(r["id"] for r in rows), *(r.id for r in b.drop), *b.fixed_ids, *b.fixed_off); fixed = [x["id"] for x in book()["festivals"] if x.get("day") and (x["id"] in b.fixed_ids or b.fixed and not two(x["id"]))]
    if set(b.fixed_ids) - set(fixed): raise HTTPException(422, "This festival has no fixed day")
    for r in rows:
        on = _day(r["date"])
        if not on or not d - dt.timedelta(1) <= on <= d + dt.timedelta(800): raise HTTPException(422, f"Choose a real day in the next two years: {r['date']}")
        if any(not hit(s, book()["langs"]) for s in r["states"]): raise HTTPException(422, "Unknown state")
        if len(r["source"].strip()) < 4: raise HTTPException(422, "Say where you checked the day")
    if not rows and not b.drop and not fixed and not b.fixed_off: raise HTTPException(422, "Nothing to save")
    done = {"first": 0, "sure": 0, "same": 0}
    def check(was: dict | None, i: str) -> dict:
        """One more name under a day: the first, the second, or none when the same person comes again."""
        if was and was.get("by") and (was.get("by2") or not two(i)): done["same"] += 1; return was
        if was and was.get("by") and was["by"] != a.handle: done["sure"] += 1; return {**was, "by2": a.handle, "at2": M.now_ms()}
        if not two(i): done["sure"] += 1; return {**(was or {}), **sign}
        if own: done["sure"] += 1; return {**(was or {}), **sign, "by2": a.handle, "at2": M.now_ms(), "alone": True}
        if was and was.get("by"):
            if not many: raise HTTPException(422, "Another person has to check it too")
            done["same"] += 1; return was
        done["first"] += 1; return {**(was or {}), **sign}
    srcs = {(r["id"], r["date"], tuple(sorted(r.get("states", [])))): r["src"] for r in reversed(al["rows"])}
    def change(v):
        gone = {(r.id, r.date, tuple(sorted(r.states))) for r in b.drop}; key = lambda r: (r["id"], r["date"], tuple(sorted(r["states"]))); typed = {key(r): r for r in pack(db)["half"] if r.get("by")}; have = {**typed, **{key(r): r for r in v.get("dates") or []}}; new = {}
        for r in rows:
            q = {"id": r["id"], "date": r["date"], "states": sorted({s.upper() for s in r["states"]}), "source": r["source"].strip()}; k = key(q); q = {**q, **({"src": srcs[k]} if k in srcs else {})}
            new[k] = check(have.get(k) and {**q, **have[k]} or q, r["id"])
        year = {(k[0], k[1][:4], k[2]) for k in new}
        v["dates"] = sorted([r for r in v.get("dates") or [] if r["date"] >= (d - dt.timedelta(60)).isoformat() and key(r) not in gone and (r["id"], r["date"][:4], tuple(sorted(r["states"]))) not in year] + list(new.values()), key=lambda r: r["date"])
        ok = v.setdefault("fixed", {})
        for i in fixed: ok[i] = check(ok.get(i), i)
        for i in b.fixed_off: ok.pop(i, None)
    names = ", ".join([f"{r['id']} {r['date']}" for r in rows[:6]] + fixed[:6])
    _save(db, a, lambda: f"{done['sure']} days confirmed{' from ' + b.src if b.src else ''}{', by the owner alone where two are needed' if own else ''}, {done['first']} wait for a second person, {len(b.drop) + len(b.fixed_off)} taken back: {names}", change)
    return admin_all(0, a, db)

class Words(BaseModel): ids: list[str] | None = Field(None, max_length=400); id: str | None = Field(None, max_length=40); who: str | None = Field(None, max_length=20); lang: str = Field(pattern="^[a-z]{2,3}$"); text: str | None = Field(None, max_length=300); ok: bool = True

@router.post("/admin/festivals/words")
def admin_words(b: Words, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """A greeting (id) or a ready text (who): changed, and approved by the one signed in after a native speaker read it."""
    if b.ids:      # one who speaks the language read the list: all of these greetings at once
        _known(*b.ids); by, have = pack(db), [i for i in dict.fromkeys(b.ids)]; have = [i for i in have if b.lang in row(by, i)["greet"]]
        def many(v):
            for i in have: v.setdefault("okay", {}).pop(f"{i}|{b.lang}", None); b.ok and v["okay"].__setitem__(f"{i}|{b.lang}", {"by": a.handle, "at": M.now_ms()})
        if not have: raise HTTPException(422, "None of these has words in that language")
        _save(db, a, f"{len(have)} greetings in {b.lang} {'approved' if b.ok else 'taken back'}", many); return admin_all(0, a, db)
    if bool(b.id) == bool(b.who) or b.who and b.who not in book()["texts"]: raise HTTPException(422, "Name a festival or a kind of text")
    if b.id: _known(b.id)
    t = (b.text or "").strip()
    if b.who and t and "{greeting}" not in t: raise HTTPException(422, "Keep {greeting} in the text")
    key = f"{b.id}|{b.lang}" if b.id else f"text:{b.who}|{b.lang}"
    if not t and not (b.lang in row(pack(db), b.id)["greet"] if b.id else book()["texts"][b.who].get(b.lang)): raise HTTPException(422, "Type the words first")
    def change(v):
        if t and b.id: o = v.setdefault("over", {}).setdefault(b.id, {}); o["greet"] = {**o.get("greet", {}), b.lang: t[:120]}
        if t and b.who: v.setdefault("texts", {})[f"{b.who}|{b.lang}"] = {"text": t}
        v.setdefault("okay", {}).pop(key, None)
        if b.ok: v["okay"][key] = {"by": a.handle, "at": M.now_ms()}
    _save(db, a, f"words {key} {'approved' if b.ok else 'taken back'}", change); return admin_all(0, a, db)

@router.post("/admin/festivals/back/{n}")
def admin_back(n: int, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, "past")); p = next((x for x in ((r.value or {}).get("items", []) if r else []) if x["v"] == n), None)
    if not p: raise HTTPException(404, "That version is not kept any more")
    def change(v): v.clear(); v.update(p["value"])
    _save(db, a, f"back to the version before: {p['what']}", change); return admin_all(0, a, db)

@router.get("/admin/festivals/see")
def admin_see(day: str = Query(pattern=r"^\d{4}-\d{2}-\d{2}$"), state: str = Query("", max_length=2), lang: str = Query("", max_length=3), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    """What a person of that state sees on that day, with the days staff still have to confirm (`ask`) told apart. Changes nothing."""
    d = _day(day)
    if not d: raise HTTPException(422, "Not a day")
    v = pack(db); seen = person(v, {"lang": lang} if lang else {}, state.upper(), d); q = quiet(v, [state.upper()], d)
    return {"look": seen, "quiet": q, "words": words(v, row(v, seen["id"]), state, "", lang) if seen else [], "ask": [{**r, "name": book()["by"][r["id"]]["name"]} for r in almanac()["rows"] if r["date"] == day and (not r.get("states") or hit(state, r["states"])) and (not (s := book()["by"][r["id"]].get("states")) or hit(state, s))]}


# ---------------------------------------------------------------- RAJI: only while it is on; it tells and suggests, it never switches anything
ASK = re.compile(r"\b(when|next|coming|upcoming)\b.*\bfestivals?\b|\bfestivals?\b.*\b(next|coming|upcoming)\b", re.I); NOT = re.compile(r"\b(wear|story|cook|recipe|gift|buy|price|offer|sale|poster|photo|write|make|book|ticket)\b", re.I); CARD = re.compile(r"\bfestival (card|scene|greeting)\b", re.I)
def raji_ask(db: Session, u: M.User, text: str) -> dict | None:
    from .realtime import feature
    if not (CARD.search(text) or ASK.search(text) and not NOT.search(text)) or not feature(db, u, "festivalLooks"): return None
    now = current(db, u)
    if CARD.search(text): return {"say": f"Here is the festival card{' for ' + now['name'] if now else ''}. You choose what to do with it.", "open": "Engines", "params": {"kind": "festivalScene"}} if feature(db, u, "festivalScene") else None
    p = mine(db, u.id); rows = [x for x in ahead(pack(db), [(u.state or "").upper(), *([p["home"]] if p.get("home") else [])], today(), hide=set(p.get("hide") or ())) if not x["hidden"]]
    say = lambda x: f"{x['name']} on {_day(x['date']).strftime('%-d %B')}"
    return {"say": (f"Today is {now['name']}. " if now else "") + (f"Next: {'; '.join(map(say, [r for r in rows if not now or r['id'] != now['id']][:3]))}." if rows else "No confirmed festival day is coming up in the list."), "open": "FestivalDays"}
