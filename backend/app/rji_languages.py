"""What RAJI can really do in each Indian language, and who checked it (owner's RAJI command 16 Dec, sections 04 and 21).

Two facts are kept apart, so nothing is claimed that nobody tried:
  there     counted here and now: the app's own words, the speech program and its voices, the translation engine, a free model
  checked   a named staff member tried it with somebody who speaks the language, and ticked it

  GET /admin/rji/languages                                  the table, the engines with their licences, and the switch below
  PUT /admin/rji/languages/{code} {checked: [ability …]}     the ticks of one language (audited)
  PUT /admin/rji/languages {onlyChecked}                     ON: RAJI answers only in languages whose answers are checked, else in English.
                                                            It is OFF while RAJI itself is OFF everywhere; English needs no tick.
Nothing here calls a model or leaves the server."""
import datetime as dt
import json, pathlib
from functools import lru_cache
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .kvutil import kv_lock
from .perms import perm
from .rji_lang import LANGS, WRITE
from .security import audit

router = APIRouter(tags=["rji"])
NS, KEY = "rji", "languages"
ABILITIES = ("app", "answers", "translation", "listening", "speaking", "script", "search", "safety")
MORE = {"mni": ("Manipuri", "ꯃꯤꯇꯩꯂꯣꯟ"), "sat": ("Santali", "ᱥᱟᱱᱛᱟᱲᱤ")}      # of the 22 languages of the Constitution these two have nothing yet: shown, so that nobody thinks they were forgotten
WHISPER = {"en", "hi", "ta", "te", "kn", "ml", "mr", "bn", "gu", "pa", "as", "ur", "ne", "sa", "sd"}      # whisper's own language list; Odia, Maithili, Konkani, Dogri, Kashmiri, Bodo, Manipuri and Santali aren't in it
ENGINES = {
    "listening": ("whisper.cpp with its free speech model", "MIT", "Free, business use allowed."),
    "speaking": ("Piper", "MIT (the older releases)", "The program is free. Every voice has its own licence, some forbid business use: read it before a voice is put on the server. Else the phone's own voice speaks."),
    "translation": ("LibreTranslate with Argos models", "AGPL-3.0", "Runs apart from the app, unchanged. If we change it, the changed source must be offered."),
    "answers": ("Ollama with a free model", "MIT (Ollama)", "Each model's licence stands under Models; a research-only one is refused."),
}


@lru_cache(maxsize=1)
def _packs() -> dict:
    """code → (words approved, words drafted by machine), from the files in the app."""
    out = {}
    for f in (pathlib.Path(__file__).parent / "i18n_packs").glob("[a-z]*.json"):
        d = json.loads(f.read_text("utf-8")); out[f.stem] = (len(d.get("strings") or {}), len(d.get("draft") or {}))
    return out


def _doc(db: Session) -> dict:
    r = db.get(M.KV, (NS, KEY)); v = r.value if r else None
    return v if isinstance(v, dict) else {}


def answers_in(db: Session, lang: str) -> str:
    """The language RAJI may answer in: the one asked for, or English while `onlyChecked` is on and nobody checked it."""
    v = _doc(db); code = (lang or "en").split("-")[0]
    if v.get("onlyChecked") is not True or code == "en": return lang
    return lang if "answers" in (((v.get("checked") or {}).get(code) or {}).get("on") or []) else "en"


