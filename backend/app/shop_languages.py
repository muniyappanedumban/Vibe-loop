"""Languages by place, for guides, tours, banners, posts and the reasons for papers (owner 16 Dec 13:05). It extends the list of languages by state (place_rules.py); no second list.

    pick(db, u, have, strict=False)      which language of `have` this person gets: {"ta": checked, ...}; None = only the English original
The order: the language they chose in LoopVib, their city, their state, their zone, English. Never guessed from a name. A missing language is passed over, so nothing is ever empty.
strict (must-see films, money, rules): a language counts only when a person marked its words as checked. A language that is off here is never given; English can't be turned off.
A thing that keeps words per language keeps them as {"ta": {..., "checked": "@who" | None}}."""
import re
from fastapi import HTTPException
from sqlalchemy.orm import Session
from . import models as M, place_rules as P, shop_admin as SA
from .config_resolver import ALL_LANGS, languages, zones
from .kvutil import kv_lock
from .rji_lang import LANGS

KEY, OFF = "words", "off"      # KV places/words: {"on": {"ta": true}}; the lists themselves are in places/languages (states, as before, and now cities and zones)
MORE = {"brx": "Bodo", "doi": "Dogri", "ks": "Kashmiri", "kok": "Konkani", "mai": "Maithili", "mni": "Manipuri", "ne": "Nepali", "sa": "Sanskrit", "sat": "Santali", "sd": "Sindhi"}
def name(c: str) -> str: return LANGS[c][0] if c in LANGS else MORE.get(c, c)

def _on(db: Session) -> dict[str, bool]:
    """Which languages are on for these words. Not said here: as the app's own languages."""
    own = P._row(db, KEY).get("on") or {}; app = languages(db)["available"]; return {c: c == "en" or own.get(c, c in app) is True for c in ALL_LANGS}

def _list(db: Session, key: str) -> list[str]:
    own = P._row(db, "languages").get(key) or {}
    if own.get(OFF): return []
    return P.langs_for(db, key)

def order(db: Session, u: M.User | None) -> list[str]:
    """Every language this person may get, the best one first; English is always there."""
    on = _on(db); out: list[str] = []
    if u:
        from .geo_india import where_of
        s = u.settings or {}; w = where_of(db, u); st = w.get("state") or ""; out = [str(s.get("lang") or s.get("language") or (u.profile or {}).get("lang") or "").lower()]
        if out[0] == "en": return ["en"]      # they chose English
        zs = [z for z, v in zones(db).items() if st and st in (v.get("states") or [])]
        for k in (w.get("city"), st, *(f"zone:{z}" for z in zs)): out += _list(db, k) if k else []
    out = [c for c in dict.fromkeys(out) if on.get(c)]
    return out if "en" in out else [*out, "en"]

def pick(db: Session, u: M.User | None, have: dict[str, bool], strict: bool = False) -> str | None:
    for c in order(db, u):
        if c in have and (have[c] or not strict): return c
        if c == "en": return None
    return None


# ---------------------------------------------------------------- the desk
def _named(db: Session, key: str) -> str | None:
    if key.startswith("zone:"): return (zones(db).get(key[5:]) or {}).get("name")
    return (SA._names(db, key) or {}).get("name") if SA.KEY.match(key) and key != "IN" and not key.startswith("store:") else None
def _choices() -> list: return [[c, name(c)] for c in sorted(ALL_LANGS, key=name)]
def _fields(db: Session, key: str | None) -> list[dict]:
    have = _list(db, key) if key else []; at = lambda i: have[i] if len(have) > i else None      # noqa: E731
    return [*([] if key else [{"key": "place", "name": "City or zone", "kind": "text", "must": True, "note": "TN:salem for a city, zone:IN-SOUTH for a zone. Search a place under Places", "value": None}]),
            *({"key": f"l{i + 1}", "name": n, "kind": "choice", "must": i == 0, "note": "", "choices": _choices(), "value": at(i)} for i, n in enumerate(("First language", "Then", "Also open", "Also open, second")))]

