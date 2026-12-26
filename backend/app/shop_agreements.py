"""Agreements with stores, sellers, delivery people, helpers and partners (owner 27 Dec, spec 46; shopAgreements, OFF). Table: models_food.Agreement, one row per version.

Staff write one at the Shop desk "Agreements" (words, a PDF or a photo, or both), a second person approves exactly that text, and only then the other side is asked.
Nothing counts before the other side says yes in the app: a file that was put here is not a yes. An accepted text never changes; a new one is a new version, and the old one
counts until the new one begins. LoopVib writes no legal words here: a lawyer does.
  GET  /shop/agreements · GET /shop/agreements/{id} · GET /shop/agreements/{id}/file
  POST /shop/agreements/{id}/yes {seen}   ·   POST /shop/agreements/{id}/no {why}
These stay open while the switch is OFF: who was asked can still read and answer. The switch stops new ones.
Files are kept sealed in the folder of the papers (trust.BLOB_DIR), not among anybody's photos, so they don't go when a staff member leaves."""
import datetime as dt, hashlib, os, secrets
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, aliased
from . import models as M, shop_admin as SA, trust as TR
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .models_food import Agreement as A
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

PART = "shopAgreements"; router = APIRouter(tags=["shop"]); DAY = 86_400_000; IST = dt.timezone(dt.timedelta(hours=5, minutes=30)); WRITE = write_limit("shop")
BASE["features"].setdefault(PART, False); META.setdefault(PART, ("core", "vibeloop10", "normal", [SA.MASTER]))
KINDS = {"restaurant": "Restaurant partner", "vendor": "Seller or supplier", "driver": "Delivery person or driver", "service": "Service provider", "commission": "Commission", "plan": "Plan", "promo": "Promotion", "area": "For one place"}
PARTIES = {"store": "Store", "driver": "Delivery person", "partner": "Partner (a person)"}
STATES = {"draft": "Being written", "waiting": "Waits for a second person", "sent": "Waiting for their answer", "accepted": "Agreed", "refused": "They said no", "replaced": "A newer version counts", "over": "Ended", "dropped": "Put away"}
OPEN = ("draft", "waiting", "sent")


def rules(db: Session) -> dict:
    r = db.get(M.KV, ("shop", "agreements")); n = (r.value or {}).get("remindDays") if r else None; return {"remindDays": n if type(n) is int and 1 <= n <= 180 else 30}

def party_of(db: Session, party: str, pid: str | None) -> tuple[str, str, dict] | None:
    """(who answers, name, place). A partner is one person and has no place: staff for all of India look at those."""
    if not pid: return None
    if party in ("store", "driver"):
        from .shop_cases import who_of
        return who_of(db, party, pid)
    u = db.get(M.User, pid); return (u.id, f"{u.name} @{u.handle.lstrip('@')}", {"state": None, "district": None}) if u and not (u.settings or {}).get("deletedAt") else None

def print_of(r: A) -> str:
    """What was shown, as one number: the kind, the title, the words, the file itself, the place and the days."""
    return hashlib.sha256("\x1f".join(str(x) for x in (r.kind, r.party, r.party_id, r.area, r.version, r.title, r.words, (r.file_id or "").split("|")[-1], r.from_at, r.until_at)).encode()).hexdigest()

def _step(r: A, what: str, by: str, **more) -> None: r.steps = [*(r.steps or []), {"what": what, "by": by, "at": M.now_ms(), **more}]
def _put(r: A, state: str, by: str, **more) -> None: r.state, r.state_at = state, M.now_ms(); _step(r, state, by, **more)
def _tell(db: Session, r: A, title: str, body: str) -> None:
    if r.person_id: db.add(M.Notice(user_id=r.person_id, kind="account", title=title[:120], body=body[:300], route="ShopAgreement", params={"id": r.id}))
