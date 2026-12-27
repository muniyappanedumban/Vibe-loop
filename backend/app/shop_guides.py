"""Guides of the shop, and its opening picture (owner 16 Dec 12:50; switches shopGuides and shopPicture, OFF). The admin's list and who saw what; the films themselves are scenes made by code in the app
(vibeloop7), named here by `scene`. No video file is kept.

    GET  /shop/guides?side=store&kind=food      the guides that are on for this person, in order, with `seen`
    POST /shop/guides/{id}/seen  {"answer": 0}  seen to the end, with the answer to its small question (0 = the first one)
    must_see(db, u, "store", "open", kind)      409 with the list while a guide that must be seen before this step is not seen. Call it before: open (a store or a driver's account opens), first (first product or first job)
    GET  /shop/picture                          the opening picture: {"id", "image", "words", "perDay"} or null. The app skips it on slow phones, when saving data and with reduced motion
The 29 guides written for the start (data/shop_guides.json) stand in the list from the first day, all OFF; only what the admin changes in one of them is kept, so their words can grow with an update.
Each guide says its words scene by scene: `says`, with | between; "Do:" or "Not:" in front makes it a "Do this" or a "Not this".
A guide about returns, money off or penalties ("law") can't be turned on before the lawyer's paper is filled in (shop_opening)."""
import json, pathlib, re
from functools import lru_cache
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, shop_admin as SA, shop_languages as L, shop_opening as SO
from .db import get_db
from .kvutil import kv_lock
from .security import current_user
from .ratelimit import write_limit

router = APIRouter(tags=["shop"])
NS, KEY, SEEN = "shop", "guides", "shopguide"
SIDES = [["store", "Stores"], ["driver", "Delivery people"], ["buyer", "Buyers"]]; STEPS = {"": "Any time", "first": "First product or first job", "open": "The store or account opens"}
def _f(key, name, kind="text", must=False, note="", value=None, **kw) -> dict: return {"key": key, "name": name, "kind": kind, "must": must, "note": note, "value": value, **kw}
FIELDS = [_f("title", "Guide", must=True), _f("side", "For", "choice", True, choices=SIDES), _f("group", "Kind of store", note="street, home_food, kitchen, brand, creator, service, medicine, wholesale. Several with a comma. Empty: all"), _f("scene", "Scene", must=True, note="Its name in the app: small letters, digits and -"), _f("seconds", "Length in seconds", "number", True),
          _f("order", "Order", "number", value=0), _f("must", "Must see", "switch", value=False), _f("before", "Before", "choice", choices=[[k or "any", w] for k, w in STEPS.items()], value="any"), _f("ask", "Small question at the end"), _f("answers", "Answers", note="The right one first, with | between. The app mixes them"),
          _f("says", "Words of the scenes", note="One scene after the other, with | between. Start with Do: or Not: for a rule. 2 to 10 scenes"), _f("law", "About returns, money off or penalties", "switch", value=False)]

MARKS = {"do": "Do: ", "not": "Not: ", "say": ""}
def scenes(says: str | None) -> list[dict]:
    """"Do: wash | Not: wait" -> [{"kind": "do", "words": "wash"}, ...]"""
    out = []
    for x in (says or "").split("|"):
        m = re.match(r"\s*(do|not)\s*:\s*(.*)", x, re.I | re.S); w = (m[2] if m else x).strip()
        if w: out.append({"kind": m[1].lower() if m else "say", "words": w})
    return out
def _ans(q: dict) -> str: return " | ".join([q["answers"][q["right"]], *(a for i, a in enumerate(q["answers"]) if i != q["right"])])

