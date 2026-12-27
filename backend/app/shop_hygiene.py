"""Kitchen hygiene checks (owner 21 Dec, preview BRFUZZHorko96eB7BQHT3E): food, grocery, home food, cloud kitchens and home cooks send
6 kitchen photos twice a week, on the days the admin fixes and on random days the store doesn't know in advance. Everything starts OFF.

On and off: the switch shopHygiene (Features page: people, plans) and the Shop places page (all of India, a state, a district, one store),
like every other part of the shop. Which kinds of store, the days, the random check, the hours, the 6 photos and the steps are settings of
the admin desk "Kitchen hygiene" (Sellers).

RAJI 1.0's first look is honest and free: it checks what can be checked without a paid model (live camera, taken inside the check's time,
the same photo sent before, every photo there) and says so; whether a kitchen is clean is decided by a person. A person decides every step:
warning, fee (recorded for the admin's bill, no money moves here), hidden from buyers, blocked. RAJI never blocks a store.

  GET  /shop/stores/{sid}/hygiene                         the check open now and the last ones
  PUT  /shop/stores/{sid}/hygiene/{cid}/photos/{slot}     {url, sha256, takenAt, camera}
  POST /shop/stores/{sid}/hygiene/{cid}/send               RAJI's first look, then a person
  POST /shop/stores/{sid}/hygiene/{cid}/appeal            {why}: a second look by another person"""
import hashlib, hmac, secrets
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .security import current_user
from .ratelimit import write_limit

router = APIRouter(tags=["shop-hygiene"])
PART, NS, CK = "shopHygiene", "hygiene", "hygck"
SA.PARTS[PART] = ("Kitchen hygiene checks", "Food and grocery stores send 6 kitchen photos twice a week; a person decides.", "Sellers")
SA.SERVICES = (*SA.SERVICES, PART)      # closed in a place until the admin opens it there
BASE["features"].setdefault(PART, False); META.setdefault(PART, ("core", "vibeloop7", "normal", [SA.MASTER]))
SLOTS = ["Cooking area", "Storage and fridge", "Washing area", "Staff with gloves and caps", "Waste bins (covered)", "Dry store and shelves"]
DEFAULT = {"kinds": ["home_food", "kitchen", "home_cook", "street", "wholesale"], "days": [0, 3], "perWeek": 2, "random": True, "sendHours": 4, "retakeHours": 24,
           "slots": SLOTS, "feePaise": None, "hideAfter": 3, "windowDays": 30, "salt": ""}
STATUS = {"open": "Waiting for photos", "sent": "Waiting for a person", "ok": "Clean", "fix": "Needs fixing", "late": "Not sent in time", "appeal": "Second look asked"}


def rules(db: Session) -> dict:
    r = db.get(M.KV, (NS, "rules")); return {**DEFAULT, **((r.value if r and isinstance(r.value, dict) else None) or {})}

def applies(db: Session, s: S.ShopStore | None, u: M.User | None = None) -> bool:
    return bool(s) and s.state == "open" and s.kind in rules(db)["kinds"] and SA.on(db, u, PART, **B.place(s))

def _week(now: int) -> datetime:
    d = datetime.fromtimestamp(now / 1000, B.IST); d = d.replace(hour=0, minute=0, second=0, microsecond=0); return d - timedelta(days=d.weekday())

def plan(r: dict, sid: str, week: datetime) -> list[tuple[int, str]]:
    """This week's checks: (when it opens, "fixed" | "random"). The random one replaces the last fixed day, on a day and hour nobody can work out."""
    days = sorted({int(x) % 7 for x in r["days"]})[: max(1, int(r["perWeek"]))]
    out = [(int((week + timedelta(days=d, hours=9)).timestamp() * 1000), "fixed") for d in days]
    if r["random"] and out:
        h = hmac.new((r.get("salt") or "hygiene").encode(), f"{sid}:{week.date()}".encode(), hashlib.sha256).digest()
        free = [d for d in range(7) if d not in days[:-1]] or list(range(7))
        out[-1] = (int((week + timedelta(days=free[h[0] % len(free)], hours=9 + h[1] % 11, minutes=h[2] % 60)).timestamp() * 1000), "random")
    return sorted(out)

def _key(sid: str, week: datetime, n: int) -> str: return f"{sid}:{week.date().isoformat()}:{n}"

def _late(r: dict, c: dict, now: int) -> dict:
    if c["status"] == "open" and now > c["openAt"] + int(r["sendHours"]) * B.HOUR: c = {**c, "status": "late", "strike": True}
    return c

