"""ADMIN-1 translation management on top of the existing language layers (config layer `lang:{code}` →
languages.strings, read by the app through /app-config and t(key, fallback)). No new tables.
Catalogue = Lexicon names + shared ui labels (i18n_catalogue.json, generated from mobile/src/lib/lexicon.ts by
scripts/gen_i18n_catalogue.py) + built-in English strings + base-layer strings + registered keys (KV i18n/keys).
English ("en") is edited in the base layer, so staff can rename a Lexicon name (name.<NewName>) without an app release.
Status: per key "machine" | "reviewed" (KV i18n/status:{lang}; a key without a record inherits its pack's source),
per pack {source: machine|native, reviewed, updatedAt} (KV i18n/meta:{lang}). /app-config serves
languages.meta = {code: {coverage, source, reviewed, updatedAt}} for every offered language.
  GET  /admin/i18n                       languages with coverage (translated / total keys)
  GET  /admin/i18n/{lang}                every key: english, translation, missing
  PUT  /admin/i18n/{lang}                {strings: {key: text | null}, status?: {key: machine|reviewed}} merge (null removes)
  PUT  /admin/i18n/{lang}/meta           {source?: machine|native, reviewed?: bool}
  GET  /admin/i18n/{lang}/export.csv     key,english,text (audited)
  POST /admin/i18n/{lang}/import         {csv} key,text[,…] — all-or-nothing (audited)
  PUT  /admin/i18n/keys                  {key: english}  register app keys (null removes a registered key)
All config perm; every write audited and bumps the config version (apps refetch on ETag)."""
import csv, io, json, pathlib, re, time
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
CFG = perm("languages")   # India-only §14: translators manage language packs
KEY = re.compile(r"^[A-Za-z0-9_.-]{1,80}$")
SEED = json.loads((pathlib.Path(__file__).parent / "i18n_catalogue.json").read_text())
STATUS = ("machine", "reviewed")


def registered(db: Session) -> dict:
    r = db.get(M.KV, ("i18n", "keys")); return dict((r.value if r else None) or {})

def catalogue(db: Session) -> dict:
    base = ((R.layers(db).get("base") or {}).get("languages") or {}).get("strings") or {}
    return {**SEED, **registered(db), **R.EN_STRINGS, **base}

def _lang(db: Session, lang: str) -> str:
    if lang not in (R.languages(db).get("available") or []): raise HTTPException(404, "Language isn't offered (add it in Lingo first)")
    return lang

def _layer_key(lang: str) -> str: return "base" if lang == "en" else f"lang:{lang}"

def strings_of(db: Session, lang: str) -> dict:
    return dict((((R.layers(db).get(_layer_key(lang)) or {}).get("languages") or {}).get("strings")) or {})

def _kv(db: Session, key: str) -> dict:
    r = db.get(M.KV, ("i18n", key)); return dict((r.value if r else None) or {})

def _packs():
    """vibeloop2's code-shipped packs (backend/app/i18n_packs, PRs #179–#182) when present."""
    try:
        from . import i18n_packs; return i18n_packs
    except ImportError: return None

def shipped(lang: str) -> dict:
    P = _packs(); return (P.pack(lang) if P else {"meta": {}, "strings": {}}) if lang != "en" else {"meta": {}, "strings": {}}

def effective(db: Session, lang: str) -> dict:
    """What the app shows: shipped pack strings under the DB layer (DB wins)."""
    return {**shipped(lang)["strings"], **strings_of(db, lang)}

def translatable(cat: dict, db: Session | None = None) -> list[str]:
    """Coverage keys. name.* Lexicon names are Latin-script brand words (vibeloop1, 27 Nov) → not counted as missing.
    With vibeloop2's packs present, the app's key list is i18n_packs.catalog() (nav + actions), plus keys staff register."""
    P = _packs()
    if P:
        reg = registered(db) if db is not None else {}
        return sorted(set(P.catalog()) | {k for k in reg if not k.startswith("name.")})
    return sorted({k for k in cat if not k.startswith("name.")})

def pack_meta(db: Session, lang: str) -> dict:
    m = _kv(db, f"meta:{lang}"); pm = shipped(lang)["meta"]  # staff meta (KV) wins over the shipped pack's meta
    return {"source": m.get("source", pm.get("source", "native" if lang == "en" else "machine")),
            "reviewed": bool(m.get("reviewed", pm.get("reviewed", lang == "en"))), "updatedAt": m.get("updatedAt", pm.get("updatedAt"))}

