"""Own questions on forms (admin list G5, owner 27 Dec; switch staffFormFields OFF): staff add a question to the form a store or a delivery person fills in, without a new app version.

  Admin -> Shop -> Own questions on forms (a desk of shop_admin.py): add, change, needed or not, take off, put back.
  GET /forms/{form}/more?ref=   the questions that are on, with this person's answers       PUT  the same address {values: {id: answer}}
  form: "store" (ref = the store, its owner answers) | "driver" (no ref).

No private data without a class. Every question says what its answer is: "work" (about the store or the work) or "person" (about the person). Whatever the class, an answer is in the person's
download and goes with the account (export_kv.GIVEN, erase_extra.BY_PERSON). "person": kept encrypted, and shown only to staff who may see people. Aadhaar, PAN, bank or card details,
passwords, caste, religion and health can't be asked at all, also not nearly (lead_words.py, the same list as for lead forms): papers have their own page, the Trust vault.
A question that was taken off is not asked any more; its answers stay the person's own. OFF: nothing is asked, nothing is missing, answers stay in the download."""
import json, secrets
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B
from .config_resolver import BASE
from .crypto_store import decrypt, encrypt
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import user_perms
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(tags=["shop"]); FLAG, NS, ANS, KEY, MOST = "staffFormFields", "staffform", "staffformans", "all", 10
BASE["features"].setdefault(FLAG, False); META.setdefault(FLAG, ("core", "vibeloop6", "normal", ["shop"]))
FORMS = {"store": "Open a store", "driver": "Deliver with LoopVib"}
KINDS = {"text": "Words", "number": "A number", "yesno": "Yes or no", "choice": "Choose one"}
CLASSES = {"work": "About the store or the work", "person": "About the person: kept encrypted"}

def _all(db: Session) -> dict: r = db.get(M.KV, (NS, KEY)); return dict(r.value) if r and isinstance(r.value, dict) else {}
def on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return feature(db, u, FLAG) is True
def asked(db: Session, form: str) -> list[dict]: return sorted(({"id": i, **q} for i, q in _all(db).items() if q["form"] == form and q["on"]), key=lambda q: q["at"])

def _key(uid: str, form: str, ref: str) -> str: return f"{uid}:{form}:{ref or '-'}"
def _given(v: dict) -> dict: return {**(v.get("plain") or {}), **(json.loads(decrypt(v["enc"])) if v.get("enc") else {})}
def answers(db: Session, uid: str, form: str, ref: str = "") -> dict: r = db.get(M.KV, (ANS, _key(uid, form, ref))); return _given(r.value) if r else {}

def exported(v: dict) -> dict:
    """For "download my data": the question as it was asked, and the answer."""
    a = _given(v); return {"form": FORMS.get(v.get("form"), v.get("form")), "answers": [{"question": (v.get("said") or {}).get(i, i), "answer": x} for i, x in a.items()], "at": v.get("at")}

def missing(db: Session, u: M.User, form: str, ref: str = "") -> str | None:
    """Why the form can't be sent yet, or None."""
    if not on(db, u): return None
    a = answers(db, u.id, form, ref); q = next((q for q in asked(db, form) if q["must"] and not a.get(q["id"])), None); return f"Please answer: {q['name']}" if q else None

def facts(db: Session, me: M.User, uid: str, form: str, ref: str = "") -> list:
    """For the desk that checks the form. An answer about the person only for staff who may see people."""
    r = db.get(M.KV, (ANS, _key(uid, form, ref)))
    if not r: return []
    qs = _all(db); a = _given(r.value); see = me.role == "owner" or "users.read" in user_perms(db, me)
    return [[qs[i]["name"], "Own question", x if qs[i]["class"] == "work" or see else "Only for staff who may see people"] for i, x in a.items() if i in qs]


# ---------------------------------------------------------------- the person
def _mine(db: Session, u: M.User, form: str, ref: str, change: bool = False) -> str:
    if form not in FORMS or not on(db, u): raise HTTPException(404, "Not available")
    if form == "store" and (ref or change): return B.store_of(db, u, ref, "owner").id      # a store that isn't kept yet: the questions, no answers
    return ""

def _view(db: Session, u: M.User, form: str, ref: str) -> dict:
    a = answers(db, u.id, form, ref); return {"questions": [{"id": q["id"], "name": q["name"], "kind": q["kind"], "choices": q["choices"], "must": q["must"], "about": q["class"], "value": a.get(q["id"], "")} for q in asked(db, form)]}