def due(db: Session, s: S.ShopStore, now: int | None = None) -> list[M.KV]:
    """Open this week's checks whose time has come (once each), mark late ones; the store's checks, newest first."""
    now = now or M.now_ms(); r = rules(db); wk = _week(now)
    for n, (at, how) in enumerate(plan(r, s.id, wk)):
        if at <= now: kv_lock(db, CK, _key(s.id, wk, n), {"store": s.id, "openAt": at, "how": how, "status": "open", "slots": r["slots"], "photos": {}, "raji": [], "strike": False})
    rows = list(db.scalars(select(M.KV).where(M.KV.ns == CK, M.KV.key.startswith(s.id + ":")).order_by(M.KV.key.desc()).limit(20)))
    for k in rows:
        v = _late(r, k.value, now)
        if v is not k.value: k.value = v
    db.flush(); return rows

def _shown(k: M.KV, r: dict, now: int) -> dict:
    v = k.value; left = v["openAt"] + int(r["sendHours"]) * B.HOUR - now
    return {"id": k.key, "how": v["how"], "status": v["status"], "statusName": STATUS[v["status"]], "openAt": v["openAt"], "msLeft": max(0, left) if v["status"] == "open" else None,
            "slots": [{"name": n, "sent": n in v["photos"]} for n in v["slots"]], "raji": v["raji"], "decision": v.get("decision"), "step": v.get("step")}

def _mine(db: Session, u: M.User, sid: str, cid: str | None = None) -> tuple[S.ShopStore, M.KV | None]:
    s = B.store_of(db, u, sid)
    if not applies(db, s, u): raise HTTPException(404, "Not found")
    if cid is None: return s, None
    if not cid.startswith(s.id + ":"): raise HTTPException(404, "Not found")
    due(db, s); k = db.scalars(select(M.KV).where(M.KV.ns == CK, M.KV.key == cid).with_for_update()).first()
    if not k: raise HTTPException(404, "Not found")
    return s, k