def newer(db: Session, r: A, *states: str) -> A | None: return db.scalar(select(A).where(A.before_id == r.id, A.state.in_(states)).order_by(A.version.desc()).limit(1))
def now_word(r: A, now: int, remind: int = 30) -> str:
    if r.state != "accepted": return STATES.get(r.state, r.state)
    if r.until_at and r.until_at <= now: return "Ended"
    if r.from_at and r.from_at > now: return "Agreed, not begun yet"
    return "Agreed, ends soon" if r.until_at and r.until_at < now + remind * DAY else "Agreed"


# ---------------------------------------------------------------- the file, sealed
def _seal(db: Session, a: M.User, url: str) -> str:
    """The staff member's own upload, copied and sealed. "<blob>|<mime>|<sha-256>"."""
    from . import storage
    from .routes_media import MEDIA_DIR, NAME_RE
    n = NAME_RE.match(url[7:]) if url.startswith("/media/") else None; f = db.get(M.MediaFile, n[1]) if n else None
    if not f or f.owner_id != a.id or f.scan_status == "blocked": raise HTTPException(400, "Add the file again")
    if f.scan_status != "clean": raise HTTPException(409, "The file is still being checked. Try again in a few minutes")
    if f.size > TR.MAX_FILE: raise HTTPException(413, "At most 10 MB")
    tmp = storage.fetch_temp(url[7:]) if storage.is_s3() else None; path = tmp or storage.inside(MEDIA_DIR, url[7:])
    try:
        with open(path or "", "rb") as h: data = h.read(TR.MAX_FILE + 1)
    except OSError: raise HTTPException(400, "Add the file again") from None
    finally: storage.release_temp(tmp)
    mime = TR._sniff(data[:8])
    if not mime: raise HTTPException(400, "Only a PDF, or a photo as JPEG or PNG")
    if mime == "application/pdf" and TR.ACTIVE.search(data): raise HTTPException(400, "This PDF has a program or another file inside. Save it again as a plain PDF")
    data = TR.strip_meta(data, mime); name = secrets.token_hex(16); os.makedirs(TR.BLOB_DIR, mode=0o700, exist_ok=True)
    with os.fdopen(os.open(TR._blob_path(name), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as h: h.write(TR.C.fernet().encrypt(data))
    return f"{name}|{mime}|{hashlib.sha256(data).hexdigest()}"

def _ext(r: A) -> str | None: return {"application/pdf": "pdf", "image/png": "png"}.get(r.file_id.split("|")[1], "jpg") if r.file_id else None
def _file(r: A) -> Response:
    if not r.file_id: raise HTTPException(404, "Not found")
    blob, mime, sha = r.file_id.split("|")
    try:
        with open(TR._blob_path(blob), "rb") as h: data = TR.C.fernet().decrypt(h.read())
    except FileNotFoundError: raise HTTPException(410, "The file isn't there any more") from None
    if hashlib.sha256(data).hexdigest() != sha: raise HTTPException(409, "This is not the file that was agreed to")
    return Response(data, media_type=mime, headers={"X-Content-Type-Options": "nosniff", "Content-Disposition": f'attachment; filename="agreement-{r.id}.{_ext(r)}"', "Cache-Control": "no-store"})


# ---------------------------------------------------------------- the other side
SEEN = ("sent", "accepted", "refused", "replaced", "over")
def _mine(db: Session, u: M.User, rid: str, lock: bool = False) -> A:
    r = db.get(A, rid[:40], with_for_update=True, populate_existing=True) if lock else db.get(A, rid[:40])
    if not r or r.person_id != u.id or r.state not in SEEN: raise HTTPException(404, "Not found")
    return r

def _out(db: Session, r: A, full: bool = False) -> dict:
    now = M.now_ms(); w = party_of(db, r.party, r.party_id); late = bool(r.until_at and r.until_at <= now)
    o = {"id": r.id, "kind": r.kind, "kindName": KINDS.get(r.kind, r.kind), "title": r.title, "name": w[1] if w else "", "party": r.party, "version": r.version, "state": "over" if r.state in ("accepted", "sent") and late else r.state, "from": r.from_at, "until": r.until_at,
         "acceptedAt": r.accepted_at, "soon": r.state == "accepted" and not late and bool(r.until_at and r.until_at < now + rules(db)["remindDays"] * DAY), "at": r.state_at}
    if full: o |= {"words": r.words, "file": _ext(r), "where": (SA._names(db, r.area) or {}).get("name", r.area), "seen": r.print_hash, "canAnswer": r.state == "sent" and not late}
    return o

@router.get("/shop/agreements")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    rs = list(db.scalars(select(A).where(A.person_id == u.id, A.state.in_(SEEN)).order_by(A.state_at.desc()).limit(100))); return {"items": sorted((_out(db, r) for r in rs), key=lambda x: x["state"] != "sent")}

@router.get("/shop/agreements/{rid}")
def mine_one(rid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _out(db, _mine(db, u, rid), True)

@router.get("/shop/agreements/{rid}/file")
def mine_file(rid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _file(_mine(db, u, rid))

class YesIn(BaseModel): seen: str = Field(min_length=64, max_length=64)
class NoIn(BaseModel): why: str = Field(min_length=5, max_length=500)

@router.post("/shop/agreements/{rid}/yes")
def yes(rid: str, b: YesIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """The person's own yes to exactly this text. A second tap changes nothing."""
    r = _mine(db, u, rid, True); now = M.now_ms()
    if r.state == "accepted" and r.accepted_by == u.id: return _out(db, r, True)
    if r.state != "sent": raise HTTPException(409, "There is nothing to answer now")
    if r.until_at and r.until_at <= now: raise HTTPException(409, "The time of this agreement is over")
    if b.seen != r.print_hash or print_of(r) != r.print_hash: raise HTTPException(409, "The text is another one now. Read it again")
    r.accepted_by, r.accepted_at = u.id, now; _put(r, "accepted", u.id, print=r.print_hash); db.flush(); _replace(db, r, now)
    audit(db, u.handle, "shop.agreement.yes", f"{r.id} v{r.version} {r.print_hash[:16]}"); db.commit(); return _out(db, r, True)

@router.post("/shop/agreements/{rid}/no")
def no(rid: str, b: NoIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    r = _mine(db, u, rid, True)
    if r.state != "sent": raise HTTPException(409, "There is nothing to answer now")
    if len(b.why.strip()) < 5: raise HTTPException(400, "Say why")
    _put(r, "refused", u.id, why=b.why.strip()); audit(db, u.handle, "shop.agreement.no", r.id); db.commit(); return _out(db, r, True)

def _replace(db: Session, r: A, now: int) -> None:
    """The version before this one stops when this one begins."""
    if not r.before_id or (r.from_at and r.from_at > now): return
    old = db.get(A, r.before_id, with_for_update=True, populate_existing=True)
    if old and old.state == "accepted": _put(old, "replaced", "clock", by_id=r.id)


# ---------------------------------------------------------------- the clock (shop_orders.SWEEPS): also while the switch is OFF, for what was agreed
def sweep(db: Session) -> None:
    now = M.now_ms(); days = rules(db)["remindDays"]; O = aliased(A)
    for r in db.scalars(select(A).join(O, O.id == A.before_id).where(A.state == "accepted", O.state == "accepted", or_(A.from_at.is_(None), A.from_at <= now)).limit(100)): _replace(db, r, now)
    db.flush()
    for r in db.scalars(select(A).where(A.state == "accepted", A.until_at < now + days * DAY, or_(A.until_at <= now, A.told_at.is_(None))).order_by(A.until_at).limit(100).with_for_update(skip_locked=True)):
        end = f"{dt.datetime.fromtimestamp((r.until_at - 1) / 1000, IST):%d %b %Y}"
        if r.until_at <= now: _put(r, "over", "clock"); _tell(db, r, "An agreement has ended", f"{r.title}: it ended on {end}.")
        else:
            r.told_at = now
            if not newer(db, r, "accepted"): _tell(db, r, "An agreement ends soon", f"{r.title}: it ends on {end}. Our team can send you a new one.")
    db.commit()
from .shop_orders import SWEEPS  # noqa: E402
SWEEPS.append(sweep)


# ---------------------------------------------------------------- the staff's desk
TABS = {"": "To do", "sent": "Waiting for their answer", "on": "Agreed", "soon": "Ending soon", "past": "Over"}
def _busy(db: Session) -> bool: return db.scalar(select(A.id).where(A.state.in_(("sent", "accepted"))).limit(1)) is not None

@SA.desk("agreements", "Agreements", area="shop_stores", group="Sellers", part=PART, busy=_busy)
def _desk(db: Session, a: M.User, q: SA.Ask) -> dict:
    now = M.now_ms(); n = rules(db)["remindDays"]; off = int(q.after) if q.after.isdigit() else 0
    w = {"sent": A.state == "sent", "on": A.state == "accepted", "soon": (A.state == "accepted") & (A.until_at < now + n * DAY), "past": A.state.in_(("replaced", "over", "dropped"))}.get(q.tab, A.state.in_(("draft", "waiting", "refused")))
    sel = select(A).where(w, *([A.title.icontains(q.q, autoescape=True) | (A.party_id == q.q) | (A.id == q.q)] if q.q else [])).order_by(A.until_at if q.tab == "soon" else A.state_at.desc(), A.id); rows, stop = [], off + 2000; more = True
    while more and len(rows) < q.limit and off < stop:
        got = list(db.scalars(sel.offset(off).limit(100))); more = len(got) == 100
        for i, r in enumerate(got):
            x = party_of(db, r.party, r.party_id); p = x[2] if x else {"state": None, "district": None}; off += 1
            if q.where.covers(p["state"], p["district"]) and (not q.state or p["state"] == q.state) and (not q.district or p["district"] == q.district):
                rows.append({"id": r.id, "cells": [r.title, x[1] if x else "Left LoopVib", KINDS.get(r.kind, r.kind), r.version, now_word(r, now, n), {"at": r.until_at - 1} if r.until_at else "No end", {"at": r.state_at}]})
            if len(rows) == q.limit: more = more or i + 1 < len(got); break
    new = [{"id": "new", "cells": ["Write a new agreement", "", "", "", "", "", ""]}] if not q.tab and not q.after and not q.q and SA.live(db, PART) else []
    return {"tabs": [[k, v] for k, v in TABS.items()], "head": ["Title", "With", "Kind", "Version", "Now", "Ends", "Since"], "rows": new + rows, "next": str(off) if more and rows else None,
            "note": "A file that is put here is not a yes: the other side reads it in the app and says yes. A lawyer writes the words.", "settings": [{"key": "remindDays", "name": "Days before the end when both sides are reminded", "note": "1 to 180", "kind": "number", "value": n}]}

def _day(ms: int | None, end: bool = False) -> str | None: return f"{dt.datetime.fromtimestamp((ms - end) / 1000, IST):%Y-%m-%d}" if ms else None
def _fields(r: A | None, new: bool) -> list[dict]:
    f = lambda k, n, kind, v, note="", **m: {"key": k, "name": n, "kind": kind, "value": v, "note": note, **m}      # noqa: E731
    return [*([f("party", "With", "choice", None, choices=[[k, v] for k, v in PARTIES.items()], must=True), f("who", "Who", "text", None, "The number of the store or delivery person, or a partner's @name", must=True)] if new else []),
            f("kind", "Kind", "choice", r.kind if r else None, choices=[[k, v] for k, v in KINDS.items()], must=True), f("title", "Title", "text", r.title if r else None, must=True), f("words", "The words", "long", r.words if r else None, "Written by your lawyer. Empty when the file has them"),
            f("file", "The file", "paper", None, "PDF, JPEG or PNG, at most 10 MB." + (" There is one now; choose another to replace it" if r and r.file_id else "")), f("where", "Where it counts", "text", r.area if r else "IN", "IN for all of India, TN for a state, TN:salem for a district"),
            f("from", "First day", "date", _day(r.from_at) if r else None, "Empty: from the yes"), f("until", "Last day", "date", _day(r.until_at, True) if r else None, "Empty: no end")]

def _refs(db: Session, r: A) -> dict: return dict(db.execute(select(M.User.id, M.User.handle).where(M.User.id.in_({x["by"] for x in r.steps or []}))).all())
def _asked_end(r: A) -> str | None:
    x = next((x for x in reversed(r.steps or []) if x["what"] in ("end_asked", "end_no")), None); return x["by"] if x and x["what"] == "end_asked" else None

@SA.one("agreements")
def _one(db: Session, a: M.User, rid: str) -> dict | None:
    if rid == "new":      # it has no place yet: _act looks at the place of the store or person that is named
        w = SA.where_of(db, a); place = {} if w.all else {"state": (w.districts[0].split(":")[0] if w.districts else w.states[0]), "district": w.districts[0] if w.districts else None}
        return {"title": "A new agreement", "tags": [], "place": place, "facts": [["What happens", "", "It is kept as a draft. A second person approves it, then the other side is asked in the app"]], "actions": [{"key": "add", "name": "Keep it as a draft", "fields": _fields(None, True)}]} if SA.live(db, PART) else None
    r = db.get(A, rid)
    if not r: return None
    x = party_of(db, r.party, r.party_id); now = M.now_ms(); on = SA.live(db, PART); names = _refs(db, r); acts = []; seen = print_of(r); own = a.id == r.person_id
    if on and not own:
        if r.state == "draft": acts += [{"key": "change", "name": "Change", "fields": _fields(r, False)}, *([{"key": "ready", "name": "Ask a second person", "seen": seen}] if (r.words or r.file_id) and x else [])]
        if r.state == "waiting" and a.id not in (r.made_by, _asker(r)) and x: acts.append({"key": "send", "name": "Approve and ask the other side", "seen": seen})
        if r.state == "waiting": acts.append({"key": "back", "name": "Back to the draft"})
        if r.state in ("accepted", "refused", "over") and x and not newer(db, r, *OPEN, "accepted"): acts.append({"key": "next", "name": "Write the next version"})
    if not own:      # to stop something is possible with the switch off too
        if r.state in ("draft", "waiting", "sent"): acts.append({"key": "drop", "name": "Take it back" if r.state == "sent" else "Put it away", "danger": True})
        if r.state == "accepted": acts += [{"key": "end", "name": "End it now", "danger": True}, {"key": "end_no", "name": "Don't end it"}] if (e := _asked_end(r)) and e != a.id else [] if e else [{"key": "end_asked", "name": "Ask a second person to end it", "danger": True}]
    say = {"draft": "Written", "changed": "Changed", "waiting": "A second person was asked", "sent": "Approved, the other side was asked", "accepted": "They said yes", "refused": "They said no", "replaced": "A newer version counts", "over": "Ended", "dropped": "Put away", "end_asked": "Asked to end it", "end_no": "Not ended", "back": "Back to the draft", "opened": "The file was opened"}
    chain, y = [], r
    while y.before_id and len(chain) < 20 and (y := db.get(A, y.before_id)): chain.append([f"Version {y.version}", y.id, now_word(y, now)])
    return {"title": r.title, "tags": [KINDS.get(r.kind, r.kind), f"Version {r.version}", now_word(r, now, rules(db)["remindDays"])], "place": x[2] if x else {"state": None, "district": None},
            "facts": [["With", PARTIES.get(r.party, ""), x[1] if x else "Left LoopVib"], ["Where it counts", "", (SA._names(db, r.area) or {}).get("name", r.area)], ["First day", "", _day(r.from_at) or "From the yes"], ["Last day", "", _day(r.until_at, True) or "No end"], *([["The words", "", r.words]] if r.words else []),
                      *([["They said yes", f"Text {r.print_hash[:16]}", {"at": r.accepted_at}]] if r.accepted_at else []), *([["Why not", "", next((s.get("why", "") for s in reversed(r.steps or []) if s["what"] == "refused"), "")]] if r.state == "refused" else []), *chain],
            **({"files": [{"name": "the file", "path": f"/admin/shop/agreements/{r.id}/file"}]} if r.file_id else {}),
            "table": {"head": ["Step", "Who", "When"], "rows": [[say.get(s["what"], s["what"]), names.get(s["by"], "By itself" if s["by"] == "clock" else "Left"), {"at": s["at"]}] for s in r.steps or []]}, "actions": acts}

def _asker(r: A) -> str | None: return next((x["by"] for x in reversed(r.steps or []) if x["what"] == "waiting"), None)

def _write(db: Session, a: M.User, r: A, v: dict) -> None:
    t = lambda k: str(v.get(k) or "").strip()      # noqa: E731
    if t("kind") not in KINDS: raise HTTPException(422, "Choose the kind")
    if not 3 <= len(t("title")) <= 120: raise HTTPException(422, "Title: 3 to 120 letters")
    if len(t("words")) > 40_000: raise HTTPException(422, "The words: at most 40,000 letters. Add a file for a longer one")
    area = t("where") or "IN"
    if not SA.KEY.match(area) or area.startswith("store:") or not SA._names(db, area): raise HTTPException(422, "Where: IN, a state like TN, or a district like TN:salem")
    def day(k: str) -> dt.datetime | None:
        if not t(k): return None
        try: return dt.datetime.strptime(t(k), "%Y-%m-%d").replace(tzinfo=IST)
        except ValueError: raise HTTPException(422, "Write the day like 2027-01-31") from None
    first, last = day("from"), day("until"); r.from_at = int(first.timestamp() * 1000) if first else None; r.until_at = int((last + dt.timedelta(days=1)).timestamp() * 1000) if last else None
    if r.until_at and r.until_at <= max(r.from_at or 0, M.now_ms()): raise HTTPException(422, "The last day is before the first, or over already")
    r.kind, r.title, r.words, r.area = t("kind"), t("title"), t("words"), area
    if t("file"): r.file_id = _seal(db, a, t("file"))

@SA.act("agreements")
def _act(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    if rid == "new":
        party, who = str(v.get("party") or ""), str(v.get("who") or "").strip()
        if party not in PARTIES: raise HTTPException(422, "Choose who it is with")
        if party == "partner": who = db.scalar(select(M.User.id).where(M.User.handle == "@" + who.lstrip("@"))) or ""
        x = party_of(db, party, who[:40])
        if not x or not SA.where_of(db, a).covers(x[2]["state"], x[2]["district"]): raise HTTPException(404, "Nobody with that number or name")
        if x[0] == a.id: raise HTTPException(403, "Somebody else must write this one")
        r = A(kind="", party=party, party_id=who[:40], person_id=x[0], title="", made_by=a.id, steps=[]); _write(db, a, r, v); _put(r, "draft", a.id); db.add(r); db.flush(); return {"said": "Kept as a draft", "id": r.id}
    r = db.get(A, rid, with_for_update=True, populate_existing=True); x = party_of(db, r.party, r.party_id)      # what the button needs is looked at again under the lock
    if action not in {y["key"] for y in (_one(db, a, rid) or {}).get("actions") or []}: raise HTTPException(409, "This can't be done now. Open it again to see what can")
    if action in ("ready", "send") and v.get("seen") != print_of(r): raise HTTPException(409, "It was changed meanwhile. Open it again and read it")
    if action == "change": _write(db, a, r, v); r.made_by = a.id; _step(r, "changed", a.id); return {"said": "Kept"}
    if action == "ready": r.person_id = x[0]; r.print_hash = print_of(r); _put(r, "waiting", a.id); return {"said": "A second person can approve it now"}
    if action == "send":
        if r.until_at and r.until_at <= M.now_ms(): raise HTTPException(409, "Its last day is over. Write other days first")
        if x[0] == a.id: raise HTTPException(403, "Somebody else must approve this one")
        r.person_id, r.approved_by, r.approved_at = x[0], a.id, M.now_ms(); _put(r, "sent", a.id); _tell(db, r, "An agreement to read", f"{r.title}. Nothing counts before you say yes."); return {"said": "Approved. The other side was asked"}
    if action == "back": r.print_hash = ""; r.state = "draft"; r.state_at = M.now_ms(); _step(r, "back", a.id, why=reason); return {"said": "It is a draft again"}
    if action == "next":
        n = A(kind=r.kind, party=r.party, party_id=r.party_id, person_id=x[0], area=r.area, title=r.title, version=r.version + 1, before_id=r.id, words=r.words, file_id=r.file_id, made_by=a.id, steps=[]); _put(n, "draft", a.id); db.add(n); db.flush(); return {"said": "The next version is a draft now. The one before counts until the new one begins", "id": n.id}
    if action == "drop":
        was = r.state; _put(r, "dropped", a.id, why=reason)
        if was == "sent": _tell(db, r, "An agreement was taken back", f"{r.title}: you don't have to answer.")
        return {"said": "Put away"}
    if action == "end": _put(r, "over", a.id, why=reason); r.until_at = M.now_ms(); _tell(db, r, "An agreement has ended", f"{r.title}: {reason}"); return {"said": "Ended, and they were told"}
    _step(r, action, a.id, why=reason); return {"said": "A second person can end it now" if action == "end_asked" else "It goes on"}

@SA.save("agreements")
def _save(db: Session, a: M.User, values: dict) -> None:
    n = values.get("remindDays")
    if type(n) is not int or not 1 <= n <= 180: raise HTTPException(400, "Use 1 to 180 days")
    r = kv_lock(db, "shop", "agreements"); r.value = {**(r.value or {}), "remindDays": n}

@SA.tile
def _tile(db: Session, a: M.User, w: SA.Where) -> dict | None:
    if not w.all: return None
    n = len(list(db.scalars(select(A.id).where(A.state == "accepted", A.until_at < M.now_ms() + rules(db)["remindDays"] * DAY).limit(1000)))); return {"name": "Agreements ending soon", "value": n, "note": "", "desk": "agreements"} if n else None

class WhyIn(BaseModel): reason: str = Field(min_length=5, max_length=300)
@router.post("/admin/shop/agreements/{rid}/file")
def staff_file(rid: str, b: WhyIn, a: M.User = Depends(perm("shop_stores.read")), db: Session = Depends(get_db)):
    """Every opening is written down, with its reason."""
    r = db.get(A, rid[:40]); x = party_of(db, r.party, r.party_id) if r else None; p = x[2] if x else {"state": None, "district": None}
    if not r or not SA.where_of(db, a).covers(p["state"], p["district"]): raise HTTPException(404, "Not found")
    out = _file(r); audit(db, a.handle, "shop.agreement.file", f"{r.id}: {b.reason.strip()}"[:300]); db.commit(); return out


def erase(db: Session, uid: str) -> None:
    """Somebody leaves. What was agreed stays as a record without the person (routes_trust sets them to none); what was not agreed loses its words and its file."""
    for r in db.scalars(select(A).where(or_(A.person_id == uid, A.party_id == uid)).with_for_update()):
        if not r.accepted_at:
            if r.state in OPEN: _put(r, "dropped", "clock")
            blob = (r.file_id or "").split("|")[0]; r.words, r.title, r.file_id, r.print_hash = "", "Taken back", None, ""
            if blob and not db.scalar(select(A.id).where(A.file_id.startswith(blob), A.id != r.id).limit(1)):
                try: os.remove(TR._blob_path(blob))
                except OSError: pass
        elif r.state == "accepted": _put(r, "over", "clock"); r.until_at = min(r.until_at or M.now_ms(), M.now_ms())
        if r.party_id == uid: r.party_id = None
        r.steps = [{**{k: v for k, v in x.items() if k != "why"}, "by": "left"} if x["by"] == uid else x for x in r.steps or []]
