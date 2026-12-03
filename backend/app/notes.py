"""CAT10K M037 Notes (catalogue 03601-03700): quick note, private note, shared note, saved link, bookmark folder, tags, search,
pinned note, export, reminder. Stored in kv ns "notes" (per user) — no migration. Shared notes are mirrored by reference into the
invitee's kv "notes_in"; note reminders become Notices via planner.remind_due's loop (remind_due below)."""
import json, time, uuid
from urllib.parse import urlparse
from fastapi import APIRouter, Depends, HTTPException, Body, Request
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M, catalog10k as CAT
from .security import current_user
from . import shared_items as SI
from .leaving import gone_for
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
def held(db, uid, new=True) -> SI.Held: h = SI.Held(db, "notes", uid, new); h.d.setdefault("items", []); h.d.setdefault("folders", []); return h
IN = "notes_in"
def opened(db, u, owner, nid, *new) -> SI.Held:
    h = SI.opened(db, u, "notes", owner, lambda d: [g for x in d.get("items") or [] if isinstance(x, dict) and x.get("id") == nid for g in x.get("shared") or []], *new)
    h.d.setdefault("items", []); h.d.setdefault("folders", []); return h
def for_guest(n, u, owner): return {**{k: v for k, v in out(n).items() if k in ("id", "kind", "title", "body", "url", "tags", "at", "updatedAt")}, "private": False, "pinned": False, "folder": None, "remindAt": None, "shared": [u.id], "owner": owner}
def got(db, u, wait=False):
    for x in SI.refs(db, IN, u.id):
        if SI.waiting(x) is not wait or not SI.between(db, x["owner"], u.id): continue
        n = next((n for n in doc(db, x["owner"])["items"] if n["id"] == x["id"]), None)
        if n and not n.get("private") and u.id in (n.get("shared") or []): yield x["owner"], n

def _text(v, n, req=False):
    if v is None and not req: return None
    if not isinstance(v, str) or (req and not v.strip()) or len(v) > n: raise HTTPException(400, f"Text can be up to {n} chars")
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
            if p.scheme not in ("http", "https") or not p.netloc or len(url) > 2000: raise HTTPException(400, "The link must start with http:// or https://")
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
        if r is not None and (not isinstance(r, int) or r < 0): raise HTTPException(400, "Choose a date and time for the reminder")
        n["remindAt"], n["reminded"] = r, None
    if "shared" in b:
        need(db, "shared")
        if n.get("private"): raise HTTPException(400, "Private notes cannot be shared")
        n["shared"] = SI.change(db, u, IN, n["shared"], SI.names(b["shared"], u.id), {"id": n["id"]})
    n["updatedAt"] = now_ms()

