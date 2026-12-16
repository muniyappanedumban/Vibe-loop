"""Guides of the shop, and its opening picture (owner 16 Dec 12:50; switches shopGuides and shopPicture, OFF). The admin's list and who saw what; the films themselves are scenes made by code in the app
(vibeloop7), named here by `scene`. No video file is kept.

    GET  /shop/guides?side=store&kind=food      the guides that are on for this person, in order, with `seen`
    POST /shop/guides/{id}/seen  {"answer": 0}  seen to the end, with the answer to its small question (0 = the first one)
    must_see(db, u, "store", "open", kind)      409 with the list while a guide that must be seen before this step is not seen. Call it before: open (a store or a driver's account opens), first (first product or first job)
    GET  /shop/picture                          the opening picture: {"id", "image", "words", "perDay"} or null. The app skips it on slow phones, when saving data and with reduced motion
A guide about returns, money off or penalties ("law") can't be turned on before the lawyer's paper is filled in (shop_opening)."""
import re
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, shop_admin as SA, shop_languages as L, shop_opening as SO
from .db import get_db
from .kvutil import kv_lock
from .security import current_user

router = APIRouter(tags=["shop"])
NS, KEY, SEEN = "shop", "guides", "shopguide"
SIDES = [["store", "Stores"], ["driver", "Delivery people"], ["buyer", "Buyers"]]; STEPS = {"": "Any time", "first": "First product or first job", "open": "The store or account opens"}
def _f(key, name, kind="text", must=False, note="", value=None, **kw) -> dict: return {"key": key, "name": name, "kind": kind, "must": must, "note": note, "value": value, **kw}
FIELDS = [_f("title", "Guide", must=True), _f("side", "For", "choice", True, choices=SIDES), _f("group", "Kind of store", note="food, grocery, online, xerox. Empty: all"), _f("scene", "Scene", must=True, note="Its name in the app: small letters, digits and -"), _f("seconds", "Length in seconds", "number", True),
          _f("order", "Order", "number", value=0), _f("must", "Must see", "switch", value=False), _f("before", "Before", "choice", choices=[[k or "any", w] for k, w in STEPS.items()], value="any"), _f("ask", "Small question at the end"), _f("answers", "Answers", note="The right one first, with | between. The app mixes them"),
          _f("law", "About returns, money off or penalties", "switch", value=False)]

def _box(db: Session) -> dict:
    r = db.get(M.KV, (NS, KEY), populate_existing=True); v = r.value if r and isinstance(r.value, dict) else {}; return {"items": v.get("items") or {}, "most": v.get("most") or 10, "again": v.get("again", True) is not False, "picture": v.get("picture") or {}}
def _answers(g: dict) -> list[str]: return [x.strip() for x in (g.get("answers") or "").split("|") if x.strip()]
def _mine(db: Session, u: M.User) -> dict:
    r = db.get(M.KV, (SEEN, u.id)); return r.value if r and isinstance(r.value, dict) else {}
def _saw(box: dict, mine: dict, i: str, g: dict) -> bool: return i in mine and (not box["again"] or mine[i] == g.get("version", 1))

def _said(db: Session, u: M.User, g: dict) -> dict:
    """The words of a guide in this person's language; a must-see film and one about money or rules only in a language a person has checked."""
    w = g.get("words") or {}; c = L.pick(db, u, {k: bool(x.get("checked")) for k, x in w.items()}, strict=bool(g.get("must") or g.get("law"))); x = w.get(c) or {}
    return {"lang": c or "en", "title": x.get("title") or g["title"], "ask": x.get("ask") or g.get("ask"), "answers": _answers(x) or _answers(g)}

