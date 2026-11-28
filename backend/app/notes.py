"""CAT10K M037 Notes (catalogue 03601-03700): quick note, private note, shared note, saved link, bookmark folder, tags, search,
pinned note, export, reminder. Stored in kv ns "notes" (per user) — no migration. Shared notes are mirrored by reference into the
invitee's kv "notes_in"; note reminders become Notices via planner.remind_due's loop (remind_due below)."""
import json, time, uuid
from urllib.parse import urlparse
from fastapi import APIRouter, Depends, HTTPException, Body
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M, catalog10k as CAT
from .security import current_user
from .crypto_store import encrypt as enc, decrypt as dec

router = APIRouter()
AREA = {"quick": 1, "private": 2, "shared": 3, "link": 4, "folder": 5, "tags": 6, "search": 7, "pin": 8, "export": 9, "reminder": 10}
now_ms = lambda: int(time.time() * 1000)

def on(db, k):
    st = CAT.state(db); i = CAT.item_id(37, AREA[k], 1); return CAT.enabled(st, i, "hush") or CAT.enabled(st, i, "glow")
def need(db, *ks):
    for k in ks:
        if not on(db, k): raise HTTPException(403, f"Feature {CAT.item_id(37, AREA[k], 1)} is turned off")
def doc(db, uid):
    r = db.get(M.KV, ("notes", uid)); d = dict(r.value) if r else {}; d.setdefault("items", []); d.setdefault("folders", []); return d
def put(db, uid, d): db.merge(M.KV(ns="notes", key=uid, value=d))
def inbox(db, uid): r = db.get(M.KV, ("notes_in", uid)); return list(r.value.get("items", [])) if r else []
def put_inbox(db, uid, v): db.merge(M.KV(ns="notes_in", key=uid, value={"items": v}))

def _text(v, n, req=False):
    if v is None and not req: return None
    if not isinstance(v, str) or (req and not v.strip()) or len(v) > n: raise HTTPException(400, f"text up to {n} chars")
    return v
def out(n):  # private notes are encrypted at rest; decrypt for the owner
    return {**n, "body": dec(n["body"]) if n.get("private") and n.get("body") else n.get("body")}

def _apply(db, u, n, b, d):
    if "title" in b: n["title"] = _text(b["title"], 120)
    if "body" in b:
        body = _text(b["body"], 10000)
        n["body"] = enc(body) if n.get("private") and body else body
    if "url" in b:
        need(db, "link"); url = b["url"]
        if url is not None:
            p = urlparse(str(url))
            if p.scheme not in ("http", "https") or not p.netloc or len(url) > 2000: raise HTTPException(400, "url must be http(s)")
        n["url"] = url
    if "folder" in b:
        need(db, "folder")
        if b["folder"] is not None and b["folder"] not in [f["id"] for f in d["folders"]]: raise HTTPException(400, "unknown folder")
        n["folder"] = b["folder"]
    if "tags" in b:
        need(db, "tags"); t = b["tags"]
        if not isinstance(t, list) or len(t) > 20: raise HTTPException(400, "up to 20 tags")
        n["tags"] = sorted({str(x).strip().lower()[:30] for x in t if str(x).strip()})
    if "pinned" in b: need(db, "pin"); n["pinned"] = bool(b["pinned"])
    if "remindAt" in b:
        need(db, "reminder"); r = b["remindAt"]
        if r is not None and (not isinstance(r, int) or r < 0): raise HTTPException(400, "remindAt epoch ms")
        n["remindAt"], n["reminded"] = r, None
    if "shared" in b:
        need(db, "shared")
        if n.get("private"): raise HTTPException(400, "Private notes cannot be shared")
        v = b["shared"]
        if not isinstance(v, list) or len(v) > 50: raise HTTPException(400, "up to 50 users")
        v = [x for x in dict.fromkeys(v) if isinstance(x, str) and x != u.id]
        if len(db.scalars(select(M.User.id).where(M.User.id.in_(v))).all()) != len(v): raise HTTPException(400, "unknown user")
        for g in set(n["shared"]) - set(v): put_inbox(db, g, [x for x in inbox(db, g) if x["id"] != n["id"]])
        for g in set(v) - set(n["shared"]): put_inbox(db, g, inbox(db, g) + [{"owner": u.id, "id": n["id"]}])
        n["shared"] = v
    n["updatedAt"] = now_ms()