def key_status(db: Session, lang: str) -> dict: return _kv(db, f"status:{lang}")

def status_of(st: dict, meta: dict, k: str) -> str: return st.get(k) or ("reviewed" if meta["source"] == "native" else "machine")

def _touch(db: Session, lang: str, status_updates: dict | None = None):
    import time
    m = _kv(db, f"meta:{lang}"); m["updatedAt"] = int(time.time() * 1000)
    db.merge(M.KV(ns="i18n", key=f"meta:{lang}", value=m))
    if status_updates:
        st = key_status(db, lang); st.update(status_updates); st = {k: v for k, v in st.items() if v}
        db.merge(M.KV(ns="i18n", key=f"status:{lang}", value=st))

def all_meta(db: Session) -> dict:
    """languages.meta for /app-config (cached per config version)."""
    from .cache import cache
    def build():
        cat = catalogue(db); keys = translatable(cat, db); total = len(keys) or 1; out = {}
        for l in R.languages(db).get("available") or []:
            cov = 1.0 if l == "en" else round(sum(1 for k in keys if effective(db, l).get(k)) / total, 4)  # English is the source text
            out[l] = {"coverage": cov, **pack_meta(db, l)}
        return out
    return cache.get_or_set(f"i18nmeta:{R.version(db)}", 300, build)

def _save(db: Session, a: M.User, lang: str, strings: dict, action: str, detail: str):
    from .routes_config import bump
    from .settings_guard import hold_settings; hold_settings(db)
    key = _layer_key(lang); ls = R.layers(db); layer = dict(ls.get(key) or {})
    layer["languages"] = {**(layer.get("languages") or {}), "strings": strings}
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
    cat = catalogue(db); keys = translatable(cat, db); total = len(keys); langs = R.languages(db)
    out = []
    for l in langs.get("available") or []:
        if l == "en": continue
        s = effective(db, l); done = sum(1 for k in keys if s.get(k)); m = pack_meta(db, l); st = key_status(db, l)
        out.append({"lang": l, "translated": done, "total": total, "missing": total - done, "extra": sum(1 for k in s if k not in cat and k not in keys),
                    "machine": sum(1 for k in keys if s.get(k) and status_of(st, m, k) == "machine"),
                    "coverage": round(done / total, 4) if total else None, **m})
    return {"default": langs.get("default"), "keys": total, "languages": out}

