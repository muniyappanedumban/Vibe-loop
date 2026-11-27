"""ADMIN-1 translation management on top of the existing language layers (config layer `lang:{code}` →
languages.strings, read by the app through /app-config and t(key, fallback)). No new tables.
Catalogue = built-in English strings + base-layer strings + registered keys (KV i18n/keys {key: english}).
  GET  /admin/i18n                       languages with coverage (translated / total keys)
  GET  /admin/i18n/{lang}                every key: english, translation, missing
  PUT  /admin/i18n/{lang}                {strings: {key: text | null}} merge (null removes); validated as a layer
  GET  /admin/i18n/{lang}/export.csv     key,english,text (audited)
  POST /admin/i18n/{lang}/import         {csv} key,text[,…] — all-or-nothing (audited)
  PUT  /admin/i18n/keys                  {key: english}  register app keys (null removes a registered key)
All config perm; every write audited and bumps the config version (apps refetch on ETag)."""
import csv, io, re
from fastapi import APIRouter, Depends, HTTPException, Body
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from . import config_resolver as R
from .security import audit
from .perms import perm

router = APIRouter()
CFG = perm("config")
KEY = re.compile(r"^[A-Za-z0-9_.-]{1,80}$")


def registered(db: Session) -> dict:
    r = db.get(M.KV, ("i18n", "keys")); return dict((r.value if r else None) or {})

def catalogue(db: Session) -> dict:
    base = ((R.layers(db).get("base") or {}).get("languages") or {}).get("strings") or {}
    return {**registered(db), **R.EN_STRINGS, **base}

def _lang(db: Session, lang: str) -> str:
    if lang not in (R.languages(db).get("available") or []): raise HTTPException(404, "Language isn't offered (add it in Lingo first)")
    if lang == "en": raise HTTPException(400, "English is the source text — edit it through the base layer or registered keys")
    return lang

def strings_of(db: Session, lang: str) -> dict:
    return dict((((R.layers(db).get(f"lang:{lang}") or {}).get("languages") or {}).get("strings")) or {})

def _save(db: Session, a: M.User, lang: str, strings: dict, action: str, detail: str):
    from .routes_config import bump
    key = f"lang:{lang}"; ls = R.layers(db); layer = dict(ls.get(key) or {})
    layer["languages"] = {**(layer.get("languages") or {}), "strings": strings}
    if not strings and set(layer) == {"languages"}: layer = {"languages": {"strings": {}}}
    if err := R.validate_layer(key, layer, ls): raise HTTPException(400, err)
    db.merge(M.KV(ns="config", key=key, value=layer)); v = bump(db)
    audit(db, a.handle, action, f"{lang} {detail} v{v}"[:300]); db.commit(); return v

@router.put("/admin/i18n/keys")
def put_keys(b: dict = Body(...), a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    reg = registered(db)
    if len(b) > 5000: raise HTTPException(400, "At most 5000 keys per call")
    for k, v in b.items():
        if not KEY.match(k): raise HTTPException(400, f"Bad key: {k!r}")
        if v is None: reg.pop(k, None); continue
        if not isinstance(v, str) or not v.strip() or len(v) > 200: raise HTTPException(400, f"{k}: English text is 1–200 characters")
        reg[k] = v
    if len(reg) > 20_000: raise HTTPException(400, "Too many registered keys")
    db.merge(M.KV(ns="i18n", key="keys", value=reg)); audit(db, a.handle, "i18n.keys", f"{len(b)} keys"); db.commit()
    return {"keys": len(reg)}

@router.get("/admin/i18n")
def overview(a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    cat = catalogue(db); total = len(cat); langs = R.languages(db)
    out = []
    for l in langs.get("available") or []:
        if l == "en": continue
        s = strings_of(db, l); done = sum(1 for k in cat if s.get(k))
        out.append({"lang": l, "translated": done, "total": total, "missing": total - done, "extra": sum(1 for k in s if k not in cat),
                    "coverage": round(done / total, 4) if total else None})
    return {"default": langs.get("default"), "keys": total, "languages": out}

@router.get("/admin/i18n/{lang}")
def one(lang: str, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    _lang(db, lang); cat = catalogue(db); s = strings_of(db, lang)
    rows = [{"key": k, "english": cat[k], "text": s.get(k), "missing": not s.get(k)} for k in sorted(cat)]
    rows += [{"key": k, "english": None, "text": v, "missing": False, "unknownKey": True} for k, v in sorted(s.items()) if k not in cat]
    return {"lang": lang, "rows": rows}

class PutIn(BaseModel): strings: dict

@router.put("/admin/i18n/{lang}")
def put(lang: str, b: PutIn, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    _lang(db, lang); s = strings_of(db, lang); changed = 0
    if len(b.strings) > 5000: raise HTTPException(400, "At most 5000 keys per save")
    for k, v in b.strings.items():
        if not isinstance(k, str) or not KEY.match(k): raise HTTPException(400, f"Bad key: {k!r}")
        if v is None: changed += s.pop(k, None) is not None; continue
        if not isinstance(v, str) or not v.strip() or len(v) > 200: raise HTTPException(400, f"{k}: text is 1–200 characters")
        if s.get(k) != v: s[k] = v; changed += 1
    v = _save(db, a, lang, s, "i18n.put", f"{changed} changed")
    return {"lang": lang, "changed": changed, "configVersion": v}

@router.get("/admin/i18n/{lang}/export.csv")
def export(lang: str, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    _lang(db, lang); cat = catalogue(db); s = strings_of(db, lang)
    b = io.StringIO(); w = csv.writer(b); w.writerow(["key", "english", "text"])
    g = lambda x: ("'" + x) if isinstance(x, str) and x[:1] in "=+-@" else x  # noqa: E731
    for k in sorted(set(cat) | set(s)): w.writerow([k, g(cat.get(k, "")), g(s.get(k, ""))])
    audit(db, a.handle, "i18n.export", lang); db.commit()
    return Response(b.getvalue(), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="strings-{lang}.csv"'})

class ImportIn(BaseModel): csv: str = Field(min_length=3, max_length=2_000_000)

@router.post("/admin/i18n/{lang}/import")
def import_csv(lang: str, b: ImportIn, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    """Columns: key,text  or the export's key,english,text. Empty text = leave as is. One bad row → nothing saved."""
    _lang(db, lang); s = strings_of(db, lang)
    rows = list(csv.reader(io.StringIO(b.csv)))
    head = [x.strip().lower() for x in rows[0]] if rows else []
    ti = head.index("text") if "text" in head else 1
    if head and head[0] == "key": rows = rows[1:]
    errors, changed = [], 0
    for i, r in enumerate(rows, 1):
        if not r or not any(x.strip() for x in r): continue
        k = r[0].strip(); t = (r[ti] if len(r) > ti else "").strip()
        if t.startswith("'") and t[1:2] in ("=", "+", "-", "@"): t = t[1:]
        if not KEY.match(k): errors.append({"row": i, "error": f"bad key {k!r}"}); continue
        if not t: continue
        if len(t) > 200: errors.append({"row": i, "error": f"{k}: over 200 characters"}); continue
        if s.get(k) != t: s[k] = t; changed += 1
        if len(errors) >= 50: break
    if errors: raise HTTPException(400, {"message": "Nothing imported — fix these rows", "errors": errors})
    v = _save(db, a, lang, s, "i18n.import", f"{changed} changed")
    return {"lang": lang, "changed": changed, "configVersion": v}
