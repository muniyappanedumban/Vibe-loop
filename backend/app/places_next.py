"""Places group of the 45 ideas (owner yes 21 Dec via vl1). Each part has its own switch, all OFF; Feature Center adds per person and per state.
Extends the business list (all_business.py: places of the open map, "Not claimed" until a checked business claims one). Already there, not
built again: claim with a photo (POST /business-list/{id}/mine) and "report wrong information" (POST /business-list/{id}/remove).

The claimed owner (the business behind an approved claim) writes; everybody with the switch reads.
  placeHolidays  PUT /places/{pid}/holidays {days:[YYYY-MM-DD], note}       closed days, e.g. festivals; GET shows the next ones
  placeBusy      POST /places/{pid}/here; GET /places/{pid}/busy           "busy" / "usual" / "quiet" from the last hour's taps (counts only)
  placeQA        POST /places/{pid}/questions {text}; POST .../questions/{qid}/answer {text} (owner); GET /places/{pid}/questions
  placeAccess    PUT /places/{pid}/access {parking, ramp, lift, toilet, note}
  placeMenu      PUT /places/{pid}/menu {items:[{name, price}]}; POST /places/{pid}/menu/read (photo -> lines to check, free reader)
  placeOffers    PUT /places/{pid}/offer {text, until}; GET /places/offers?district=   offers of claimed places, not expired
  placeBadges    GET /places/{pid}/badges                                   claimed, GST on file, visited by staff (admin marks)
  placeTips      POST /places/{pid}/tips {text}; GET /places/{pid}/tips    short tips by people (words checked; staff can hide)
  townPages      GET /town-pages/{district}                                      the district's places by kind, claimed count, offers
  placeClaimSms  POST /business-list/{pid}/sms-code; POST /business-list/{pid}/sms-check {code}: a code to the phone number the map
                 lists for the place proves it is the business's, with no wait for staff. Sent only through auth_otp.deliver (the one SMS
                 path, its caps and its staging stop). With this OFF or SMS not set up, the photo check by staff (all_business.mine) is the way.
Admin: GET /admin/places/said?q= (moderation), POST and DELETE /admin/places/{pid}/visited (marketing.write), DELETE /admin/places/{pid}/tips/{tid} and /questions/{tid} (moderation)."""
import secrets
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .kvutil import kv_put
from .perms import perm
from .realtime import feature
from .security import audit, current_user
from .config_resolver import BASE
from .feature_registry import META

router = APIRouter(tags=["places-next"])
KEYS = ("placeHolidays", "placeBusy", "placeQA", "placeAccess", "placeMenu", "placeOffers", "placeBadges", "placeTips", "townPages", "placeClaimSms")
for _k in KEYS: BASE["features"].setdefault(_k, False); META.setdefault(_k, ("places", "vibeloop4", "normal", []))
NS = "placesNext"; HOUR = 3_600_000


def _kv(db: Session, key: str) -> dict: r = db.get(M.KV, (NS, key)); return dict(r.value) if r and isinstance(r.value, dict) else {}
def _need(db: Session, u: M.User, k: str) -> None:
    if feature(db, u, k) is not True: raise HTTPException(404, "Not available")


def _place(db: Session, pid: str):
    from .travel import TravelPlace
    p = db.get(TravelPlace, pid)
    if not p: raise HTTPException(404, "No such place")
    return p


def _owner(db: Session, u: M.User, pid: str, k: str):
    _need(db, u, k); p = _place(db, pid)
    from .all_business import claimed
    from . import models_ads as A
    org = claimed(db, [pid]).get(pid)
    if not org or db.scalar(select(A.Advertiser.owner_id).where(A.Advertiser.id == org["id"])) != u.id: raise HTTPException(403, "Only the business that claimed this place")
    return p


def _shown(db: Session, u: M.User, items: list) -> list:
    """What people wrote about a place, without who left, is suspended, or has a block with the reader."""
    from .leaving import gone_for
    from .v2common import blocked_ids
    who = {x.handle: x for x in db.scalars(select(M.User).where(M.User.handle.in_({i["by"] for i in items})))} if items else {}; no = blocked_ids(db, u.id) if items else set()
    return [i for i in items if not gone_for(u, w := who.get(i["by"])) and w.id not in no]