FIRST = {"store.pack", "store.print", "store.return", "driver.pickup"}      # before the first product or the first job; the other must-see ones before opening
@lru_cache(maxsize=1)
def start() -> dict[str, dict]:
    """The guides written for the start, in the shape of the list. Words of a language: {"langs": {"ta": {"title", "scenes": [words], "ask": {"text", "answers", "right"}}}}; nobody has checked them yet."""
    out = {}
    for i, g in enumerate(json.loads((pathlib.Path(__file__).parent / "data/shop_guides.json").read_text("utf-8"))["guides"]):
        q = g.get("ask"); ws = {c: {"title": x["title"], "ask": (x.get("ask") or {}).get("text", ""), "answers": _ans(x["ask"]) if x.get("ask") else "", "says": " | ".join(MARKS[s["kind"]] + w for s, w in zip(g["scenes"], x["scenes"])), "checked": None}
                                for c, x in (g.get("langs") or {}).items() if len(x.get("scenes") or []) == len(g["scenes"])}
        out[g["id"]] = {"title": g["title"], "side": g["group"], "group": ",".join(g["kinds"]), "scene": g["id"].replace(".", "-"), "seconds": g["seconds"], "order": i, "must": g["must"], "before": ("first" if g["id"] in FIRST else "open") if g["must"] else "",
                        "ask": q["text"] if q else "", "answers": _ans(q) if q else "", "says": " | ".join(MARKS[s["kind"]] + s["words"] for s in g["scenes"]), "law": g["sample"], "on": False, "version": 1, "words": ws}
    return out
def _whole(items: dict) -> dict:
    """What is kept, laid over the guides of the start."""
    return {**items, **{i: {**g, **(x := items.get(i) or {}), "words": {**g["words"], **(x.get("words") or {})}} for i, g in start().items()}}
def _kept(items: dict) -> dict:
    """Only what differs from the start is kept."""
    out = {}
    for i, g in items.items():
        if not (s := start().get(i)): out[i] = g; continue
        d = {k: v for k, v in g.items() if k != "words" and v != s.get(k)}; w = {c: x for c, x in (g.get("words") or {}).items() if x != s["words"].get(c)}
        if d or w: out[i] = {**d, **({"words": w} if w else {})}
    return out

def _box(db: Session) -> dict:
    r = db.get(M.KV, (NS, KEY), populate_existing=True); v = r.value if r and isinstance(r.value, dict) else {}; return {"items": _whole(v.get("items") or {}), "most": v.get("most") or 10, "again": v.get("again", True) is not False, "picture": v.get("picture") or {}}
def _answers(g: dict) -> list[str]: return [x.strip() for x in (g.get("answers") or "").split("|") if x.strip()]
def _mine(db: Session, u: M.User) -> dict:
    r = db.get(M.KV, (SEEN, u.id)); return r.value if r and isinstance(r.value, dict) else {}
def _saw(box: dict, mine: dict, i: str, g: dict) -> bool: return i in mine and (not box["again"] or mine[i] == g.get("version", 1))

def _said(db: Session, u: M.User, g: dict) -> dict:
    """The words of a guide in this person's language; a must-see film and one about money or rules only in a language a person has checked."""
    w = g.get("words") or {}; c = L.pick(db, u, {k: bool(x.get("checked")) for k, x in w.items()}, strict=bool(g.get("must") or g.get("law"))); x = w.get(c) or {}
    return {"lang": c or "en", "title": x.get("title") or g["title"], "ask": x.get("ask") or g.get("ask"), "answers": _answers(x) or _answers(g), "scenes": scenes(x.get("says") or g.get("says"))}

def kinds_of(s) -> str:
    """What a store is, for its guides: its kind, and printing when it prints."""
    return ",".join(x for x in (s.kind, "print" if ((s.settings or {}).get("print") or {}).get("on") else "") if x)

def guides(db: Session, u: M.User, side: str, kind: str = "") -> list[dict]:
    """`kind`: one or more, with a comma."""
    if not SA.on(db, u, "shopGuides"): return []
    b, mine = _box(db), _mine(db, u); rows = sorted(((i, g) for i, g in b["items"].items() if g.get("on") and g["side"] == side and (not g.get("group") or set(kind.split(",")) & set(g["group"].split(",")))), key=lambda x: (x[1].get("order") or 0, x[0]))
    return [{"id": i, **_said(db, u, g), "scene": g["scene"], "seconds": g["seconds"], "must": g.get("must") is True and side != "buyer", "before": g.get("before") or "", "group": g.get("group") or "", "seen": _saw(b, mine, i, g)} for i, g in rows[:b["most"]]]

def must_see(db: Session, u: M.User, side: str, before: str, kind: str = "", only: str = "") -> None:
    """only: just the guides of this kind (a store starts printing)."""
    left = [g for g in guides(db, u, side, only or kind) if g["must"] and g["before"] == before and not g["seen"] and (not only or only in g["group"].split(","))]
    if left: raise HTTPException(409, {"code": "guides", "message": f"Please watch first: {', '.join(g['title'] for g in left)}", "guides": [g["id"] for g in left]})