@SA.desk("languages", "Languages by place", area="config", group="Switches", by_place=False)
def read(db: Session, a: M.User, q: SA.Ask) -> dict:
    own = P._row(db, "languages"); on = _on(db); tab = q.tab or "state"; kind = lambda k: "zone" if k.startswith("zone:") else "city" if ":" in k else "state"      # noqa: E731
    keys = [k for k in {*P.DEFAULT_LANGS, *own} if kind(k) == tab]; rows = sorted(((_named(db, k) or k, k) for k in keys)); col = lambda ls, i: ", ".join(name(c) + ("" if on[c] else " (off)") for c in (ls[i:i + 1] if i < 2 else ls[2:]))      # noqa: E731
    return {"note": "For guides, tours, banners, posts and the reasons for papers. First the language a person chose, then this list, then English.", "tabs": [["state", "States"], ["city", "Cities"], ["zone", "Zones"]], "next": None, "head": ["Place", "First language", "Then", "Also open", "Changed by", "On"],
            "rows": ([] if q.q or tab == "state" else [{"id": "new", "cells": ["Add one", "", "", "", "", ""]}]) + [{"id": k, "cells": [n, col(P.langs_for(db, k), 0), col(P.langs_for(db, k), 1), col(P.langs_for(db, k), 2), (own.get(k) or {}).get("by") or "", not (own.get(k) or {}).get(OFF)]} for n, k in rows if q.q.lower() in n.lower()],
            "settings": [{"key": c, "name": name(c), "note": "Always on" if c == "en" else "", "kind": "switch", "value": on[c], **({"locked": True} if c == "en" else {})} for c, _ in _choices()]}

@SA.save("languages")
def save(db: Session, a: M.User, v: dict) -> None:
    if any(not isinstance(x, bool) for x in v.values()): raise HTTPException(422, "On or off")
    r = kv_lock(db, "places", KEY); old = r.value or {}; r.value = {**old, "on": {**(old.get("on") or {}), **v}}

@SA.one("languages")
def one(db: Session, a: M.User, rid: str) -> dict | None:
    if rid == "new": return {"title": "Languages of a city or a zone", "place": {}, "actions": [{"key": "add", "name": "Add", "fields": _fields(db, None)}]}
    own = P._row(db, "languages").get(rid); n = _named(db, rid)
    if not n or not own and rid not in P.DEFAULT_LANGS: return None
    off = bool((own or {}).get(OFF)); return {"title": n, "tags": ["Off: the next place in the order is used" if off else "On"], "place": {}, "facts": [["Languages", "In this order", ", ".join(map(name, P.langs_for(db, rid))) or "None"], ["Reason last time", "", (own or {}).get("reason") or ""]],
            "actions": [{"key": "change", "name": "Change", "fields": _fields(db, rid)}, {"key": "on" if off else "off", "name": "Turn on" if off else "Turn off"}, *([{"key": "back", "name": "As at the start" if rid in P.DEFAULT_LANGS else "Remove", "danger": True}] if own else [])]}

@SA.act("languages")
def act(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    r = kv_lock(db, "places", "languages"); box = dict(r.value or {})
    if action == "add":
        rid = str(v.get("place") or "").strip()
        if not _named(db, rid) or ":" not in rid: raise HTTPException(422, "We can't find that city or zone")
        if rid in box: raise HTTPException(409, "It is in the list already. Change that line")
    if action == "back": box.pop(rid, None)
    else:
        ls = P.langs_for(db, rid)
        if action in ("add", "change"):
            ls = list(dict.fromkeys(v[k] for k in ("l1", "l2", "l3", "l4") if v.get(k)))
            if not v.get("l1") or any(c not in ALL_LANGS for c in ls): raise HTTPException(422, "Choose the first language from the list")
        off = action == "off" or (action == "change" and bool((box.get(rid) or {}).get(OFF))); box[rid] = {"languages": ls, "by": a.handle, "at": M.now_ms(), "reason": reason, **({OFF: True} if off else {})}
    r.value = box; return {"said": "Saved"}
