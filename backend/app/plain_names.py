"""Plain names for the websites (owner 13 Dec: simple names everywhere, one list). The list is data/plain_names.json; the app carries the same
list (mobile/src/lib/lexicon.ts, kept equal by a test) and the admin panel, the Ads website and the landing site read it here.

The second set, "LoopVib names" (owner 16 Dec, features.ownNames, OFF), sits beside it in the same file under "own": one row per name (id, plain, name, from).
It changes words and places only for people who have the switch and have not gone back (settings.ownLook.plain). Admin can change any word; an empty word = the list's.
  GET/PUT /admin/own-names {words: {id: word}, mayGoBack, was, reason}       · the app reads its copy from GET /app-config → ownNames {words, mayGoBack}
  GET /plain-names → {on, names, inText}      on = the Skyline switch (features.skyline), the same one the app uses. No account needed: it is wording."""
import json, pathlib
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .cache import cache
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .security import audit

router = APIRouter()
LIST = json.loads((pathlib.Path(__file__).parent / "data" / "plain_names.json").read_text())
BASE["features"].setdefault("ownNames", False); META.setdefault("ownNames", ("both", "vibeloop8", "normal", ["skyline"]))
OWN = {x["id"]: x for x in LIST["own"]}
NS, KEY, CACHE_KEY = "simple", "ownNames", "simple:ownNames"

@router.get("/plain-names")
def plain_names(resp: Response, db: Session = Depends(get_db)):
    from .realtime import feature
    resp.headers["Cache-Control"] = "public, max-age=300"
    on = feature(db, None, "skyline") is True
    return {"on": on, **({k: LIST[k] for k in ("names", "inText")} if on else {"names": {}, "inText": []})}


# ---------------- LoopVib names: the admin's words ----------------
def own(db: Session) -> dict:
    r = db.get(M.KV, (NS, KEY)); v = dict((r.value if r else None) or {}); w = v.get("words") or {}
    return {"words": {i: str(w[i]) if w.get(i) else x["name"] for i, x in OWN.items()}, "mayGoBack": v.get("mayGoBack") is not False}

def public(db: Session, features: dict) -> dict | None:
    return cache.get_or_set(CACHE_KEY, 30, lambda: own(db)) if features.get("ownNames") is True and features.get("skyline") is True else None

class OwnIn(BaseModel):
    words: dict[str, str] = Field(max_length=40); mayGoBack: bool; was: dict; reason: str = Field(min_length=5, max_length=300)

@router.get("/admin/own-names")
def own_get(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    from .realtime import feature
    return {**own(db), "on": feature(db, None, "ownNames") is True, "rows": [{"id": i, "plain": x["plain"], "name": x["name"]} for i, x in OWN.items()]}

@router.put("/admin/own-names")
def own_put(b: OwnIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    words = {i: " ".join(w.split()) for i, w in b.words.items()}
    if set(words) - set(OWN) or any(len(w) > 18 for w in words.values()): raise HTTPException(422, "A name has 18 letters at most")
    r = kv_lock(db, NS, KEY, {}); now = own(db)
    if b.was != now: db.rollback(); raise HTTPException(409, "Somebody changed these names since. Load the page again")
    full = {i: words.get(i, now["words"][i]) or x["name"] for i, x in OWN.items()}
    bar = [full[i].lower() for i in ("home", "watch", "make")], [full[i].lower() for i in ("talks", "moods")]
    if any(len(set(x)) < len(x) for x in bar): raise HTTPException(422, "Two places in the bar can't have the same name")
    new = {"words": full, "mayGoBack": b.mayGoBack}; r.value = {"words": {i: w for i, w in full.items() if w != OWN[i]["name"]}, "mayGoBack": b.mayGoBack}
    audit(db, a.handle, "names.own", f"({b.reason}): " + ("; ".join([f"{now['words'][i]} → {full[i]}" for i in OWN if full[i] != now["words"][i]] + ([f"may go back: {b.mayGoBack}"] if b.mayGoBack != now["mayGoBack"] else [])) or "no change"))
    db.commit(); cache.delete(CACHE_KEY); return new