@router.get("/shop/guides")
def my_guides(side: str = Query(pattern="^(store|driver|buyer)$"), kind: str = Query("", max_length=80), store: str | None = Query(None, max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    SA.need(db, u, "shopGuides")
    if store and side == "store":
        from . import shop_base as B
        s = B.store_of(db, u, store); kind = ",".join(dict.fromkeys(x for x in (*kinds_of(s).split(","), "print" if SA.on(db, u, "shopPrint") else "") if x))      # a store that could print sees that guide too
    return {"guides": guides(db, u, side, kind)}

class SeenIn(BaseModel): answer: int | None = Field(default=None, ge=0, le=9)
@router.post("/shop/guides/{gid}/seen")
def saw(gid: str, b: SeenIn, u: M.User = Depends(write_limit("pref")), db: Session = Depends(get_db)):
    SA.need(db, u, "shopGuides"); g = _box(db)["items"].get(gid)
    if not g or not g.get("on"): raise HTTPException(404, "Not found")
    if g.get("ask") and len(_answers(g)) > 1 and g["side"] != "buyer" and g.get("must") and b.answer != 0: raise HTTPException(409, "Not quite. Watch it once more")
    r = kv_lock(db, SEEN, u.id); r.value = {**(r.value or {}), gid: g.get("version", 1), f"{gid}@{_said(db, u, g)['lang']}": 1}; db.commit(); return {"seen": True}

@router.get("/shop/picture")
def picture(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not SA.on(db, u, "shopPicture"): return {"picture": None}
    p = _box(db)["picture"]; return {"picture": {"id": p["image"], "image": p["image"], "words": p.get("words") or "", "perDay": p.get("perDay") or 1} if p.get("image") else None}


# ---------------------------------------------------------------- the desk
SAYS = "Words of the scenes: 2 to 10 scenes, each up to 160 letters"
def _fits(says: str) -> bool: x = scenes(says); return len(says) <= 2000 and 2 <= len(x) <= 10 and all(len(s["words"]) <= 160 for s in x)
def _clean(v: dict) -> dict:
    if set(v) - {f["key"] for f in FIELDS}: raise HTTPException(422, "Unknown field")
    g = {k: x.strip() if isinstance(x, str) else x for k, x in v.items()}; g["group"] = ",".join(x.strip() for x in (g.get("group") or "").lower().split(",") if x.strip()); g["before"] = "" if g.get("before") in (None, "any") else g["before"]; g["order"] = g.get("order") or 0
    if not isinstance(g.get("title"), str) or not 3 <= len(g["title"]) <= 80: raise HTTPException(422, "Guide: 3 to 80 letters")
    if g.get("side") not in dict(SIDES) or g["before"] not in STEPS: raise HTTPException(422, "Choose who it is for, and before what")
    if not re.fullmatch(r"[a-z0-9-]{2,40}", str(g.get("scene") or "")) or not re.fullmatch(r"[a-z0-9_.,-]{0,80}", g["group"]): raise HTTPException(422, "Scene and kind: small letters, digits and -")
    for k, lo, hi, w in (("seconds", 5, 120, "Length"), ("order", 0, 999, "Order")):
        if isinstance(g.get(k), bool) or not isinstance(g.get(k), int) or not lo <= g[k] <= hi: raise HTTPException(422, f"{w}: {lo} to {hi}")
    if any(not isinstance(g.get(k) or False, bool) for k in ("must", "law")): raise HTTPException(422, "On or off")
    if any(g.get(k) and (not isinstance(g[k], str) or len(g[k]) > 300) for k in ("ask", "answers")): raise HTTPException(422, "Question and answers: up to 300 letters")
    if g.get("says") and (not isinstance(g["says"], str) or not _fits(g["says"])): raise HTTPException(422, SAYS)
    if bool(g.get("ask")) != (len(_answers(g)) > 1): raise HTTPException(422, "A question needs two answers or more, the right one first")
    return g

def _wf(g: dict) -> list[dict]:
    q = bool(g.get("ask")); return [_f("lang", "Language", "choice", True, choices=[x for x in L._choices() if x[0] != "en"]), _f("title", "Title", must=True, note=g["title"]), *([_f("ask", "Question", must=True, note=g["ask"]), _f("answers", "Answers", must=True, note=f"The right one first: {g['answers']}")] if q else []), *([_f("says", "Words of the scenes", must=True, note=g["says"])] if g.get("says") else [])]
def _seen(db: Session, key: str) -> int: return db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == SEEN, M.KV.value[key].as_string().is_not(None))) or 0

@SA.desk("guides", "Guides and the opening picture", area="config", group="Switches", by_place=False)
def read(db: Session, a: M.User, q: SA.Ask) -> dict:
    b = _box(db); side = q.tab or "store"; n = {i: db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == SEEN, M.KV.value[i].as_string().is_not(None))) or 0 for i, g in b["items"].items() if g["side"] == side}
    rows = sorted(((i, g) for i, g in b["items"].items() if g["side"] == side and q.q.lower() in f"{g['title']} {g.get('group') or ''}".lower()), key=lambda x: (x[1].get("group") or "", x[1].get("order") or 0))
    p = b["picture"]
    return {"tabs": SIDES, "head": ["Guide", "Kind", "Length", "Must see", "Before", "Seen by", "On"], "next": None,
            "rows": ([] if q.q else [{"id": "new", "cells": ["Add one", "", "", "", "", "", ""]}]) + [{"id": i, "cells": [g["title"], g.get("group") or "All", f"{g['seconds'] // 60}:{g['seconds'] % 60:02}", "Yes" if g.get("must") and side != "buyer" else "No", STEPS[g.get("before") or ""], n[i], g.get("on") is True]} for i, g in rows],
            "settings": [{"key": "most", "name": "Most guides for each group", "note": "1 to 10", "kind": "number", "value": b["most"]}, {"key": "again", "name": "Show again when changed", "note": "", "kind": "switch", "value": b["again"]},
                         {"key": "image", "name": "Opening picture of the shop", "note": "One tap skips it", "kind": "paper", "value": p.get("image")}, {"key": "words", "name": "Words on it", "note": "Up to 60 letters", "kind": "text", "value": p.get("words")},
                         {"key": "perDay", "name": "Opening picture: most in a day", "note": "1 to 3", "kind": "number", "value": p.get("perDay") or 1}, {"key": "slow", "name": "Not on slow phones, when saving data or with reduced motion", "note": "", "kind": "switch", "value": True, "locked": True}]}

