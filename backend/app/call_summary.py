"""The summary of a call, kept for the people who said yes, and the ways out of it (owner, 15 Dec 2026): a chat, PDF, Word, a picture, a share and a link.
Switch callSummaryShare (OFF). Who writes the summary: RAJI on the call (callSummary) calls keep() below, only with the people who BOTH said yes on that call.

  keep(db, conv_id, title, group, media, at, secs, said_yes, points, todos) -> id      todos = [{"who": person id or None, "text": ...}]
  GET    /me/call-summaries                        mine, newest first
  GET    /me/call-summaries/{id}
  DELETE /me/call-summaries/{id}                   for me; the others keep theirs
  GET    /me/call-summaries/{id}/file/{pdf|docx}   {name, mime, file}   the picture is drawn on the phone from the same words
  POST   /me/call-summaries/{id}/link              a secret page without sign-in, for the days the admin allows
  DELETE /me/call-summaries/{id}/link              anybody who was on the call may end it
  GET    /call/{token}                             that page (public site): never indexed, never cached
  GET/PUT /admin/calls/summary                     which ways are open, how long a summary is kept and a link lives

Each person has their own setting, hush callSummaryShare: when somebody who said yes turns it off, no file is made and no link opens for the calls they were on.
Sending it to a chat is the phone's own message, so a sealed chat stays sealed."""
import base64, hashlib, io, re, secrets, zipfile
from typing import Literal
from xml.sax.saxutils import escape
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from . import public_site as S
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_ms
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["calls"])
NS, OF, LINK = "callsum", "callsum_of", "callsum_link"      # the summary; "<person>:<id>" = it is in this person's list; "<hash of the secret>" = an open link
SWITCH, DAY = "callSummaryShare", 86_400_000
WAYS = ("chat", "pdf", "docx", "png", "link")
DEFAULT = {"ways": list(WAYS), "keepDays": 90, "linkDays": 7}
BAD = re.compile(r"[\x00-\x08\x0B\x0C\x0E-\x1F￾￿]")      # not allowed inside a Word file
BASE["features"].setdefault(SWITCH, False); META[SWITCH] = ("hush", "vibeloop5", "normal", ["calls"])


# ---------------------------------------------------------------- what the admin decides
class Rules(BaseModel):
    ways: list[Literal["chat", "pdf", "docx", "png", "link"]] = Field(max_length=5); keepDays: int = Field(ge=1, le=365, strict=True); linkDays: int = Field(ge=1, le=30, strict=True)

class RulesIn(BaseModel):
    rules: Rules; was: Rules; reason: str = Field(min_length=5, max_length=300)

def _read(v) -> dict:
    v = v if isinstance(v, dict) else {}
    num = lambda k, most: v[k] if type(v.get(k)) is int and 1 <= v[k] <= most else DEFAULT[k]      # noqa: E731
    return {"ways": [w for w in WAYS if w in v["ways"]] if isinstance(v.get("ways"), list) else list(WAYS), "keepDays": num("keepDays", 365), "linkDays": num("linkDays", 30)}

def rules(db: Session) -> dict:
    r = db.get(M.KV, ("settings", "callSummary")); return _read(r.value if r else None)

@router.get("/admin/calls/summary")
def get_rules(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)): return {"rules": rules(db)}