@router.get("/forms/{form}/more")
def more(form: str, ref: str = Query("", max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _view(db, u, form, _mine(db, u, form, ref))

class AnswersIn(BaseModel): values: dict[str, str] = Field(max_length=MOST)
@router.put("/forms/{form}/more")
def answer(form: str, b: AnswersIn, ref: str = Query("", max_length=40), u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    ref = _mine(db, u, form, ref, True); qs = {q["id"]: q for q in asked(db, form)}
    if set(b.values) - set(qs): raise HTTPException(422, "This question isn't asked any more. Open the page again")
    r = kv_lock(db, ANS, _key(u.id, form, ref), {}); a = _given(r.value); every = _all(db)
    for i, x in b.values.items():
        q, x = qs[i], x.strip()
        if len(x) > 300: raise HTTPException(422, f"At most 300 letters: {q['name']}")
        if x and q["kind"] == "number" and not x.lstrip("-").replace(".", "", 1).isdecimal(): raise HTTPException(422, f"Enter a number: {q['name']}")
        if x and q["kind"] == "yesno" and x not in ("yes", "no"): raise HTTPException(422, f"Answer yes or no: {q['name']}")
        if x and q["kind"] == "choice" and x not in q["choices"]: raise HTTPException(422, f"Choose one: {q['name']}")
        if x: a[i] = x
        else: a.pop(i, None)
    a = {i: x for i, x in a.items() if i in every}; own = {i: x for i, x in a.items() if every[i]["class"] == "person"}
    r.value = {"form": form, "plain": {i: x for i, x in a.items() if i not in own}, "enc": encrypt(json.dumps(own)) if own else None, "said": {i: every[i]["name"] for i in a}, "at": M.now_ms()}
    db.commit(); return _view(db, u, form, ref)


# ---------------------------------------------------------------- the admin's desk
def _f(key, name, kind="text", note="", value=None, choices=(), must=False): return {"key": key, "name": name, "kind": kind, "note": note, "value": value, "choices": [[k, n] for k, n in choices], "must": must}
def _fields(q: dict) -> list: return [_f("name", "The question", value=q.get("name"), must=True), _f("must", "Has to be answered", "switch", value=q.get("must", False)), _f("choices", "Choices, with commas", note="Only for “Choose one”: 2 to 12", value=", ".join(q.get("choices") or []))]

def _clean(v: dict, q: dict) -> dict:
    from .lead_words import look
    name = " ".join(str(v.get("name") or "").split()); ch = [x.strip() for x in str(v.get("choices") or "").split(",") if x.strip()]
    if not 3 <= len(name) <= 120: raise HTTPException(422, "The question: 3 to 120 letters")
    for x in (name, *ch):
        if (hit := look(x))[0]: raise HTTPException(422, f"A form can't ask for {hit[1]}. Papers are added in the Trust vault")
    if q["kind"] == "choice" and not (2 <= len(ch) <= 12 and len(set(ch)) == len(ch) and all(len(x) <= 60 for x in ch)): raise HTTPException(422, "Choices: 2 to 12 different ones, with commas")
    return {**q, "name": name, "must": v.get("must") is True, "choices": ch if q["kind"] == "choice" else []}

@SA.desk("own-questions", "Own questions on forms", area="config", group="Switches", part=FLAG, by_place=False)
def read(db: Session, a: M.User, q: SA.Ask) -> dict:
    rows = sorted(_all(db).items(), key=lambda x: (x[1]["form"], x[1]["at"]))
    return {"note": f"Asked on the form in the app and the web app, without a new version. At most {MOST} for each form. Every answer is in the person's own download and is deleted with the account.",
            "head": ["Question", "Form", "Answer", "What it is", "Has to be answered"], "next": None,
            "rows": [{"id": "new", "cells": ["Add one", "", "", "", ""]}, *({"id": i, "cells": [x["name"], FORMS[x["form"]], KINDS[x["kind"]], CLASSES[x["class"]], x["must"]], "on": x["on"]} for i, x in rows if q.q.lower() in x["name"].lower())]}

@SA.one("own-questions")
def one(db: Session, a: M.User, rid: str) -> dict | None:
    if rid == "new":
        return {"title": "Add a question", "tags": [], "place": {}, "facts": [], "actions": [{"key": "add", "name": "Add it", "fields": [_f("form", "On the form", "choice", choices=FORMS.items(), must=True), _f("kind", "Kind of answer", "choice", choices=KINDS.items(), must=True),
                _f("class", "What the answer is", "choice", "Decides who may read it. It can't be changed later", choices=CLASSES.items(), must=True), *_fields({})]}]}
    q = _all(db).get(rid)
    if not q: return None
    return {"title": q["name"], "tags": ["Asked" if q["on"] else "Not asked"], "place": {}, "facts": [["Form", "", FORMS[q["form"]]], ["Answer", "", KINDS[q["kind"]]], ["What it is", "", CLASSES[q["class"]]]],
            "actions": [{"key": "change", "name": "Change", "fields": _fields(q)}, {"key": "off", "name": "Don't ask it any more", "danger": True} if q["on"] else {"key": "on", "name": "Ask it again"}]}

@SA.act("own-questions")
def act(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    r = kv_lock(db, NS, KEY, {}); have = dict(r.value or {})
    if action == "add":
        for k, of, say in (("form", FORMS, "Choose the form"), ("kind", KINDS, "Choose the kind of answer"), ("class", CLASSES, "Say what the answer is: about the work, or about the person")):
            if v.get(k) not in of: raise HTTPException(422, say)
        rid = "q" + secrets.token_hex(4); have[rid] = _clean(v, {"form": v["form"], "kind": v["kind"], "class": v["class"], "on": True, "at": M.now_ms(), "by": a.id})
    elif action == "change": have[rid] = _clean(v, have[rid])
    else: have[rid] = {**have[rid], "on": action == "on"}
    if sum(q["on"] and q["form"] == have[rid]["form"] for q in have.values()) > MOST: raise HTTPException(409, f"At most {MOST} questions on one form")
    r.value = have; return {"said": "Saved"}


def _before_open(db: Session, s: S.ShopStore) -> str | None:
    o = db.get(M.User, s.owner_id); return missing(db, o, "store", s.id) if o else None

def hook() -> None:
    from .routes_shop_store import BEFORE_OPEN
    if _before_open not in BEFORE_OPEN: BEFORE_OPEN.append(_before_open)
hook()