@SA.save("guides")
def save(db: Session, a: M.User, v: dict) -> None:
    r = kv_lock(db, NS, KEY); box = _box(db); p = dict(box["picture"])
    for k, x in v.items():
        if k in ("most", "perDay"):
            hi = 10 if k == "most" else 3
            if isinstance(x, bool) or not isinstance(x, int) or not 1 <= x <= hi: raise HTTPException(422, f"1 to {hi}")
        elif k == "again" and not isinstance(x, bool): raise HTTPException(422, "On or off")
        elif k == "words" and x is not None and (not isinstance(x, str) or len(x) > 60): raise HTTPException(422, "Words: up to 60 letters")
        elif k == "image" and x is not None:
            m = re.fullmatch(r"/media/([A-Za-z0-9_-]{4,60})\.(jpg|jpeg|png|webp)", str(x)); f = db.get(M.MediaFile, m[1]) if m else None
            if not f or f.kind != "image" or f.owner_id != a.id or f.scan_status != "clean": raise HTTPException(422, "Add the picture again")
            from .media_publish import goes_live
            goes_live(db, x, a.id, "The shop's opening picture")
        if k in ("most", "again"): box[k] = x
        else: p[k] = x
    r.value = {**box, "items": _kept(box["items"]), "picture": p}

@SA.one("guides")
def one(db: Session, a: M.User, rid: str) -> dict | None:
    if rid == "new": return {"title": "New guide", "place": {}, "actions": [{"key": "add", "name": "Add, starts off", "fields": FIELDS}]}
    g = _box(db)["items"].get(rid)
    if not g: return None
    return {"title": g["title"], "tags": [dict(SIDES)[g["side"]], "On" if g.get("on") else "Off", *(["Sample words, waits for the lawyer"] if g.get("law") and not SO.line(db, "law")[0] else [])], "place": {},
            "facts": [["Scene", "", g["scene"]], ["Must see", "", "Yes" if g.get("must") else "No"], ["Before", "", STEPS[g.get("before") or ""]], *([f"Scene {n}", {"do": "Do this", "not": "Not this"}.get(x["kind"], ""), x["words"]] for n, x in enumerate(scenes(g.get("says")), 1)), ["Question", "", g.get("ask") or "None"], ["Right answer", "", (_answers(g) or ["None"])[0]], ["Changed", "", f"{g.get('version', 1) - 1} times"]],
            "actions": [{"key": "off" if g.get("on") else "on", "name": "Turn off" if g.get("on") else "Turn on"}, {"key": "change", "name": "Change", "fields": [{**f, "value": (g.get("before") or "any") if f["key"] == "before" else g.get(f["key"], f["value"])} for f in FIELDS]}, {"key": "say", "name": "Words in a language", "fields": _wf(g)},
                        *([{"key": "checked", "name": "I read these words: they are right", "fields": [_f("lang", "Language", "choice", True, choices=left)]}] if (left := [[c, L.name(c)] for c, x in (g.get("words") or {}).items() if not x.get("checked")]) else []), {"key": "remove", "name": "As at the start" if rid in start() else "Remove", "danger": True}],
            "table": {"head": ["Language", "Title", "Question", "Answers", "Checked by", "Seen by"], "rows": [[L.name(c), x["title"], x.get("ask") or "", x.get("answers") or "", x.get("checked") or "Not checked", _seen(db, f"{rid}@{c}")] for c, x in (g.get("words") or {}).items()]}}