@router.put("/admin/calls/summary")
def put_rules(b: RulesIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    new, was = _read(b.rules.model_dump()), _read(b.was.model_dump()); r = kv_lock(db, "settings", "callSummary", {}); now = _read(r.value)
    if now != was: db.rollback(); raise HTTPException(409, "Somebody changed this since. Load the page again")
    r.value = new; audit(db, a.handle, "calls.summary", f"({b.reason}): {', '.join(new['ways']) or 'no way out'}; kept {new['keepDays']} days; links {new['linkDays']} days"); db.commit()
    return {"rules": new}


# ---------------------------------------------------------------- keeping one
def _line(t, most: int) -> str: return " ".join(BAD.sub("", str(t or "")).split())[:most]

def keep(db: Session, conv_id: str, title: str, group: bool, media: str, at: int, secs: int, said_yes: list[str], points: list[str], todos: list[dict]) -> str:
    """For the writer of the summary. Keeps words only, for the people who said yes. The caller commits."""
    yes = list(dict.fromkeys(said_yes)); names = {x.id: x.name for x in db.scalars(select(M.User).where(M.User.id.in_(yes or [""])))}; yes = [i for i in yes if i in names]
    pts = [p for p in (_line(x, 400) for x in points[:30]) if p]
    tds = [{"who": x.get("who") if x.get("who") in names else None, "text": _line(x.get("text"), 300)} for x in todos[:30]]; tds = [x for x in tds if x["text"]]
    if len(yes) < 2 or not (pts or tds): raise ValueError("a summary needs two people who said yes, and something to say")
    sid = "cs_" + secrets.token_urlsafe(12)
    db.add(M.KV(ns=NS, key=sid, value={"conv": conv_id, "title": _line(title, 80) or "Call", "group": bool(group), "media": "video" if media == "video" else "audio", "at": int(at), "secs": max(0, int(secs)),
                                       "people": yes, "names": names, "points": pts, "todos": tds}))
    for i in yes: db.add(M.KV(ns=OF, key=f"{i}:{sid}", value={"at": int(at)}))
    return sid

def _off(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, SWITCH): raise HTTPException(404, "Not found")

def _mine(db: Session, sid: str, u: M.User) -> tuple[M.KV, dict]:
    _off(db, u); r = rules(db); k = db.get(M.KV, (NS, sid[:40])) if db.get(M.KV, (OF, f"{u.id}:{sid[:40]}")) else None
    if not k or u.id not in k.value["people"] or k.value["at"] + r["keepDays"] * DAY <= M.now_ms(): raise HTTPException(404, "Not found")
    return k, r

def _others_ok(db: Session, v: dict) -> bool:
    """Nobody who was on the call said no to files and links."""
    from .realtime import feature
    us = db.scalars(select(M.User).where(M.User.id.in_(v["people"] or [""]))).all()
    return all(((x.settings or {}).get("hush") or {}).get(SWITCH) is not False and feature(db, x, SWITCH) for x in us)

def _link_of(db: Session, v: dict) -> dict | None:
    l = v.get("link"); k = db.get(M.KV, (LINK, l["hash"])) if l else None
    return l if k and k.value["until"] > M.now_ms() else None

def _who(v: dict, i: str | None) -> str | None: return v["names"].get(i, "Somebody") if i else None

def shown(db: Session, sid: str, v: dict, r: dict, me: str) -> dict:
    ok = _others_ok(db, v); l = _link_of(db, v)
    return {"id": sid, "convId": v["conv"], "title": v["title"], "group": v["group"], "media": v["media"], "at": v["at"], "secs": v["secs"], "people": [v["names"][i] for i in v["people"]], "points": v["points"],
            "todos": [{"who": _who(v, t["who"]), "text": t["text"]} for t in v["todos"]], "ways": [w for w in r["ways"] if ok or w == "chat"], "somebodySaidNo": not ok,
            "keptUntil": v["at"] + r["keepDays"] * DAY, "linkDays": r["linkDays"], "link": {"until": l["until"], "mine": l["by"] == me} if l else None}

@router.get("/me/call-summaries")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _off(db, u); r = rules(db); since = M.now_ms() - r["keepDays"] * DAY
    ids = {k.key.split(":", 1)[1]: k.value["at"] for k in db.scalars(select(M.KV).where(M.KV.ns == OF, M.KV.key.startswith(u.id + ":", autoescape=True))) if k.value["at"] > since}
    top = sorted(ids, key=lambda i: -ids[i])[:100]; rows = {k.key: k.value for k in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_(top or [""])))}
    return {"items": [{"id": i, "title": v["title"], "group": v["group"], "media": v["media"], "at": v["at"], "secs": v["secs"], "people": len(v["people"]), "first": (v["points"] or [v["todos"][0]["text"]])[0]} for i in top if (v := rows.get(i))]}

