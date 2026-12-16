"""Two RAJI parts from the owner's RAJI 1.0 page (samples 4 and 5; "OK all", 16 Dec; release 23). Both OFF; each person may also switch them off for themselves.

rajiPaperDrafts  what RAJI read on a paper (raji_paper.py), corrected by the person, becomes a Hush message, a Glow post and the words of an ad.
                 POST /raji/paper/drafts {text, for}. It only writes words. Nothing is kept, sent, posted or paid: each one opens the ordinary page with the words in
                 it, and each needs its own tap there.
rajiFolders      a folder for one piece of work: RAJI chats, drafts and films, notes and files in one place, and pages of text with their older versions.
                 A folder only points to things that live elsewhere: nothing is copied, and taking something out of a folder never deletes it. What was deleted
                 in its own place leaves the folder by itself. Only a page of text is kept here, encrypted.
KV ("rajifolder", uid) {items}; KV ("rajipage", page id) {owner, title, body, version, rows}. How many folders: the admin's numbers (rji_extra: folders, foldersBy)."""
import secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import String, literal_column, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .crypto_store import decrypt as dec, encrypt as enc
from .db import get_db
from .feature_center import USER_OFF
from .feature_registry import META
from .kvutil import kv_lock
from .ratelimit import write_limit
from .security import current_user

for _k, _needs in (("rajiPaperDrafts", ["rji", "rjiScheduling", "rajiPaper"]), ("rajiFolders", ["rji"])):
    BASE["features"].setdefault(_k, False); META[_k] = ("rji", "vibeloop2", "normal", _needs); USER_OFF.add(_k)
router = APIRouter(tags=["raji"])
NS, PAGE, IN_ONE, PAGES, OLD = "rajifolder", "rajipage", 200, 100, 20


def _door(db: Session, u: M.User, key: str) -> None:
    from .realtime import feature
    from .rji_ai import on_for
    on = feature(db, u, "rajiPaperDrafts") is True and feature(db, u, "rajiPaper") is True if key == "rajiPaperDrafts" else feature(db, u, "rajiFolders") is True
    if not on or not on_for(db, u): raise HTTPException(404, "Not available")


# ---------------------------------------------------------------- one paper, three drafts
KINDS = {"hush": "description", "post": "announcement", "ad": "promo"}
MOST = {"hush": 1000, "post": 2200, "ad": 300}

class DraftsIn(BaseModel):
    text: str = Field(min_length=8, max_length=1200); kinds: list[Literal["hush", "post", "ad"]] = Field(default=["hush", "post", "ad"], min_length=1, max_length=3, alias="for"); lang: str | None = Field(default=None, max_length=10)