@SA.act("guides")
def act(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    r = kv_lock(db, NS, KEY); box = _box(db); items = dict(box["items"]); had = items.get(rid) or {}
    if action in ("add", "change"):
        g = _clean(v)
        if action == "add": rid = M.nid("sgu"); had = {"version": 0, "on": False}
        same = all((g.get(k) or "") == (had.get(k) or "") for k in ("title", "ask", "answers", "says")); words = {c: x if same else {**x, "checked": None} for c, x in (had.get("words") or {}).items()}      # new English words: every language is read again
        items[rid] = {**g, "on": had["on"], "version": had["version"] + 1, "words": words}
    elif action == "say":
        c, t, ask, ans, says = (str(v.get(k) or "").strip() for k in ("lang", "title", "ask", "answers", "says"))
        if c not in L.ALL_LANGS or c == "en": raise HTTPException(422, "Choose a language")
        if not 3 <= len(t) <= 80 or max(len(ask), len(ans)) > 300: raise HTTPException(422, "Title: 3 to 80 letters. Question and answers: up to 300")
        if bool(had.get("ask")) != bool(ask) or len(_answers({"answers": ans})) != len(_answers(had)): raise HTTPException(422, f"The question and {len(_answers(had))} answers, in the same order" if had.get("ask") else "This guide has no question")
        if had.get("says") or says:
            kinds = [x["kind"] for x in scenes(had.get("says"))]; now = scenes(says)
            if not _fits(says) or len(now) != len(kinds): raise HTTPException(422, f"{len(kinds)} scenes, in the same order, with | between. Each up to 160 letters")
            says = " | ".join(MARKS[k] + x["words"] for k, x in zip(kinds, now))      # what is a "Do this" stays one in every language
        items[rid] = {**had, "words": {**(had.get("words") or {}), c: {"title": t, "ask": ask, "answers": ans, "says": says, "checked": None}}}
    elif action == "checked":
        c = v.get("lang"); x = (had.get("words") or {}).get(c)
        if not x: raise HTTPException(422, "Choose a language")
        items[rid] = {**had, "words": {**had["words"], c: {**x, "checked": f"@{a.handle}"}}}
    elif action == "remove": items.pop(rid)
    else: items[rid] = {**had, "on": action == "on"}
    g = items.get(rid) or {}
    if g.get("on"):
        if g.get("law") and not SO.line(db, "law")[0]: raise HTTPException(409, "These words wait for your lawyer. See Before the shop opens")
        if sum(1 for x in items.values() if x.get("on") and x["side"] == g["side"] and (x.get("group") or "") == (g.get("group") or "")) > box["most"]: raise HTTPException(409, f"At most {box['most']} for one group. Turn another one off first")
    r.value = {**box, "items": _kept(items)}; return {"said": "Removed" if action == "remove" else "Saved"}