@router.post("/me/notes")
def create(b: dict = Body(...), req: Request = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    kind = "link" if b.get("url") else "quick"
    need(db, kind)
    if b.get("private"): need(db, "private")
    new = SI.names(b["shared"], u.id) if "shared" in b else []
    if new: SI.limit(u, req)
    SI.writer(db, u, *new); h = held(db, u.id); d = h.d
    if len(d["items"]) >= 2000: raise HTTPException(400, "Note limit reached")
    n = {"id": f"nt_{uuid.uuid4().hex[:10]}", "kind": kind, "private": bool(b.get("private")), "title": None, "body": None, "url": None,
         "folder": None, "tags": [], "pinned": False, "remindAt": None, "reminded": None, "shared": [], "at": now_ms()}
    _apply(db, u, n, b, d)
    if not (n["title"] or n["body"] or n["url"]): raise HTTPException(400, "empty note")
    d["items"].append(n); h.save(); db.commit(); return out(n)

@router.get("/me/notes")
def list_notes(q: str | None = None, tag: str | None = None, folder: str | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "quick"); items = [out(n) for n in doc(db, u.id)["items"] if not n.get("private") or on(db, "private")]
    if on(db, "shared"):
        items += [for_guest(n, u, o) for o, n in got(db, u)]
    if tag: need(db, "tags"); items = [n for n in items if tag.lower() in n["tags"]]
    if folder: need(db, "folder"); items = [n for n in items if n.get("folder") == folder]
    if q:
        need(db, "search"); ql = q.lower()[:80]
        items = [n for n in items if any(ql in (n.get(k) or "").lower() for k in ("title", "body", "url")) or ql in n["tags"]]
    return {"items": sorted(items, key=lambda n: (not n.get("pinned"), -n.get("updatedAt", n["at"]))), "folders": doc(db, u.id)["folders"]}

@router.patch("/me/notes/{owner}/{nid}")
def patch(owner: str, nid: str, b: dict = Body(...), req: Request = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "quick"); new = SI.names(b["shared"], u.id) if "shared" in b else []
    if new: SI.limit(u, req)
    h = opened(db, u, owner, nid, *new); d = h.d; n = next((x for x in d["items"] if x["id"] == nid), None)
    if not n or (owner != u.id and (n.get("private") or u.id not in n["shared"] or not SI.between(db, owner, u.id) or not SI.accepted(db, IN, u.id, owner, nid))): raise HTTPException(404, "Note not found")
    if owner != u.id:
        need(db, "shared")
        if set(b) - {"title", "body"}: raise HTTPException(403, "Only the owner can change that")
    _apply(db, u, n, b, d); h.save(); db.commit(); return out(n) if owner == u.id else for_guest(n, u, owner)

@router.delete("/me/notes/{nid}")
def delete(nid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    h = opened(db, u, u.id, nid); d = h.d; n = next((x for x in d["items"] if x["id"] == nid), None)
    if not n: raise HTTPException(404, "Note not found")
    SI.change(db, u, IN, n["shared"], [], {"id": nid})
    d["items"] = [x for x in d["items"] if x["id"] != nid]; h.save(); db.commit(); return {"ok": True}

@router.post("/me/notes/folders")
def add_folder(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "folder"); SI.writer(db, u); h = held(db, u.id); d = h.d
    if len(d["folders"]) >= 100: raise HTTPException(400, "Folder limit reached")
    f = {"id": f"nf_{uuid.uuid4().hex[:8]}", "name": _text(b.get("name"), 40, True).strip()}; d["folders"].append(f); h.save(); db.commit(); return f

@router.delete("/me/notes/folders/{fid}")
def del_folder(fid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "folder"); SI.writer(db, u); h = held(db, u.id); d = h.d; d["folders"] = [f for f in d["folders"] if f["id"] != fid]
    for n in d["items"]:
        if n.get("folder") == fid: n["folder"] = None
    h.save(); db.commit(); return {"ok": True}

@router.get("/me/notes/invites")
def invites(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The title only: the note itself after the yes."""
    need(db, "shared"); return {"items": [{"id": n["id"], "title": n.get("title"), "owner": o, "ownerName": x.name, "ownerHandle": x.handle} for o, n in got(db, u, True) if not gone_for(u, x := db.get(M.User, o))]}

@router.post("/me/notes/invites/{owner}/{nid}")
def answer_invite(owner: str, nid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """{accept: true|false}. No also takes something out that was accepted; it works whatever happened between the two."""
    if not isinstance(b.get("accept"), bool): raise HTTPException(400, "accept: true|false")
    SI.writer(db, u, owner)
    if b["accept"] and not SI.between(db, owner, u.id): raise HTTPException(404, "This invitation isn't there any more")
    if b["accept"]: need(db, "shared")      # a no works also when the area is off
    h = held(db, owner, new=False); n = next((x for x in h.d["items"] if x["id"] == nid and u.id in (x.get("shared") or [])), None)
    if n and not b["accept"]: n["shared"] = [x for x in n["shared"] if x != u.id]; h.save()
    had = SI.answer(db, IN, u.id, owner, nid, b["accept"] and n is not None)
    if n or had: db.commit()
    else: db.rollback()
    if (b["accept"] and (not n or not had)) or not (n or had): raise HTTPException(404, "This invitation isn't there any more")
    return {"ok": True}

@router.get("/me/notes/export")
def export(fmt: str = "md", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "export"); items = [out(n) for n in doc(db, u.id)["items"]]
    if fmt == "json": return Response(json.dumps(items, ensure_ascii=False, indent=1), media_type="application/json", headers={"Content-Disposition": 'attachment; filename="notes.json"'})
    if fmt != "md": raise HTTPException(400, "fmt md|json")
    md = "\n\n".join(f"## {n.get('title') or 'Note'}\n" + (f"<{n['url']}>\n" if n.get("url") else "") + (n.get("body") or "") + (f"\n\nTags: {', '.join(n['tags'])}" if n["tags"] else "") for n in items)
    return Response(md + "\n", media_type="text/markdown", headers={"Content-Disposition": 'attachment; filename="notes.md"'})

def _due(d: dict, t: int) -> list: return [x for x in d.get("items") or [] if x.get("remindAt") and not x.get("reminded") and x["remindAt"] <= t]
def remind_due(db: Session) -> int:
    """Each person in a transaction of their own, under the row's lock: a note written meanwhile stays, and one document that can't be read stops nobody else."""
    import logging
    if not on(db, "reminder"): return 0
    from .v2common import chat_notice
    n = 0
    for uid in SI.with_due(db, "notes", lambda v: _due(v, now_ms())):
        try:
            t = now_ms(); r = db.get(M.KV, ("notes", uid), populate_existing=True)
            if not r or not _due(r.value, t): continue
            SI.people(db, uid); h = SI.Held(db, "notes", uid)
            if not SI.here(db.get(M.User, uid)): db.rollback(); continue
            for x in _due(h.d, t): chat_notice(db, uid, "reminder", "Note reminder", x.get("title") or "Your note", "Notes", {"noteId": x["id"]}); x["reminded"] = t; n += 1
            h.save(); db.commit()
        except Exception: db.rollback(); logging.getLogger("vibeloop.notes").exception("a person's note reminders failed")
    db.commit(); return n