@router.post("/raji/paper/drafts")
def drafts(b: DraftsIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    """The words were checked by the person first. Account numbers and codes are hidden before anything reads them."""
    from .assistant import mask
    from .rji_ai import gate
    from .rji_content import _lang_for, draft
    _door(db, u, "rajiPaperDrafts"); g = gate(db, u, "chat"); text, hid = mask(b.text.strip()); lang = _lang_for(db, u, text, b.lang); out = {}
    for k in dict.fromkeys(b.kinds):
        d = {"text": text, "source": "rules"} if k == "hush" else draft(db, u, g["tier"], KINDS[k], text, lang)      # a message to somebody one knows stays in the person's own words
        out[k] = {"text": d["text"][:MOST[k]], "own": d["source"] == "rules"}
    db.commit(); return {"drafts": out, "hidden": hid, "note": "Drafts only. Each one opens its own page, and nothing is sent, posted or paid before you do it there."}


# ---------------------------------------------------------------- folders
KIND = Literal["chat", "draft", "note", "file", "page"]

def most(db: Session, u: M.User) -> int:
    from .perms import is_staff
    from .rji_plans import tier_of
    from .rji_extra import config
    c = config(db); return 1000 if is_staff(u) else int((c["foldersBy"] or {}).get(tier_of(db, u)) or c["folders"])

def _row(db: Session, uid: str): return kv_lock(db, NS, uid, {"items": []})
def _items(row) -> list[dict]: return [dict(x) for x in (row.value or {}).get("items") or []]

def _page(db: Session, uid: str, pid: str, lock: bool = False):
    r = db.get(M.KV, (PAGE, pid[:40]), with_for_update=lock)
    if not r or (r.value or {}).get("owner") != uid: raise HTTPException(404, "Page not found")
    return r

def shown(db: Session, uid: str, refs: list[dict]) -> list[dict]:
    """The things of one folder as they are now in their own places. What is gone, or no longer this person's, is left out."""
    from .notes import doc, out as note
    from .routes_drafts import Draft
    ids = {k: [r["id"] for r in refs if r["kind"] == k] for k in ("chat", "draft", "note", "file", "page")}; got: dict[tuple[str, str], dict] = {}
    for r in db.scalars(select(M.KV).where(M.KV.ns == "rji", M.KV.key.in_([f"conv:{i}" for i in ids["chat"]]))) if ids["chat"] else ():
        if r.value.get("user") == uid: got["chat", r.key[5:]] = {"title": r.value.get("title") or "", "at": r.value.get("at")}
    for d in db.scalars(select(Draft).where(Draft.id.in_(ids["draft"]), Draft.user_id == uid)) if ids["draft"] else (): got["draft", d.id] = {"title": d.title, "at": d.updated_at, "type": "film" if d.kind == "studio" and (d.body or {}).get("v") == 2 else d.kind}
    for n in doc(db, uid)["items"] if ids["note"] else ():
        if n["id"] in ids["note"]: n = note(n); got["note", n["id"]] = {"title": n.get("title") or " ".join(str(n.get("body") or n.get("url") or "").split())[:80], "at": n.get("updatedAt") or n["at"]}
    for m in db.scalars(select(M.MediaFile).where(M.MediaFile.id.in_(ids["file"]), M.MediaFile.owner_id == uid, M.MediaFile.view_once.is_(False))) if ids["file"] else ():
        from .media_links import link
        ref = next(r for r in refs if r["kind"] == "file" and r["id"] == m.id); got["file", m.id] = {"title": ref.get("name") or m.name or "", "type": m.kind, "size": m.size, "view": link(db, ref["url"], uid) if m.scan_status == "clean" else None}
    for r in db.scalars(select(M.KV).where(M.KV.ns == PAGE, M.KV.key.in_(ids["page"]))) if ids["page"] else ():
        if r.value.get("owner") == uid: got["page", r.key] = {"title": r.value.get("title") or "", "at": r.value.get("at"), "version": r.value.get("version")}
    return [{"kind": r["kind"], "id": r["id"], "brand": bool(r.get("brand")), **got[r["kind"], r["id"]]} for r in refs if (r["kind"], r["id"]) in got]

def _one(items: list[dict], fid: str) -> dict:
    f = next((x for x in items if x["id"] == fid), None)
    if not f: raise HTTPException(404, "Folder not found")
    return f

def _out(db: Session, u: M.User, f: dict) -> dict: return {"id": f["id"], "name": f["name"], "at": f["at"], "items": shown(db, u.id, f["refs"])}

class NameIn(BaseModel): name: str = Field(min_length=1, max_length=60)

@router.get("/raji/folders")
def folders(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _door(db, u, "rajiFolders"); r = db.get(M.KV, (NS, u.id)); xs = _items(r) if r else []
    return {"items": sorted(({"id": f["id"], "name": f["name"], "at": f["at"], "count": len(f["refs"])} for f in xs), key=lambda f: -f["at"]), "most": most(db, u)}

@router.post("/raji/folders")
def add(b: NameIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _door(db, u, "rajiFolders"); name = " ".join(b.name.split()); row = _row(db, u.id); xs = _items(row); n = most(db, u)
    if not name: raise HTTPException(400, "Give the folder a name")
    if len(xs) >= n: raise HTTPException(429, f"You can have {n} folders. Delete one first.")
    f = {"id": "rf_" + secrets.token_hex(6), "name": name, "at": M.now_ms(), "refs": []}; row.value = {"items": [*xs, f]}; db.commit(); return _out(db, u, f)

@router.get("/raji/folders/pick")
def pick(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What can go into a folder: the newest of each kind."""
    from .notes import doc, out as note
    from .routes_drafts import Draft
    _door(db, u, "rajiFolders"); conv = db.get(M.KV, ("rji", f"convs:{u.id}")); chats = [{"kind": "chat", "id": c} for c in ((conv.value or {}).get("items") or [])[:60]] if conv else []
    ds = [{"kind": "draft", "id": i} for i in db.scalars(select(Draft.id).where(Draft.user_id == u.id).order_by(Draft.updated_at.desc()).limit(60))]
    notes = [{"kind": "note", "id": n["id"]} for n in sorted((note(x) for x in doc(db, u.id)["items"]), key=lambda n: -(n.get("updatedAt") or n["at"]))[:60]]
    return {"items": sorted(shown(db, u.id, [*chats, *ds, *notes]), key=lambda x: (x["kind"], -(x.get("at") or 0)))}

@router.get("/raji/folders/{fid}")
def folder(fid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _door(db, u, "rajiFolders"); r = db.get(M.KV, (NS, u.id)); return _out(db, u, _one(_items(r) if r else [], fid))

@router.patch("/raji/folders/{fid}")
def rename(fid: str, b: NameIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _door(db, u, "rajiFolders"); name = " ".join(b.name.split()); row = _row(db, u.id); xs = _items(row); f = _one(xs, fid)
    if not name: raise HTTPException(400, "Give the folder a name")
    f["name"] = name; row.value = {"items": xs}; db.commit(); return _out(db, u, f)

@router.delete("/raji/folders/{fid}")
def delete(fid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The folder and its own pages go. Chats, drafts, films, notes and files stay where they live. Works with the switch off too: a person can always remove what is theirs."""
    row = _row(db, u.id); xs = _items(row); f = _one(xs, fid)
    for r in f["refs"]:
        if r["kind"] == "page" and (p := db.get(M.KV, (PAGE, r["id"]))) and p.value.get("owner") == u.id: db.delete(p)
    row.value = {"items": [x for x in xs if x["id"] != fid]}; db.commit(); return {"deleted": True}

class RefIn(BaseModel):
    kind: Literal["chat", "draft", "note", "file"]; id: str = Field(min_length=1, max_length=60); name: str = Field(default="", max_length=80); brand: bool = False
    url: str | None = Field(default=None, max_length=80, pattern=r"^/media/[A-Za-z0-9]{1,40}\.[a-z0-9]{1,5}$")      # a file: its address, as the upload gave it

@router.post("/raji/folders/{fid}/items")
def put_in(fid: str, b: RefIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    _door(db, u, "rajiFolders"); row = _row(db, u.id); xs = _items(row); f = _one(xs, fid); rid = b.url[7:].split(".")[0] if b.kind == "file" and b.url else b.id
    if b.kind == "file" and not b.url: raise HTTPException(422, "A file needs its address")
    ref = {"kind": b.kind, "id": rid, **({"url": b.url, "name": b.name.strip(), "brand": b.brand} if b.kind == "file" else {})}
    if not shown(db, u.id, [ref]): raise HTTPException(404, "Only your own things can go in a folder")
    f["refs"] = [r for r in f["refs"] if (r["kind"], r["id"]) != (b.kind, rid)]
    if len(f["refs"]) >= IN_ONE: raise HTTPException(429, f"A folder holds {IN_ONE} things")
    f["refs"].append(ref); f["at"] = M.now_ms(); row.value = {"items": xs}; db.commit(); return _out(db, u, f)

@router.delete("/raji/folders/{fid}/items/{kind}/{rid}")
def take_out(fid: str, kind: KIND, rid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Out of the folder only. A page lives nowhere else, so it is deleted; the app asks first."""
    row = _row(db, u.id); xs = _items(row); f = _one(xs, fid); had = any((r["kind"], r["id"]) == (kind, rid) for r in f["refs"]); f["refs"] = [r for r in f["refs"] if (r["kind"], r["id"]) != (kind, rid)]
    if had and kind == "page" and (p := db.get(M.KV, (PAGE, rid))) and p.value.get("owner") == u.id: db.delete(p)
    row.value = {"items": xs}; db.commit(); return _out(db, u, f)


# ---------------------------------------------------------------- pages with their older versions
class PageIn(BaseModel): title: str = Field(default="", max_length=120); body: str = Field(default="", max_length=20_000); baseVersion: int | None = Field(default=None, ge=1)

def _pj(r) -> dict: v = r.value; return {"id": r.key, "title": v["title"], "body": dec(v["body"]) if v["body"] else "", "version": v["version"], "at": v["at"], "older": [{"version": x["version"], "at": x["at"], "title": x["title"]} for x in v.get("rows") or []]}

@router.post("/raji/folders/{fid}/pages")
def new_page(fid: str, b: PageIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    _door(db, u, "rajiFolders"); row = _row(db, u.id); xs = _items(row); f = _one(xs, fid)
    if sum(r["kind"] == "page" for x in xs for r in x["refs"]) >= PAGES or len(f["refs"]) >= IN_ONE: raise HTTPException(429, f"You can keep {PAGES} pages. Delete one first.")
    p = M.KV(ns=PAGE, key="rp_" + secrets.token_hex(8), value={"owner": u.id, "title": b.title.strip(), "body": enc(b.body) if b.body else "", "version": 1, "at": M.now_ms(), "rows": []}); db.add(p)
    f["refs"].append({"kind": "page", "id": p.key}); f["at"] = M.now_ms(); row.value = {"items": xs}; db.commit(); return _pj(p)

@router.get("/raji/pages/{pid}")
def page(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): _door(db, u, "rajiFolders"); return _pj(_page(db, u.id, pid))

def _keep(v: dict, title: str, body: str) -> dict:
    """The one that was there goes on top of the older ones; the same words again are no new version."""
    if v["title"] == title and (dec(v["body"]) if v["body"] else "") == body: return v
    return {**v, "title": title, "body": enc(body) if body else "", "version": v["version"] + 1, "at": M.now_ms(), "rows": [{k: v[k] for k in ("version", "at", "title", "body")}, *(v.get("rows") or [])][:OLD]}

@router.put("/raji/pages/{pid}")
def write(pid: str, b: PageIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _door(db, u, "rajiFolders"); r = _page(db, u.id, pid, lock=True)
    if b.baseVersion is not None and b.baseVersion != r.value["version"]: raise HTTPException(409, "This page was changed on another device. Open it again.")
    r.value = _keep(r.value, b.title.strip(), b.body); db.commit(); return _pj(r)

@router.get("/raji/pages/{pid}/older/{version}")
def older(pid: str, version: int, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _door(db, u, "rajiFolders"); x = _old(_page(db, u.id, pid).value, version); return {"version": x["version"], "at": x["at"], "title": x["title"], "body": dec(x["body"]) if x["body"] else ""}

def _old(v: dict, version: int) -> dict:
    x = next((x for x in v.get("rows") or [] if x["version"] == version), None)
    if not x: raise HTTPException(404, "That version is gone")
    return x

@router.post("/raji/pages/{pid}/older/{version}")
def bring_back(pid: str, version: int, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The old one comes back as a new version; the one it replaces is kept too."""
    _door(db, u, "rajiFolders"); r = _page(db, u.id, pid, lock=True); x = _old(r.value, version); r.value = _keep(r.value, x["title"], dec(x["body"]) if x["body"] else ""); db.commit(); return _pj(r)


def erase(db: Session, uid: str) -> None:
    """Account gone: the folders and every page in them. The things they pointed to are erased where they live."""
    for r in db.scalars(select(M.KV).where(M.KV.ns == PAGE, literal_column("(kv.value ->> 'owner')", String) == uid)): db.delete(r)
    if r := db.get(M.KV, (NS, uid)): db.delete(r)