@router.get("/shop/stores/{sid}/hygiene")
def mine(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s, _ = _mine(db, u, sid); r = rules(db); now = M.now_ms(); rows = due(db, s, now); db.commit()
    st = (s.settings or {}).get("hygiene") or {}
    return {"items": [_shown(k, r, now) for k in rows], "warnings": st.get("strikes", 0), "hidden": bool(st.get("hidden")), "blocked": bool(st.get("blocked")), "feeDue": st.get("feeDue")}

class PhotoIn(BaseModel):
    url: str = Field(..., min_length=8, max_length=300); sha256: str | None = Field(None, pattern=r"^[0-9a-f]{64}$"); takenAt: int; camera: bool

@router.put("/shop/stores/{sid}/hygiene/{cid}/photos/{slot}")
def photo(sid: str, cid: str, slot: int, b: PhotoIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    s, k = _mine(db, u, sid, cid); v = k.value; r = rules(db); retake = v["status"] == "fix" and M.now_ms() < (v.get("decidedAt") or 0) + int(r["retakeHours"]) * B.HOUR
    if v["status"] != "open" and not retake: raise HTTPException(409, "This check is closed")
    if not 0 <= slot < len(v["slots"]): raise HTTPException(404, "Not found")
    if not b.url.startswith("/media/"): raise HTTPException(422, "Take the photo in the app")
    k.value = {**v, "status": "open", "photos": {**v["photos"], v["slots"][slot]: {**b.model_dump(), "sha256": _sha(b.url) or b.sha256 or hashlib.sha256(b.url.encode()).hexdigest()}}}; db.commit(); return {"ok": True}

def _sha(url: str) -> str | None:
    """The photo's own fingerprint, read from the stored file (the same photo sent again is caught whatever the phone says)."""
    from .render import path_of, release
    p = path_of(url)
    if not p: return None
    try:
        with open(p, "rb") as f: return hashlib.file_digest(f, "sha256").hexdigest()
    except OSError: return None
    finally: release(p)

def first_look(db: Session, sid: str, cid: str, v: dict) -> list[dict]:
    """RAJI 1.0's first look: only what can be told without a paid model. The kitchen itself is judged by a person."""
    seen = set()
    for k in db.scalars(select(M.KV).where(M.KV.ns == CK, M.KV.key.startswith(sid + ":"))):
        if k.key != cid: seen |= {p.get("sha256") for p in (k.value.get("photos") or {}).values()}
    out = []
    for n in v["slots"]:
        p = v["photos"].get(n)
        if not p: out.append({"slot": n, "flag": "missing", "why": "No photo"}); continue
        if not p["camera"]: out.append({"slot": n, "flag": "gallery", "why": "Not taken with the live camera"})
        if not v["openAt"] - 5 * B.MIN <= p["takenAt"] <= M.now_ms() + 5 * B.MIN: out.append({"slot": n, "flag": "time", "why": "Taken before this check opened"})
        if p["sha256"] in seen: out.append({"slot": n, "flag": "repeat", "why": "The same photo was sent before"})
    return out

@router.post("/shop/stores/{sid}/hygiene/{cid}/send")
def send(sid: str, cid: str, u: M.User = Depends(write_limit("shop_case")), db: Session = Depends(get_db)):
    s, k = _mine(db, u, sid, cid); v = k.value
    if v["status"] != "open": raise HTTPException(409, "This check is closed")
    miss = [n for n in v["slots"] if n not in v["photos"]]
    if miss: raise HTTPException(422, f"{len(miss)} more photos: {', '.join(miss)}")
    k.value = {**v, "status": "sent", "sentAt": M.now_ms(), "raji": first_look(db, s.id, cid, v)}; db.commit(); return {"ok": True, "raji": k.value["raji"]}

class WhyIn(BaseModel): why: str = Field(..., min_length=3, max_length=500)

@router.post("/shop/stores/{sid}/hygiene/{cid}/appeal")
def appeal(sid: str, cid: str, b: WhyIn, u: M.User = Depends(write_limit("shop_case")), db: Session = Depends(get_db)):
    s, k = _mine(db, u, sid, cid); v = k.value
    if v["status"] not in ("fix", "late"): raise HTTPException(409, "Only a check that needs fixing can be looked at again")
    k.value = {**v, "status": "appeal", "appeal": {"why": b.why, "at": M.now_ms(), "by": u.id, "firstBy": v.get("decidedBy")}}; db.commit(); return {"ok": True}


def step(db: Session, s: S.ShopStore, r: dict, now: int) -> tuple[str, dict]:
    """The step after one more strike: counted in the window, every step an admin setting."""
    since = now - int(r["windowDays"]) * B.DAY
    n = sum(1 for k in db.scalars(select(M.KV).where(M.KV.ns == CK, M.KV.key.startswith(s.id + ":"))) if k.value.get("strike") and (k.value.get("decidedAt") or k.value["openAt"]) >= since)
    h = dict((s.settings or {}).get("hygiene") or {}); h["strikes"] = n
    if n >= int(r["hideAfter"]): h["hidden"] = True; name = "Hidden from buyers"
    elif n >= 2 and r.get("feePaise"): h["feeDue"] = (h.get("feeDue") or 0) + int(r["feePaise"]); name = "Fee"
    else: name = "Warning"
    return name, h

def hidden(s: S.ShopStore) -> bool:
    """For the buyer lists: a store hidden or blocked by a hygiene decision."""
    h = (s.settings or {}).get("hygiene") or {}; return bool(h.get("hidden") or h.get("blocked"))


# ---------------------------------------------------------------- admin desk
def _f(key, name, kind="text", value=None, note="", **kw) -> dict: return {"key": key, "name": name, "kind": kind, "value": value, "must": False, "note": note, **kw}
TABS = [["sent", "Waiting for a person"], ["appeal", "Second look"], ["late", "Not sent in time"], ["fix", "Needs fixing"], ["ok", "Clean"]]

@SA.desk("hygiene", "Kitchen hygiene", area="shop_stores", group="Sellers", part=PART)
def desk(db: Session, a: M.User, q: SA.Ask) -> dict:
    r = rules(db); tab = q.tab or "sent"; rows = []
    for k in db.scalars(select(M.KV).where(M.KV.ns == CK, M.KV.value["status"].as_string() == tab).order_by(M.KV.key.desc()).limit(400)):
        s = db.get(S.ShopStore, k.value["store"])
        if not s or not q.where.covers(s.state_code, s.district) or not q.where.takes(s) or (q.state and s.state_code != q.state) or (q.q and q.q.lower() not in s.name.lower()): continue
        flags = ", ".join(sorted({f["why"] for f in k.value["raji"]})) or "Nothing RAJI can see"
        rows.append({"id": k.key, "cells": [s.name, f"{s.state_code} / {s.town}", "Random" if k.value["how"] == "random" else "Fixed day", flags]})
        if len(rows) >= q.limit: break
    day = ", ".join(B.DAYS[d] for d in r["days"])
    return {"tabs": TABS, "head": ["Store", "State / town", "Check", "RAJI's first look"], "rows": rows, "next": None, "settings": [
        _f("kinds", "Kinds of store checked", value=", ".join(r["kinds"]), note="home_food, kitchen, home_cook, street, wholesale, brand, medicine, with commas"),
        _f("days", "Fixed days", value=day, note="mon, tue, wed, thu, fri, sat, sun"), _f("perWeek", "Checks a week", "number", r["perWeek"]),
        _f("random", "One of them random", "switch", r["random"], note="On a day and hour the store can't know"), _f("sendHours", "Hours to send the photos", "number", r["sendHours"]),
        _f("retakeHours", "Hours to send new photos after 'needs fixing'", "number", r["retakeHours"]), _f("slots", "The photos asked for", value=", ".join(r["slots"]), note="Exactly 6, with commas"),
        _f("feePaise", "Fee on the second strike", "paise", r["feePaise"], note="Empty: no fee. Recorded for the store's bill; nothing is taken here"),
        _f("hideAfter", "Hidden from buyers after this many strikes", "number", r["hideAfter"]), _f("windowDays", "Strikes counted over days", "number", r["windowDays"])]}

@SA.save("hygiene")
def desk_save(db: Session, a: M.User, v: dict) -> None:
    k = kv_lock(db, NS, "rules"); cur = {**DEFAULT, **(k.value or {})}
    kinds = [x.strip() for x in str(v.get("kinds", ",".join(cur["kinds"]))).split(",") if x.strip()]
    days = [B.DAYS.index(x.strip().lower()[:3]) for x in str(v.get("days", "")).split(",") if x.strip()[:3].lower() in B.DAYS] or cur["days"]
    slots = [x.strip()[:40] for x in str(v.get("slots", ",".join(cur["slots"]))).split(",") if x.strip()]
    if len(slots) != 6: raise HTTPException(422, "Exactly 6 photos")
    num = lambda key, lo, hi: max(lo, min(hi, int(v.get(key) if v.get(key) not in (None, "") else cur[key])))      # noqa: E731
    fee = v.get("feePaise", cur["feePaise"])
    k.value = {**cur, "kinds": kinds[:20], "days": sorted(set(days)), "perWeek": num("perWeek", 1, 7), "random": bool(v.get("random", cur["random"])), "sendHours": num("sendHours", 1, 48),
               "retakeHours": num("retakeHours", 1, 168), "slots": slots, "feePaise": None if fee in (None, "") else max(0, int(fee)), "hideAfter": num("hideAfter", 2, 20),
               "windowDays": num("windowDays", 7, 365), "salt": cur.get("salt") or secrets.token_hex(16)}

@SA.one("hygiene")
def desk_one(db: Session, a: M.User, rid: str) -> dict | None:
    k = db.get(M.KV, (CK, rid)); s = db.get(S.ShopStore, k.value["store"]) if k else None
    if not s: return None
    v = k.value; h = (s.settings or {}).get("hygiene") or {}
    acts = [{"key": "ok", "name": "Clean"}, {"key": "fix", "name": "Needs fixing (a strike)", "danger": True}]
    acts += [{"key": "unblock", "name": "Let the store sell again"}] if h.get("blocked") or h.get("hidden") else [{"key": "block", "name": "Block the store", "danger": True}]
    return {"title": s.name, "tags": [STATUS[v["status"]], "Random check" if v["how"] == "random" else "Fixed day"], "place": B.place(s),
            "facts": [["Strikes", f"in the last {rules(db)['windowDays']} days", h.get("strikes", 0)], ["Asked for a second look", "", (v.get("appeal") or {}).get("why", "No")]],
            "table": {"head": ["Photo", "Link", "RAJI's first look"], "rows": [[n, (v["photos"].get(n) or {}).get("url", "Not sent"), ", ".join(f["why"] for f in v["raji"] if f["slot"] == n) or "Nothing RAJI can see"] for n in v["slots"]]},
            "actions": acts}

@SA.act("hygiene")
def desk_act(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    k = db.scalars(select(M.KV).where(M.KV.ns == CK, M.KV.key == rid).with_for_update()).first(); s = db.get(S.ShopStore, k.value["store"], with_for_update=True, populate_existing=True) if k else None
    if not s: raise HTTPException(404, "Not found")
    if s.owner_id == a.id: raise HTTPException(403, "Another person decides about your own store")
    c = k.value; now = M.now_ms()
    if c["status"] == "appeal" and (c.get("appeal") or {}).get("firstBy") == a.id: raise HTTPException(403, "A second look is by another person")
    h = dict((s.settings or {}).get("hygiene") or {})
    if action == "block": h["blocked"] = True; say, said = "Your store is blocked after a kitchen check", "Blocked"
    elif action == "unblock": h["blocked"] = h["hidden"] = False; say, said = "Your store can sell again", "The store can sell again"
    elif action == "ok": k.value = {**c, "status": "ok", "strike": False, "decidedAt": now, "decidedBy": a.id, "decision": reason[:300]}; B.tell(db, s.owner_id, "Kitchen check: clean", reason or "Thank you", "ShopHygiene", s.id); return {"said": "Marked clean"}
    elif action == "fix":
        k.value = {**c, "status": "fix", "strike": True, "decidedAt": now, "decidedBy": a.id, "decision": reason[:300]}; db.flush()
        name, h = step(db, s, rules(db), now); k.value = {**k.value, "step": name}; say, said = f"Kitchen check: {name.lower()}", f"Needs fixing: {name}"
    else: raise HTTPException(422, "Unknown action")
    s.settings = {**(s.settings or {}), "hygiene": h}; B.tell(db, s.owner_id, say, reason, "ShopHygiene", s.id); return {"said": said}