def guides(db: Session, u: M.User, side: str, kind: str = "") -> list[dict]:
    if not SA.on(db, u, "shopGuides"): return []
    b, mine = _box(db), _mine(db, u); rows = sorted(((i, g) for i, g in b["items"].items() if g.get("on") and g["side"] == side and g.get("group") in (None, "", kind)), key=lambda x: (x[1].get("order") or 0, x[0]))
    return [{"id": i, **_said(db, u, g), "scene": g["scene"], "seconds": g["seconds"], "must": g.get("must") is True and side != "buyer", "before": g.get("before") or "", "seen": _saw(b, mine, i, g)} for i, g in rows[:b["most"]]]

def must_see(db: Session, u: M.User, side: str, before: str, kind: str = "") -> None:
    left = [g for g in guides(db, u, side, kind) if g["must"] and g["before"] == before and not g["seen"]]
    if left: raise HTTPException(409, {"code": "guides", "message": f"Please watch first: {', '.join(g['title'] for g in left)}", "guides": [g["id"] for g in left]})

@router.get("/shop/guides")
def my_guides(side: str = Query(pattern="^(store|driver|buyer)$"), kind: str = Query("", max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    SA.need(db, u, "shopGuides"); return {"guides": guides(db, u, side, kind)}

class SeenIn(BaseModel): answer: int | None = Field(default=None, ge=0, le=9)
@router.post("/shop/guides/{gid}/seen")
def saw(gid: str, b: SeenIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    SA.need(db, u, "shopGuides"); g = _box(db)["items"].get(gid)
    if not g or not g.get("on"): raise HTTPException(404, "Not found")
    if g.get("ask") and len(_answers(g)) > 1 and g["side"] != "buyer" and g.get("must") and b.answer != 0: raise HTTPException(409, "Not quite. Watch it once more")
    r = kv_lock(db, SEEN, u.id); r.value = {**(r.value or {}), gid: g.get("version", 1), f"{gid}@{_said(db, u, g)['lang']}": 1}; db.commit(); return {"seen": True}

@router.get("/shop/picture")
def picture(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not SA.on(db, u, "shopPicture"): return {"picture": None}
    p = _box(db)["picture"]; return {"picture": {"id": p["image"], "image": p["image"], "words": p.get("words") or "", "perDay": p.get("perDay") or 1} if p.get("image") else None}


# ---------------------------------------------------------------- the desk
def _clean(v: dict) -> dict:
    if set(v) - {f["key"] for f in FIELDS}: raise HTTPException(422, "Unknown field")
    g = {k: x.strip() if isinstance(x, str) else x for k, x in v.items()}; g["group"] = (g.get("group") or "").lower(); g["before"] = "" if g.get("before") in (None, "any") else g["before"]; g["order"] = g.get("order") or 0
    if not isinstance(g.get("title"), str) or not 3 <= len(g["title"]) <= 80: raise HTTPException(422, "Guide: 3 to 80 letters")
    if g.get("side") not in dict(SIDES) or g["before"] not in STEPS: raise HTTPException(422, "Choose who it is for, and before what")
    if not re.fullmatch(r"[a-z0-9-]{2,40}", str(g.get("scene") or "")) or not re.fullmatch(r"[a-z0-9.-]{0,40}", g["group"]): raise HTTPException(422, "Scene and kind: small letters, digits and -")
    for k, lo, hi, w in (("seconds", 5, 120, "Length"), ("order", 0, 999, "Order")):
        if isinstance(g.get(k), bool) or not isinstance(g.get(k), int) or not lo <= g[k] <= hi: raise HTTPException(422, f"{w}: {lo} to {hi}")
    if any(not isinstance(g.get(k) or False, bool) for k in ("must", "law")): raise HTTPException(422, "On or off")
    if any(g.get(k) and (not isinstance(g[k], str) or len(g[k]) > 300) for k in ("ask", "answers")): raise HTTPException(422, "Question and answers: up to 300 letters")
    if bool(g.get("ask")) != (len(_answers(g)) > 1): raise HTTPException(422, "A question needs two answers or more, the right one first")
    return g

def _wf(g: dict) -> list[dict]:
    q = bool(g.get("ask")); return [_f("lang", "Language", "choice", True, choices=[x for x in L._choices() if x[0] != "en"]), _f("title", "Title", must=True, note=g["title"]), *([_f("ask", "Question", must=True, note=g["ask"]), _f("answers", "Answers", must=True, note=f"The right one first: {g['answers']}")] if q else [])]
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
    r.value = {**box, "picture": p}

@SA.one("guides")
def one(db: Session, a: M.User, rid: str) -> dict | None:
    if rid == "new": return {"title": "New guide", "place": {}, "actions": [{"key": "add", "name": "Add, starts off", "fields": FIELDS}]}
    g = _box(db)["items"].get(rid)
    if not g: return None
    return {"title": g["title"], "tags": [dict(SIDES)[g["side"]], "On" if g.get("on") else "Off", *(["Sample words, waits for the lawyer"] if g.get("law") and not SO.line(db, "law")[0] else [])], "place": {},
            "facts": [["Scene", "", g["scene"]], ["Must see", "", "Yes" if g.get("must") else "No"], ["Before", "", STEPS[g.get("before") or ""]], ["Question", "", g.get("ask") or "None"], ["Right answer", "", (_answers(g) or ["None"])[0]], ["Changed", "", f"{g.get('version', 1) - 1} times"]],
            "actions": [{"key": "off" if g.get("on") else "on", "name": "Turn off" if g.get("on") else "Turn on"}, {"key": "change", "name": "Change", "fields": [{**f, "value": (g.get("before") or "any") if f["key"] == "before" else g.get(f["key"], f["value"])} for f in FIELDS]}, {"key": "say", "name": "Words in a language", "fields": _wf(g)},
                        *([{"key": "checked", "name": "I read these words: they are right", "fields": [_f("lang", "Language", "choice", True, choices=left)]}] if (left := [[c, L.name(c)] for c, x in (g.get("words") or {}).items() if not x.get("checked")]) else []), {"key": "remove", "name": "Remove", "danger": True}],
            "table": {"head": ["Language", "Title", "Question", "Answers", "Checked by", "Seen by"], "rows": [[L.name(c), x["title"], x.get("ask") or "", x.get("answers") or "", x.get("checked") or "Not checked", _seen(db, f"{rid}@{c}")] for c, x in (g.get("words") or {}).items()]}}

@SA.act("guides")
def act(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    r = kv_lock(db, NS, KEY); box = _box(db); items = dict(box["items"]); had = items.get(rid) or {}
    if action in ("add", "change"):
        g = _clean(v)
        if action == "add": rid = M.nid("sgu"); had = {"version": 0, "on": False}
        same = all((g.get(k) or "") == (had.get(k) or "") for k in ("title", "ask", "answers")); words = {c: x if same else {**x, "checked": None} for c, x in (had.get("words") or {}).items()}      # new English words: every language is read again
        items[rid] = {**g, "on": had["on"], "version": had["version"] + 1, "words": words}
    elif action == "say":
        c, t, ask, ans = (str(v.get(k) or "").strip() for k in ("lang", "title", "ask", "answers"))
        if c not in L.ALL_LANGS or c == "en": raise HTTPException(422, "Choose a language")
        if not 3 <= len(t) <= 80 or max(len(ask), len(ans)) > 300: raise HTTPException(422, "Title: 3 to 80 letters. Question and answers: up to 300")
        if bool(had.get("ask")) != bool(ask) or len(_answers({"answers": ans})) != len(_answers(had)): raise HTTPException(422, f"The question and {len(_answers(had))} answers, in the same order" if had.get("ask") else "This guide has no question")
        items[rid] = {**had, "words": {**(had.get("words") or {}), c: {"title": t, "ask": ask, "answers": ans, "checked": None}}}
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
    r.value = {**box, "items": items}; return {"said": "Removed" if action == "remove" else "Saved"}