@router.get("/me/call-summaries/{sid}")
def one(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    k, r = _mine(db, sid, u); return shown(db, sid, k.value, r, u.id)

def _let_go(db: Session, k: M.KV, uid: str):
    """One person leaves the summary: out of their list, and the link closes if it was theirs. With the last person the summary goes."""
    v = k.value; row = db.get(M.KV, (OF, f"{uid}:{k.key}"))
    if row: db.delete(row)
    if v.get("link") and v["link"]["by"] == uid: _close(db, k); v = k.value
    db.flush()
    if not db.scalar(select(M.KV.key).where(M.KV.ns == OF, M.KV.key.in_([f"{i}:{k.key}" for i in v["people"]])).limit(1)): _close(db, k); db.delete(k)

def _hold(db: Session, sid: str) -> M.KV | None: return db.get(M.KV, (NS, sid), with_for_update=True, populate_existing=True)

@router.delete("/me/call-summaries/{sid}")
def remove(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _mine(db, sid, u); k = _hold(db, sid)
    if k: _let_go(db, k, u.id)
    db.commit(); return {"ok": True}


# ---------------------------------------------------------------- files
def _when(v: dict) -> str:
    import datetime as dt
    t = dt.datetime.fromtimestamp(v["at"] / 1000, dt.timezone(dt.timedelta(hours=5, minutes=30))); m = max(1, round(v["secs"] / 60))
    return f"{t.day} {t.strftime('%b %Y, %H:%M')} IST · {m} minute{'' if m == 1 else 's'}"

def blocks(v: dict) -> list[tuple[str, str]]:
    """The whole summary as (kind, words): the same for PDF, Word and the link's page."""
    out = [("title", v["title"]), ("small", ("Group " if v["group"] else "") + ("video call" if v["media"] == "video" else "voice call") + f" · {_when(v)}"), ("small", ", ".join(v["names"][i] for i in v["people"]))]
    out[1] = ("small", out[1][1][0].upper() + out[1][1][1:])
    if v["points"]: out += [("head", "What was said"), *(("item", p) for p in v["points"])]
    if v["todos"]: out += [("head", "To do"), *(("item", f"{w}: {t['text']}" if (w := _who(v, t["who"])) else t["text"]) for t in v["todos"])]
    return out + [("small", "Made by RAJI on LoopVib. A summary can have mistakes.")]

def as_pdf(v: dict) -> bytes: return draw_pdf(v["title"], blocks(v))

def draw_pdf(title: str, what: list[tuple[str, str]]) -> bytes:
    """(kind, words) as a PDF: the call summary and a saved RAJI answer (raji_save.py) share this one look."""
    from reportlab.lib.colors import HexColor
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import Paragraph, SimpleDocTemplate
    from .pdf_fonts import BASE as FONT, markup, ready
    f = FONT if ready() else "Helvetica"; st = lambda n, size, color, before, **k: ParagraphStyle(n, fontName=f, fontSize=size, leading=size * 1.5, textColor=HexColor(color), spaceBefore=before, **k)      # noqa: E731
    look = {"title": st("t", 22, "#0D1A40", 0), "small": st("s", 10, "#4A5478", 4), "head": st("h", 14, "#4B4BD8", 16), "item": st("i", 11.5, "#0D1A40", 5, leftIndent=14, bulletIndent=2), "text": st("x", 11.5, "#0D1A40", 6)}
    buf = io.BytesIO(); SimpleDocTemplate(buf, pagesize=A4, title=title, author="LoopVib", leftMargin=54, rightMargin=54, topMargin=54, bottomMargin=54).build(
        [Paragraph(markup(t), look[k], bulletText="•" if k == "item" else None) for k, t in what]); return buf.getvalue()

def as_docx(v: dict) -> bytes:
    W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"; pk = "http://schemas.openxmlformats.org/package/2006"; od = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    look = {"title": (44, "0D1A40", True, 0), "small": (20, "4A5478", False, 40), "head": (28, "4B4BD8", True, 280), "item": (23, "0D1A40", False, 80)}
    def para(kind: str, text: str) -> str:
        size, color, bold, before = look[kind]; b = "<w:b/><w:bCs/>" if bold else ""; item = kind == "item"
        return (f'<w:p><w:pPr><w:spacing w:before="{before}" w:after="40"/>{"<w:ind w:left=" + chr(34) + "360" + chr(34) + " w:hanging=" + chr(34) + "240" + chr(34) + "/>" if item else ""}</w:pPr>'
                f'<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Nirmala UI"/>{b}<w:color w:val="{color}"/><w:sz w:val="{size}"/><w:szCs w:val="{size}"/></w:rPr><w:t xml:space="preserve">{"•  " if item else ""}{escape(BAD.sub("", text))}</w:t></w:r></w:p>')
    head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'; main = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
    files = {"[Content_Types].xml": f'{head}<Types xmlns="{pk}/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="{main}"/></Types>',
             "_rels/.rels": f'{head}<Relationships xmlns="{pk}/relationships"><Relationship Id="rId1" Type="{od}/officeDocument" Target="word/document.xml"/></Relationships>',
             "word/document.xml": f'{head}<w:document xmlns:w="{W}"><w:body>{"".join(para(k, t) for k, t in blocks(v))}<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr></w:body></w:document>'}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for n, t in files.items(): z.writestr(n, t)
    return buf.getvalue()

MAKE = {"pdf": (as_pdf, "application/pdf"), "docx": (as_docx, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")}

def _open_way(db: Session, v: dict, r: dict, way: str):
    if way not in r["ways"]: raise HTTPException(403, "This is turned off")
    if not _others_ok(db, v): raise HTTPException(403, "Somebody on this call doesn't want its summary shared")

@router.get("/me/call-summaries/{sid}/file/{fmt}")
def file(sid: str, fmt: Literal["pdf", "docx"], req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    k, r = _mine(db, sid, u); _open_way(db, k.value, r, fmt); write_limit("call_summary")(req, u, db)
    make, mime = MAKE[fmt]; return {"file": base64.b64encode(make(k.value)).decode(), "ext": fmt, "mime": mime}


# ---------------------------------------------------------------- the link
def _hash(t: str) -> str: return hashlib.sha256(t.encode()).hexdigest()      # the secret itself is never stored

def _close(db: Session, k: M.KV):
    if l := k.value.get("link"):
        if row := db.get(M.KV, (LINK, l["hash"])): db.delete(row)
        k.value = {x: y for x, y in k.value.items() if x != "link"}

@router.post("/me/call-summaries/{sid}/link")
def make_link(sid: str, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A new secret each time: an older link of this summary stops."""
    k, r = _mine(db, sid, u); _open_way(db, k.value, r, "link"); write_limit("call_summary")(req, u, db)
    k = _hold(db, sid)
    if not k: raise HTTPException(404, "Not found")
    _close(db, k); t = secrets.token_urlsafe(24); until = min(M.now_ms() + r["linkDays"] * DAY, k.value["at"] + r["keepDays"] * DAY)
    db.add(M.KV(ns=LINK, key=_hash(t), value={"sum": sid, "until": until})); k.value = {**k.value, "link": {"hash": _hash(t), "by": u.id, "until": until}}
    audit(db, u.handle, "call.summary.link", sid); db.commit(); return {"path": f"/call/{t}", "until": until}

@router.delete("/me/call-summaries/{sid}/link")
def end_link(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _mine(db, sid, u); k = _hold(db, sid)
    if k: _close(db, k)
    db.commit(); return {"ok": True}

@S.router.get("/call/{token}", response_class=HTMLResponse)
def link_page(token: str, req: Request, db: Session = Depends(get_db)):
    l = db.get(M.KV, (LINK, _hash(token))) if len(token) <= 64 else None; r = rules(db)
    k = db.get(M.KV, (NS, l.value["sum"])) if l and l.value["until"] > M.now_ms() and "link" in r["ways"] else None
    by = db.get(M.User, ((k.value.get("link") or {}).get("by")) or "") if k else None
    if not by or by.suspended or k.value["at"] + r["keepDays"] * DAY <= M.now_ms() or not _others_ok(db, k.value): return S.not_found(req)
    E = S.E; tag = {"title": lambda t: f"<h1>{E(t)}</h1>", "small": lambda t: f'<p class="muted">{E(t)}</p>', "head": lambda t: f"<h2>{E(t)}</h2>", "item": lambda t: f'<div class="card" style="margin:8px 0;overflow-wrap:anywhere">{E(t)}</div>'}
    out = S.page(req, "Call summary · LoopVib", "A call summary somebody shared with you.", "".join(tag[x](t) for x, t in blocks(k.value)), "/call", index=False)
    out.headers["Cache-Control"] = "no-store"; out.headers["X-Robots-Tag"] = "noindex, nofollow"; out.headers["Referrer-Policy"] = "no-referrer"; return out


# ---------------------------------------------------------------- going away
def erase(db: Session, uid: str):
    """An erased person: out of their list; for the others the summary stays, without this person's name on it."""
    for key in list(db.scalars(select(M.KV.key).where(M.KV.ns == OF, M.KV.key.startswith(uid + ":", autoescape=True)))):
        k = _hold(db, key.split(":", 1)[1])
        if k: _blank(k, uid); _let_go(db, k, uid)
        elif row := db.get(M.KV, (OF, key)): db.delete(row)
    for sid in list(db.scalars(select(M.KV.key).where(M.KV.ns == NS, M.KV.value["names"][uid].as_string().is_not(None)))):      # they had taken it out of their list; the others still have it
        if k := _hold(db, sid): _blank(k, uid)

def _blank(k: M.KV, uid: str):
    v = k.value; name = v["names"].get(uid) or ""; gone = "Deleted account"
    def cut(t: str) -> str: return re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", gone, t) if name else t
    k.value = {**v, "people": [i for i in v["people"] if i != uid], "names": {i: n for i, n in v["names"].items() if i != uid}, "title": cut(v["title"]), "points": [cut(p) for p in v["points"]],
               "todos": [{"who": None if t["who"] == uid else t["who"], "text": cut(t["text"])} for t in v["todos"]]}

def purge(db: Session, most: int = 500) -> int:
    """Summaries past the admin's days, and links past theirs."""
    now = M.now_ms(); old = now - rules(db)["keepDays"] * DAY; n = 0
    for k in list(db.scalars(select(M.KV).where(M.KV.ns == NS, kv_ms("at") <= old).limit(most).with_for_update(skip_locked=True))):
        _close(db, k); n += 1
        for i in k.value["names"]:
            if row := db.get(M.KV, (OF, f"{i}:{k.key}")): db.delete(row)
        db.delete(k)
    for l in list(db.scalars(select(M.KV).where(M.KV.ns == LINK, kv_ms("until") <= now).limit(most))): db.delete(l); n += 1
    db.commit(); return n

def loop(stop):
    from . import jobs
    from .db import SessionLocal
    while not stop.is_set():
        db = SessionLocal()
        try:
            from .story3d import sweep
            jobs.each(db, purge); sweep(db)      # and invitations of 3D stories past their last day
        finally: db.close()
        jobs.beat("callsummary", 3600)
        stop.wait(3600)