@router.post("/me/notes")
def create(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    kind = "link" if b.get("url") else "quick"
    need(db, kind)
    if b.get("private"): need(db, "private")
    d = doc(db, u.id)
    if len(d["items"]) >= 2000: raise HTTPException(400, "Note limit reached")
    n = {"id": f"nt_{uuid.uuid4().hex[:10]}", "kind": kind, "private": bool(b.get("private")), "title": None, "body": None, "url": None,
         "folder": None, "tags": [], "pinned": False, "remindAt": None, "reminded": None, "shared": [], "at": now_ms()}
    _apply(db, u, n, b, d)
    if not (n["title"] or n["body"] or n["url"]): raise HTTPException(400, "empty note")
    d["items"].append(n); put(db, u.id, d); db.commit(); return out(n)

@router.get("/me/notes")
def list_notes(q: str | None = None, tag: str | None = None, folder: str | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "quick"); items = [out(n) for n in doc(db, u.id)["items"] if not n.get("private") or on(db, "private")]
    if on(db, "shared"):
        for ref in inbox(db, u.id):
            n = next((x for x in doc(db, ref["owner"])["items"] if x["id"] == ref["id"]), None)
            if n: items.append({**out(n), "owner": ref["owner"]})
    if tag: need(db, "tags"); items = [n for n in items if tag.lower() in n["tags"]]
    if folder: need(db, "folder"); items = [n for n in items if n.get("folder") == folder]
    if q:
        need(db, "search"); ql = q.lower()[:80]
        items = [n for n in items if any(ql in (n.get(k) or "").lower() for k in ("title", "body", "url")) or ql in n["tags"]]
    return {"items": sorted(items, key=lambda n: (not n.get("pinned"), -n.get("updatedAt", n["at"]))), "folders": doc(db, u.id)["folders"]}

@router.patch("/me/notes/{owner}/{nid}")
def patch(owner: str, nid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "quick"); d = doc(db, owner); n = next((x for x in d["items"] if x["id"] == nid), None)
    if not n or (owner != u.id and u.id not in n["shared"]): raise HTTPException(404, "Note not found")
    if owner != u.id:
        need(db, "shared")
        if set(b) - {"title", "body"}: raise HTTPException(403, "Only the owner can change that")
    _apply(db, u, n, b, d); put(db, owner, d); db.commit(); return out(n)

@router.delete("/me/notes/{nid}")
def delete(nid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    d = doc(db, u.id); n = next((x for x in d["items"] if x["id"] == nid), None)
    if not n: raise HTTPException(404, "Note not found")
    for g in n["shared"]: put_inbox(db, g, [x for x in inbox(db, g) if x["id"] != nid])
    d["items"] = [x for x in d["items"] if x["id"] != nid]; put(db, u.id, d); db.commit(); return {"ok": True}

@router.post("/me/notes/folders")
def add_folder(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "folder"); d = doc(db, u.id)
    if len(d["folders"]) >= 100: raise HTTPException(400, "Folder limit reached")
    f = {"id": f"nf_{uuid.uuid4().hex[:8]}", "name": _text(b.get("name"), 40, True).strip()}; d["folders"].append(f); put(db, u.id, d); db.commit(); return f

@router.delete("/me/notes/folders/{fid}")
def del_folder(fid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "folder"); d = doc(db, u.id); d["folders"] = [f for f in d["folders"] if f["id"] != fid]
    for n in d["items"]:
        if n.get("folder") == fid: n["folder"] = None
    put(db, u.id, d); db.commit(); return {"ok": True}

@router.get("/me/notes/export")
def export(fmt: str = "md", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "export"); items = [out(n) for n in doc(db, u.id)["items"]]
    if fmt == "json": return Response(json.dumps(items, ensure_ascii=False, indent=1), media_type="application/json", headers={"Content-Disposition": 'attachment; filename="notes.json"'})
    if fmt != "md": raise HTTPException(400, "fmt md|json")
    md = "\n\n".join(f"## {n.get('title') or 'Note'}\n" + (f"<{n['url']}>\n" if n.get("url") else "") + (n.get("body") or "") + (f"\n\nTags: {', '.join(n['tags'])}" if n["tags"] else "") for n in items)
    return Response(md + "\n", media_type="text/markdown", headers={"Content-Disposition": 'attachment; filename="notes.md"'})

def remind_due(db: Session) -> int:
    if not on(db, "reminder"): return 0
    from .v2common import chat_notice
    t = now_ms(); n = 0
    for r in db.scalars(select(M.KV).where(M.KV.ns == "notes")).all():
        d = dict(r.value); ch = False
        for x in d.get("items", []):
            if x.get("remindAt") and not x.get("reminded") and x["remindAt"] <= t:
                chat_notice(db, r.key, "reminder", "Note reminder", x.get("title") or "Your note", "Notes", {"noteId": x["id"]}); x["reminded"] = t; ch = True; n += 1
        if ch: db.merge(M.KV(ns="notes", key=r.key, value=d))
    if n: db.commit()
    return n