def _words(t: str) -> str:
    t = t.strip()
    from .routes_meetings import check_words
    check_words(t); return t


class DaysIn(BaseModel): days: list[str] = Field(default_factory=list, max_length=60); note: str = Field("", max_length=120)


@router.put("/places/{pid}/holidays")
def set_holidays(pid: str, b: DaysIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _owner(db, u, pid, "placeHolidays")
    import re
    if any(not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) for d in b.days): raise HTTPException(400, "Dates as YYYY-MM-DD")
    kv_put(db, NS, "hol:" + pid, {"days": sorted(set(b.days)), "note": _words(b.note) if b.note else ""}); db.commit(); return get_holidays(pid, u, db)


@router.get("/places/{pid}/holidays")
def get_holidays(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "placeHolidays")
    from .activity import today
    v = _kv(db, "hol:" + pid); t = today(M.now_ms())
    return {"next": [d for d in v.get("days", []) if d >= t][:10], "note": v.get("note", ""), "closedToday": t in v.get("days", [])}


@router.post("/places/{pid}/here")
def here(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """One tap per person per hour; only the count of the hour is kept."""
    _need(db, u, "placeBusy"); _place(db, pid); h = M.now_ms() // HOUR
    r = db.get(M.KV, (NS, "busy:" + pid), with_for_update=True); v = dict(r.value) if r else {}
    seen = v.get("seen", []) if v.get("h") == h else []
    from .hmac_keys import mac
    me = mac("places.here", f"{pid}|{u.id}|{h}".encode(), 8)
    if me in seen: db.rollback(); return {"counted": False}
    hist = dict(v.get("hist") or {})
    if v.get("h") is not None and v.get("h") != h:          # a new hour: the last hour's count joins the usual of its weekday-hour
        k = str(int(v["h"]) % 168); hist[k] = round(0.7 * float(hist.get(k, v.get("n", 0))) + 0.3 * v.get("n", 0), 2)
    kv_put(db, NS, "busy:" + pid, {"h": h, "n": (v.get("n", 0) if v.get("h") == h else 0) + 1, "seen": [*seen, me][-2000:], "hist": hist}); db.commit()
    return {"counted": True}


@router.get("/places/{pid}/busy")
def busy(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "placeBusy"); v = _kv(db, "busy:" + pid); h = M.now_ms() // HOUR
    n = v.get("n", 0) if v.get("h") == h else 0; usual = float((v.get("hist") or {}).get(str(h % 168), 0))
    label = "unknown" if n < 3 and usual < 1 else "busy" if n > max(3, usual * 1.5) else "quiet" if n < usual * 0.5 else "usual"
    best = sorted(((float(c), int(k)) for k, c in (v.get("hist") or {}).items() if int(k) // 24 == (h % 168) // 24), key=lambda x: x[0])
    return {"now": label, "quietHour": (best[0][1] % 24 + 5) % 24 if best else None, "note": "From people who tapped 'I am here' this hour; times are India time."}


class TextIn(BaseModel): text: str = Field(min_length=3, max_length=300)


@router.post("/places/{pid}/questions")
def ask(pid: str, b: TextIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "placeQA"); _place(db, pid); qid = "q" + secrets.token_hex(5)
    v = _kv(db, "qa:" + pid); items = [*(v.get("items") or []), {"id": qid, "q": _words(b.text), "by": u.handle, "at": M.now_ms(), "a": None}][-200:]
    kv_put(db, NS, "qa:" + pid, {"items": items}); db.commit(); return {"id": qid}


@router.post("/places/{pid}/questions/{qid}/answer")
def answer(pid: str, qid: str, b: TextIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _owner(db, u, pid, "placeQA"); v = _kv(db, "qa:" + pid); items = v.get("items") or []
    q = next((x for x in items if x["id"] == qid), None)
    if not q: raise HTTPException(404, "No such question")
    q["a"] = _words(b.text); q["aAt"] = M.now_ms(); kv_put(db, NS, "qa:" + pid, {"items": items}); db.commit(); return q


@router.get("/places/{pid}/questions")
def questions(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "placeQA"); return {"items": _shown(db, u, list(reversed(_kv(db, "qa:" + pid).get("items") or [])))[:50]}


class AccessIn(BaseModel): parking: bool = False; ramp: bool = False; lift: bool = False; toilet: bool = False; note: str = Field("", max_length=200)


@router.put("/places/{pid}/access")
def set_access(pid: str, b: AccessIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _owner(db, u, pid, "placeAccess"); v = b.model_dump(); v["note"] = _words(v["note"]) if v["note"] else ""
    kv_put(db, NS, "acc:" + pid, v); db.commit(); return v


@router.get("/places/{pid}/access")
def get_access(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "placeAccess"); return _kv(db, "acc:" + pid) or None


class MenuItem(BaseModel): name: str = Field(min_length=1, max_length=60); price: int = Field(ge=0, le=10_000_000)
class MenuIn(BaseModel): items: list[MenuItem] = Field(default_factory=list, max_length=200)


@router.put("/places/{pid}/menu")
def set_menu(pid: str, b: MenuIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _owner(db, u, pid, "placeMenu"); items = [{"name": _words(i.name), "price": i.price} for i in b.items]
    kv_put(db, NS, "menu:" + pid, {"items": items, "at": M.now_ms()}); db.commit(); return {"items": items}


@router.post("/places/{pid}/menu/read")
async def read_menu(pid: str, photo: UploadFile = File(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A photo of the price board becomes lines to check (our own free reader, read_text.py); nothing is saved until the owner saves."""
    _owner(db, u, pid, "placeMenu")
    raw = await photo.read(6_000_001)
    if len(raw) > 6_000_000: raise HTTPException(413, "The photo is too big")
    from .read_text import words
    t = words(raw)
    if t is None: return {"items": [], "note": "We can't read photos right now. Type the prices in."}
    import re
    items = []
    for line in t.splitlines():
        m = re.match(r"^\s*(.{2,60}?)[\s.:\-–₹Rs]*?(\d{1,6}(?:[.,]\d{1,2})?)\s*/?-?\s*$", line)
        if m and re.search(r"[A-Za-z\u0900-\u0DFF]", m.group(1)): items.append({"name": m.group(1).strip(" .:-"), "price": round(float(m.group(2).replace(",", ".")) * 100)})
    return {"items": items[:200], "note": "Check each line before you save."}


@router.get("/places/{pid}/menu")
def get_menu(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "placeMenu"); v = _kv(db, "menu:" + pid); return {"items": v.get("items", []), "at": v.get("at")}


class OfferIn(BaseModel): text: str = Field(min_length=3, max_length=140); until: int


@router.put("/places/{pid}/offer")
def set_offer(pid: str, b: OfferIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = _owner(db, u, pid, "placeOffers")
    if not (M.now_ms() < b.until <= M.now_ms() + 31 * 24 * HOUR): raise HTTPException(400, "An offer ends within 31 days")
    kv_put(db, NS, "offer:" + pid, {"text": _words(b.text), "until": b.until, "area": p.area, "name": p.name}); db.commit(); return {"ok": True}


@router.get("/places/offers")
def offers(district: str = Query(min_length=2, max_length=90), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "placeOffers"); now = M.now_ms()
    rows = db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like("offer:%"), M.KV.value["area"].as_string() == district).limit(200)).all()
    return {"items": [{"place": r.key[6:], "name": r.value.get("name"), "text": r.value["text"], "until": r.value["until"]} for r in rows if r.value.get("until", 0) > now][:50]}


@router.get("/places/{pid}/badges")
def badges(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "placeBadges"); _place(db, pid)
    from .all_business import claimed
    org = claimed(db, [pid]).get(pid); gst = False
    if org:
        from .routes_ad_billing import AdBilling
        b = db.get(AdBilling, org["id"]); gst = bool(b and b.gstin)
    got = {"claimed": bool(org), "gst": gst, "visited": bool(_kv(db, "visit:" + pid))}
    return {**got, "missing": [k for k, v in got.items() if not v]}


@router.post("/places/{pid}/tips")
def add_tip(pid: str, b: TextIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "placeTips"); _place(db, pid); tid = "t" + secrets.token_hex(5)
    v = _kv(db, "tips:" + pid); items = [x for x in (v.get("items") or []) if x["by"] != u.handle][-99:] + [{"id": tid, "text": _words(b.text)[:200], "by": u.handle, "at": M.now_ms()}]
    kv_put(db, NS, "tips:" + pid, {"items": items}); db.commit(); return {"id": tid}


@router.get("/places/{pid}/tips")
def tips(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "placeTips"); return {"items": _shown(db, u, list(reversed(_kv(db, "tips:" + pid).get("items") or [])))[:30]}


@router.get("/town-pages/{district}")
def town(district: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "townPages")
    from .travel import TravelPlace as P
    kinds = dict(db.execute(select(P.kind, func.count()).where(P.area == district).group_by(P.kind)).all())
    if not kinds: raise HTTPException(404, "No places in this town yet")
    claims = db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == "bizclaim", M.KV.value["state"].as_string() == "yes",
                                                                    M.KV.value["place"].as_string().in_(select(P.id).where(P.area == district)))) or 0
    return {"district": district, "places": sum(kinds.values()), "byKind": kinds, "claimed": claims, "offers": len(offers(district, u, db)["items"]) if feature(db, u, "placeOffers") is True else None}


@router.get("/admin/places/said")
def said(q: str = Query("", max_length=60), a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    """Places with what people wrote about them, newest words first; with q, the places of that name (also without words), to mark a visit."""
    from .travel import TravelPlace as P
    t = q.strip().lower().replace("\\", "").replace("%", "").replace("_", r"\_")
    if len(t) >= 2: ps = list(db.scalars(select(P).where(func.lower(P.name).like(t + "%")).order_by(P.name, P.id).limit(30)))
    else:
        keys = db.scalars(select(M.KV.key).where(M.KV.ns == NS, or_(M.KV.key.like("tips:%"), M.KV.key.like("qa:%")))).all(); ps = list(db.scalars(select(P).where(P.id.in_({k.split(":", 1)[1] for k in keys}))))
    out = []
    for p in ps:
        words = [{"id": x["id"], "kind": k, "text": x.get("text") or x.get("q") or "", "answer": x.get("a"), "by": x["by"], "at": x["at"]} for k, ns in (("tips", "tips:"), ("questions", "qa:")) for x in (_kv(db, ns + p.id).get("items") or [])]
        v = _kv(db, "visit:" + p.id); out.append({"id": p.id, "name": p.name, "area": p.area, "visited": {"by": v.get("by"), "at": v.get("at")} if v else None, "said": sorted(words, key=lambda x: -x["at"])[:50]})
    if len(t) < 2: out = sorted((x for x in out if x["said"]), key=lambda x: -x["said"][0]["at"])[:50]
    return {"items": out, "on": {k: feature(db, None, k) is True for k in ("placeTips", "placeQA", "placeBadges")}}


@router.post("/admin/places/{pid}/visited")
def visited(pid: str, a: M.User = Depends(perm("marketing.write")), db: Session = Depends(get_db)):
    _place(db, pid); kv_put(db, NS, "visit:" + pid, {"by": a.handle, "at": M.now_ms()}); audit(db, a.handle, "places.visited", pid); db.commit(); return {"visited": True}


@router.delete("/admin/places/{pid}/visited")
def not_visited(pid: str, a: M.User = Depends(perm("marketing.write")), db: Session = Depends(get_db)):
    if r := db.get(M.KV, (NS, "visit:" + pid)): db.delete(r); audit(db, a.handle, "places.not_visited", pid); db.commit()
    return {"visited": False}


@router.delete("/admin/places/{pid}/questions/{tid}")
def hide_question(pid: str, tid: str, a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    v = _kv(db, "qa:" + pid); kv_put(db, NS, "qa:" + pid, {"items": [x for x in (v.get("items") or []) if x["id"] != tid]})
    audit(db, a.handle, "places.question.hide", f"{pid} {tid}"); db.commit(); return {"hidden": True}


@router.delete("/admin/places/{pid}/tips/{tid}")
def hide_tip(pid: str, tid: str, a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    v = _kv(db, "tips:" + pid); items = [x for x in (v.get("items") or []) if x["id"] != tid]
    kv_put(db, NS, "tips:" + pid, {"items": items}); audit(db, a.handle, "places.tip.hide", f"{pid} {tid}"); db.commit(); return {"hidden": True}


# ---------------------------------------------------------------- claim a place with an SMS code (placeClaimSms, OFF)
SMS_NS, SMS_TTL, SMS_TRIES, SMS_DAY = "claimsms", 600_000, 5, 3


def _sms_place(db: Session, u: M.User, pid: str):
    from . import all_business as AB
    from .auth_otp import normalize_phone
    AB._need(db, u); _need(db, u, "placeClaimSms"); p = AB._place(db, pid)
    org = next(iter(AB._checked(db, owner=u.id)), None)
    if not org: raise HTTPException(409, "First get your business checked. Then you can say that a place is yours")
    if AB.claimed(db, [pid]): raise HTTPException(409, "Another business has this place already")
    phone = normalize_phone(p.phone or "")
    if not phone: raise HTTPException(409, "The map has no phone number for this place. Send a photo for staff to check instead")
    return AB, p, org, phone


def _hash(code: str, key: str) -> str:
    import hashlib; return hashlib.sha256(f"{key}:{code}".encode()).hexdigest()


@router.post("/business-list/{pid}/sms-code")
def claim_sms_code(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    AB, p, org, phone = _sms_place(db, u, pid)
    from .auth_otp import deliver, mask_phone
    key = f"{pid}:{u.id}"; r = db.get(M.KV, (SMS_NS, key)); v = dict(r.value) if r else {}; now = M.now_ms()
    sent = [t for t in v.get("sent", []) if t > now - 24 * HOUR]
    if len(sent) >= SMS_DAY: raise HTTPException(429, "Three codes a day for one place. Try tomorrow, or send a photo for staff to check")
    if sent and now - sent[-1] < 60_000: raise HTTPException(429, "Wait a minute before asking again")
    code = f"{secrets.randbelow(1_000_000):06d}"
    ok = deliver(db, "sms", phone, u.handle, code, "place claim")
    if ok is None: raise HTTPException(503, "SMS codes are not set up now. Send a photo for staff to check instead")
    if not ok: raise HTTPException(502, "We couldn't send the SMS just now. Try again in a minute, or send a photo")
    kv_put(db, SMS_NS, key, {"hash": _hash(code, key), "exp": now + SMS_TTL, "tries": 0, "sent": [*sent, now], "owner": u.id}); audit(db, u.handle, "claimsms.sent", pid); db.commit()
    return {"sentTo": mask_phone(phone), "minutes": SMS_TTL // 60_000}


class CodeIn(BaseModel): code: str = Field(pattern=r"^\d{6}$")


@router.post("/business-list/{pid}/sms-check")
def claim_sms_check(pid: str, b: CodeIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    AB, p, org, _ = _sms_place(db, u, pid)
    key = f"{pid}:{u.id}"; r = db.get(M.KV, (SMS_NS, key), with_for_update=True); v = dict(r.value) if r else {}
    if not v.get("hash") or v["exp"] < M.now_ms() or v["tries"] >= SMS_TRIES: raise HTTPException(410, "This code has run out. Ask for a new one")
    if not secrets.compare_digest(v["hash"], _hash(b.code, key)):
        r.value = {**v, "tries": v["tries"] + 1}; db.commit(); raise HTTPException(422, "That code isn't right")
    r.value = {k: x for k, x in v.items() if k not in ("hash", "exp", "tries")}
    c = db.get(M.KV, (AB.CLAIM, key))
    if c and c.value.get("state") == "yes": raise HTTPException(409, "It is yours already")
    if not c: AB._ask(db, u, AB.CLAIM, p, {"org": org, "note": "Checked by an SMS code", "photo": None}); c = db.get(M.KV, (AB.CLAIM, key), populate_existing=True)
    if c.value.get("photo"): AB._photo(db, u.id, pid, None)
    c.value = {**{k: x for k, x in c.value.items() if k != "photo"}, "org": org, "state": "yes", "answer": "Checked by an SMS code to the place's phone", "by": "sms", "decidedAt": M.now_ms()}
    db.add(M.Notice(user_id=u.id, kind="business", title="It is yours now", body=f"{p.name}: checked by an SMS code"[:300], route="AllBusiness"))
    audit(db, u.handle, "claimsms.yes", pid); db.commit()
    return {"claimed": True}