def _there(code: str, has: dict) -> dict:
    """ability → (is it there, in one plain line)."""
    ok, draft = (1, 0) if code == "en" else has["packs"].get(code, (0, 0))
    words = "the app's own language" if code == "en" else f"{ok} words approved, {draft} written by machine" if ok or draft else "no words yet"
    return {"app": (code == "en" or bool(ok), words),
            "answers": (has["model"] and code in WRITE, "a free model writes it" if has["model"] and code in WRITE else "no model on the server" if code in WRITE else "not among RAJI's languages"),
            "translation": ((has["translate"] or has["model"]) and code in WRITE, "our own translation engine" if has["translate"] else "the free model" if has["model"] and code in WRITE else "no engine on the server"),
            "listening": (True, "the speech program on our own machine") if code in has["place"] else (has["listen"] and code in WHISPER, "whisper.cpp" if has["listen"] and code in WHISPER else "whisper doesn't know it" if code not in WHISPER else "no speech program on the server"),
            "speaking": (code in has["voices"], "a voice on the server" if code in has["voices"] else "only the phone's own voice, if it has one" if code in LANGS else "no voice"),
            "script": (has["model"] and code in WRITE and code != "en", "Latin letters into its own script, by the free model" if has["model"] and code in WRITE and code != "en" else "not needed" if code == "en" else "no model on the server"),
            "search": (True, "by the letters, not by the meaning"),
            "safety": (code in ("en", "hi"), "word lists and reports" if code in ("en", "hi") else "reports by people; the word list must be filled by staff")}


def table(db: Session) -> dict:
    from . import captions, local_ai, own_places, rji_models
    c = rji_models.config(db); v = _doc(db)
    has = {"packs": _packs(), "model": bool(c.get("serverOn")), "translate": bool(local_ai.lt_url()), "listen": captions.capable(), "voices": {x for x in LANGS if local_ai.can_speak(x)}, "place": {x for x in (*WRITE, *MORE) if own_places.hears(x, captions.capable())}}
    rows = []
    for code, name in {**{k: x[:2] for k, x in WRITE.items()}, **MORE}.items():
        t, k = _there(code, has), (v.get("checked") or {}).get(code) or {}
        rows.append({"code": code, "name": name[0], "native": name[1], "by": k.get("by"), "at": k.get("at"),
                     "abilities": {a: {"there": t[a][0], "what": t[a][1], "checked": t[a][0] and a in (k.get("on") or [])} for a in ABILITIES}})
    up = {"listening": has["listen"], "speaking": bool(has["voices"]), "translation": has["translate"], "answers": has["model"]}
    return {"onlyChecked": v.get("onlyChecked") is True, "abilities": list(ABILITIES), "rows": rows,
            "engines": [{"part": p, "name": n, "licence": li, "note": no, "there": up[p]} for p, (n, li, no) in ENGINES.items()],
            "note": "Only what is ticked was tried by a person. Don't say in public that a language is supported before its ticks are set."}


@router.get("/admin/rji/languages")
def get(db: Session = Depends(get_db), _=Depends(perm("config"))): return table(db)


class OnlyIn(BaseModel): onlyChecked: bool
@router.put("/admin/rji/languages")
def put_only(b: OnlyIn, db: Session = Depends(get_db), a=Depends(perm("config"))):
    r = kv_lock(db, NS, KEY, {}); r.value = {**(r.value or {}), "onlyChecked": b.onlyChecked}
    audit(db, a.handle, "rji.languages.only_checked", str(b.onlyChecked)); db.commit(); return table(db)


class TicksIn(BaseModel): checked: list[str]
@router.put("/admin/rji/languages/{code}")
def put_ticks(code: str, b: TicksIn, db: Session = Depends(get_db), a=Depends(perm("config"))):
    row = next((x for x in table(db)["rows"] if x["code"] == code), None)
    if not row: raise HTTPException(404, "Unknown language")
    if bad := [x for x in b.checked if x not in ABILITIES]: raise HTTPException(422, f"Unknown: {bad[0]}")
    if no := [x for x in b.checked if not row["abilities"][x]["there"]]: raise HTTPException(409, f"{row['name']}: {no[0]} isn't there yet, so it can't be checked")
    r = kv_lock(db, NS, KEY, {}); v = dict(r.value or {})
    v["checked"] = {**(v.get("checked") or {}), code: {"on": sorted(set(b.checked)), "by": a.handle, "at": dt.datetime.now(dt.timezone.utc).date().isoformat()}}
    r.value = v; audit(db, a.handle, "rji.languages.checked", f"{code}: {', '.join(sorted(set(b.checked))) or 'nothing'}"[:200]); db.commit(); return table(db)