@router.get("/admin/i18n/{lang}")
def one(lang: str, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    _lang(db, lang); cat = catalogue(db); s = strings_of(db, lang); m = pack_meta(db, lang); st = key_status(db, lang)
    if lang == "en":
        rows = [{"key": k, "english": cat[k], "text": s.get(k), "missing": False, "renamed": bool(s.get(k)) and s.get(k) != SEED.get(k, R.EN_STRINGS.get(k))} for k in sorted(cat)]
        return {"lang": lang, "meta": m, "rows": rows, "note": "English: text overrides the built-in name (e.g. rename name.Cockpit) for every app without a release"}
    s = effective(db, lang); keys = set(translatable(cat, db))
    rows = [{"key": k, "english": cat.get(k, k), "text": s.get(k), "missing": not s.get(k) and k in keys, "brandName": k.startswith("name."),
             "status": status_of(st, m, k) if s.get(k) else None} for k in sorted(set(cat) | keys)]
    rows += [{"key": k, "english": None, "text": v, "missing": False, "unknownKey": True} for k, v in sorted(s.items()) if k not in cat and k not in keys]
    return {"lang": lang, "meta": m, "rows": rows}

class PutIn(BaseModel): strings: dict = Field(default_factory=dict); status: dict = Field(default_factory=dict)

@router.put("/admin/i18n/{lang}")
def put(lang: str, b: PutIn, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    _lang(db, lang); s = strings_of(db, lang); changed = 0
    if len(b.strings) > 5000: raise HTTPException(400, "At most 5000 keys per save")
    for k, v in b.strings.items():
        if not isinstance(k, str) or not KEY.match(k): raise HTTPException(400, f"Bad key: {k!r}")
        if v is None: changed += s.pop(k, None) is not None; continue
        if not isinstance(v, str) or not v.strip() or len(v) > 200: raise HTTPException(400, f"{k}: text is 1–200 characters")
        if s.get(k) != v: s[k] = v; changed += 1
    for k, v in b.status.items():
        if not isinstance(k, str) or not KEY.match(k) or v not in STATUS: raise HTTPException(400, f"status values are {STATUS}")
    stat = {**{k: "reviewed" for k, v in b.strings.items() if v is not None}, **b.status}  # a staff edit counts as reviewed
    stat.update({k: None for k, v in b.strings.items() if v is None})
    _touch(db, lang, stat)
    v = _save(db, a, lang, s, "i18n.put", f"{changed} changed, {len(b.status)} status")
    return {"lang": lang, "changed": changed, "configVersion": v}

@router.get("/admin/i18n/{lang}/export.csv")
def export(lang: str, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    _lang(db, lang); cat = catalogue(db); s = strings_of(db, lang)
    b = io.StringIO(); w = csv.writer(b); w.writerow(["key", "english", "text"])
    g = lambda x: ("'" + x) if isinstance(x, str) and x[:1] in ("=", "+", "-", "@") else x  # noqa: E731
    for k in sorted(set(cat) | set(s)): w.writerow([k, g(cat.get(k, "")), g(s.get(k, ""))])
    audit(db, a.handle, "i18n.export", lang); db.commit()
    return Response(b.getvalue(), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="strings-{lang}.csv"'})

class ImportIn(BaseModel):
    csv: str = Field(min_length=3, max_length=2_000_000); status: str = Field(default="reviewed", pattern="^(machine|reviewed)$")

@router.post("/admin/i18n/{lang}/import")
def import_csv(lang: str, b: ImportIn, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    """Columns: key,text  or the export's key,english,text. Empty text = leave as is. One bad row → nothing saved."""
    _lang(db, lang); s = strings_of(db, lang)
    rows = list(csv.reader(io.StringIO(b.csv)))
    head = [x.strip().lower() for x in rows[0]] if rows else []
    ti = head.index("text") if "text" in head else 1
    if head and head[0] == "key": rows = rows[1:]
    errors, changed, touched = [], 0, {}
    for i, r in enumerate(rows, 1):
        if not r or not any(x.strip() for x in r): continue
        k = r[0].strip(); t = (r[ti] if len(r) > ti else "").strip()
        if t.startswith("'") and t[1:2] in ("=", "+", "-", "@"): t = t[1:]
        if not KEY.match(k): errors.append({"row": i, "error": f"bad key {k!r}"}); continue
        if not t or t == "'": continue      # files exported before this fix have "'" in their empty cells
        if len(t) > 200: errors.append({"row": i, "error": f"{k}: over 200 characters"}); continue
        if s.get(k) != t: s[k] = t; changed += 1; touched[k] = b.status
        if len(errors) >= 50: break
    if errors: raise HTTPException(400, {"message": "Nothing imported — fix these rows", "errors": errors})
    _touch(db, lang, touched)
    v = _save(db, a, lang, s, "i18n.import", f"{changed} changed as {b.status}")
    return {"lang": lang, "changed": changed, "configVersion": v}

class MetaIn(BaseModel):
    source: str | None = Field(default=None, pattern="^(machine|native)$"); reviewed: bool | None = None
    reviewer: str | None = Field(default=None, min_length=2, max_length=80); native: bool | None = None  # §13: no "reviewed" without a named native reviewer

@router.put("/admin/i18n/{lang}/meta")
def put_meta(lang: str, b: MetaIn, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    _lang(db, lang)
    if lang == "en": raise HTTPException(400, "English is the source language")
    m = _kv(db, f"meta:{lang}")
    if b.source is not None: m["source"] = b.source
    if b.reviewed is True:
        if not (b.reviewer or "").strip() or b.native is not True: raise HTTPException(400, "Marking a language reviewed needs the native reviewer's name and native: true")
        m.update(reviewer=b.reviewer.strip(), reviewedAt=int(time.time() * 1000), reviewedBy=a.handle)
    if b.reviewed is False:
        for k in ("reviewer", "reviewedAt", "reviewedBy"): m.pop(k, None)
    if b.reviewed is not None: m["reviewed"] = b.reviewed
    db.merge(M.KV(ns="i18n", key=f"meta:{lang}", value=m))
    from .routes_config import bump
    bump(db); audit(db, a.handle, "i18n.meta", f"{lang} {b.model_dump(exclude_none=True)}"); db.commit()
    return pack_meta(db, lang)
