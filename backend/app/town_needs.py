"""Is it only my house? and Blood help nearby (ideas26 #19 areaCuts, #20 bloodHelp; both OFF; owner yes 26 Dec).
  GET /town/cuts · PUT /town/cuts {kind, area} · POST /town/cuts/back {kind, back}
      Power, water or network. One report a person and kind; it ends after limits.cutHours. Others see only how many in the same area, and only from limits.cutsShowFrom on;
      never who or which home. "Back" is said when limits.cutsBackFrom of those who reported say so (or all, when fewer reported).
  GET|PUT|DELETE /me/blood {group, lastGiven}      my group and town, to be asked. Kept encrypted, never shown to anybody, staff included
  POST /blood {group, units, hospital, by, phone} · GET /blood · DELETE /blood/{id}      a request waits until a NAMED CHECKER has phoned
  POST /blood/{id}/yes · POST /blood/{id}/no       a donor's answer; the phone number of the request is given only to a donor who said yes
  GET|PUT /admin/blood {checkers, helpline}        config right; without a named checker nobody can ask
  GET /admin/blood/requests · POST /admin/blood/requests/{id} {ok, note}      only the named checkers
Never money: a request with words about money is refused. LoopVib does not test, promise or store blood; the hospital checks everybody."""
import re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from typing import Literal
from . import models as M, near_base as N
from .crypto_store import decrypt, encrypt
from .db import get_db
from .kvutil import kv_lock, kv_ms, kv_put
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

CUTS, BLOOD, C, D, R, Y, CFG = "areaCuts", "bloodHelp", "areacut", "blooddonor", "bloodreq", "bloodyes", ("appcfg", "bloodHelp")
router = APIRouter(tags=["town-needs"])

# ---------------------------------------------------------------- cuts
KINDS = ("power", "water", "network")

def _cuts(db: Session, u: M.User) -> str: N.need(db, u, CUTS); return N.town(u)

def _area(db: Session, u: M.User, t: str, kind: str, area: str) -> dict:
    since = M.now_ms() - N.count(db, u, "limits.cutHours", 8, 1, 48) * N.HOUR; k = f"{t}|{N.norm(area)}|{kind}"
    rows = list(db.scalars(select(M.KV).where(M.KV.ns == C, M.KV.value["where"].as_string() == k, kv_ms("at") > since)))
    n, back = len(rows), sum(1 for r in rows if r.value.get("back")); show = N.count(db, u, "limits.cutsShowFrom", 3, 2, 50); need = min(n, N.count(db, u, "limits.cutsBackFrom", 3, 1, 50))
    return {"people": n if n >= show else None, "few": 0 < n < show, "back": bool(n) and back >= need, "saidBack": back if n >= show else None, "backNeeds": need, "rows": rows}

@router.get("/town/cuts")
def cuts(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t = _cuts(db, u); out = []
    for k in KINDS:
        m = N.get(db, C, f"{u.id}:{k}"); live = bool(m) and m["at"] > M.now_ms() - N.count(db, u, "limits.cutHours", 8, 1, 48) * N.HOUR; area = m.get("area", "") if m else ""
        x = _area(db, u, t, k, area) if area else {"people": None, "few": False, "back": False, "saidBack": None, "backNeeds": 0}; x.pop("rows", None)
        out.append({"kind": k, "area": area, "mine": live, "mineAt": m["at"] if live else None, "mineBack": bool(live and m.get("back")), **x})
    return {"town": u.city, "items": out}

class CutIn(BaseModel): kind: Literal["power", "water", "network"]; area: str = Field(min_length=2, max_length=60)

@router.put("/town/cuts")
def cut(b: CutIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    t = _cuts(db, u); area = N.place(b.area)
    if re.search(r"\d ?/ ?\d|\b(?:no|door|flat|plot)\.? ?\d", " ".join(area.split()), re.I): raise HTTPException(422, "Write the street or the area only, without a house number")
    N.once_more(db, "areacutday", u.id, 30, "That is enough for today")
    kv_put(db, C, f"{u.id}:{b.kind}", {"where": f"{t}|{N.norm(area)}|{b.kind}", "area": area, "at": M.now_ms(), "back": False}); db.commit(); return cuts(u, db)

class BackIn(BaseModel): kind: Literal["power", "water", "network"]; back: bool = True

@router.post("/town/cuts/back")
def is_back(b: BackIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    t = _cuts(db, u); r = kv_lock(db, C, f"{u.id}:{b.kind}", {})
    if not r.value: db.rollback(); raise HTTPException(404, "You have not reported this")
    before = _area(db, u, t, b.kind, r.value["area"])["back"]; r.value = {**r.value, "back": b.back}; db.flush(); x = _area(db, u, t, b.kind, r.value["area"])
    told = [k.key.split(":")[0] for k in x["rows"] if not k.value.get("back") and not k.key.startswith(f"{u.id}:")] if x["back"] and not before else []; area = r.value["area"]; db.commit()
    for i in told: N.tell(i, {"power": "Power is back?", "water": "Water is back?", "network": "Network is back?"}[b.kind], f"{x['saidBack'] or 'Some'} people in {area} say it is back", "AreaCuts", {})
    return cuts(u, db)

# ---------------------------------------------------------------- blood
GROUPS = ("O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+")
def gives(donor: str, patient: str) -> bool:
    """Red cells: every antigen of the donor must be in the patient. The hospital decides in the end."""
    has = lambda g: {*g.rstrip("+-").replace("O", ""), *("+" if g.endswith("+") else "")}  # noqa: E731
    return has(donor) <= has(patient)
MONEY = re.compile(r"₹|\brs\.?\b|\brupees?\b|\bmoney\b|\bpay(ment|ing)?\b|\bpaid\b|\bprice\b|\breward\b|\bcash\b|\bupi\b|பணம்|पैसा|पैसे", re.I)

def _cfg(db: Session) -> dict: v = N.get(db, *CFG); return {"checkers": v.get("checkers") or [], "helpline": v.get("helpline") or "104"}
def _open(db: Session) -> bool:
    from .perms import STAFF_ROLES
    return any((o := db.get(M.User, i)) and o.role in STAFF_ROLES and not o.suspended for i in _cfg(db)["checkers"])
def _blood(db: Session, u: M.User) -> str: N.need(db, u, BLOOD); N.adult(u, "Blood help"); return N.town(u)

class DonorIn(BaseModel): group: Literal["O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"]; lastGiven: str | None = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")

def _donor(db: Session, uid: str) -> dict | None:
    v = N.get(db, D, uid)
    return {"group": decrypt(v["group"]), "lastGiven": decrypt(v["last"]) if v.get("last") else None} if v else None

@router.get("/me/blood")
def my_blood(u: M.User = Depends(current_user), db: Session = Depends(get_db)): _blood(db, u); return {"donor": _donor(db, u.id), "open": _open(db), "town": u.city, "helpline": _cfg(db)["helpline"]}

@router.put("/me/blood")
def join(b: DonorIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    t = _blood(db, u)
    if b.lastGiven and b.lastGiven > N.today(): raise HTTPException(422, "The date can't be in the future")
    kv_put(db, D, u.id, {"town": t, "group": encrypt(b.group), "last": encrypt(b.lastGiven) if b.lastGiven else None, "at": M.now_ms()}); db.commit(); return my_blood(u, db)

@router.delete("/me/blood")
def leave(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if r := db.get(M.KV, (D, u.id)): db.delete(r)
    db.commit(); return {"donor": None}

class NeedIn(BaseModel):
    group: Literal["O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"]; units: int = Field(1, ge=1, le=10); hospital: str = Field(min_length=4, max_length=120)
    by: str = Field(min_length=3, max_length=60, description="by when, in words"); phone: str = Field(pattern=r"^\+?[0-9 ]{10,16}$")

def _req(db: Session, i: str) -> dict:
    v = N.get(db, R, i)
    if not v: raise HTTPException(404, "Request not found")
    return v
def _rj(db: Session, i: str, v: dict, u: M.User) -> dict:
    yes = N.many(db, Y, f"{i}:"); said = next((r.value["yes"] for r in yes if r.key == f"{i}:{u.id}"), None); mine = v["by"] == u.id
    out = {"id": i, "group": v["group"], "units": v["units"], "hospital": v["hospital"], "when": v["when"], "state": v["state"] if v["until"] > M.now_ms() else "ended", "at": v["at"], "until": v["until"], "mine": mine, "said": said, "yes": sum(1 for r in yes if r.value["yes"])}
    if mine or said: out["phone"] = decrypt(v["phone"])
    if mine: out["note"] = v.get("note"); out["donors"] = [N.person(db, r.key.split(":")[1]) for r in yes if r.value["yes"]]
    return out

@router.post("/blood")
def ask(b: NeedIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    t = _blood(db, u)
    if not _open(db): raise HTTPException(409, f"Blood help is not open yet. Call {_cfg(db)['helpline']} or the hospital")
    hospital, when = N.words(b.hospital, 4), N.words(b.by, 3)
    if MONEY.search(f"{hospital} {when}"): raise HTTPException(422, "Blood is never bought or sold here. Take the words about money out")
    N.once_more(db, "bloodday", u.id, 2, "Two requests a day at most. Call the hospital or the helpline")
    i, now = M.nid("bl"), M.now_ms(); kv_put(db, R, i, {"by": u.id, "town": t, "group": b.group, "units": b.units, "hospital": hospital, "when": when, "phone": encrypt(b.phone.replace(" ", "")), "state": "waiting", "at": now, "until": now + 2 * N.DAY})
    db.commit()
    for c in _cfg(db)["checkers"]: N.tell(c, "A blood request waits for your call", f"{b.group}, {hospital}", "BloodHelp", {})
    return _rj(db, i, _req(db, i), u)

def _asked(db: Session, u: M.User, v: dict) -> bool:
    d = _donor(db, u.id); return bool(d) and v["state"] == "open" and v["until"] > M.now_ms() and N.same_town(u, v["town"]) and gives(d["group"], v["group"]) and N.meets(db, u, db.get(M.User, v["by"]))

@router.get("/blood")
def list_(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t = _blood(db, u); q = select(M.KV).where(M.KV.ns == R, M.KV.value["town"].as_string() == t, kv_ms("until") > M.now_ms() - N.DAY).order_by(kv_ms("at").desc()).limit(100)
    return {"items": [_rj(db, r.key, r.value, u) for r in db.scalars(q) if r.value["by"] == u.id or _asked(db, u, r.value)]}

@router.delete("/blood/{i}")
def end(i: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if _req(db, i)["by"] != u.id: raise HTTPException(404, "Request not found")
    _drop(db, i); db.commit(); return {"ok": True}

def _drop(db: Session, i: str) -> None:
    for r in N.many(db, Y, f"{i}:"): db.delete(r)
    if r := db.get(M.KV, (R, i)): db.delete(r)

def _say(db: Session, u: M.User, i: str, yes: bool) -> dict:
    _blood(db, u); v = _req(db, i)
    if not _asked(db, u, v): raise HTTPException(404, "Request not found")
    kv_put(db, Y, f"{i}:{u.id}", {"yes": yes, "at": M.now_ms()}); db.commit()
    if yes: N.tell(v["by"], f"{u.name} can give blood", "Open the request to see who said yes", "BloodHelp", {"id": i})
    return _rj(db, i, v, u)

@router.post("/blood/{i}/yes")
def say_yes(i: str, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)): return _say(db, u, i, True)
@router.post("/blood/{i}/no")
def say_no(i: str, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)): return _say(db, u, i, False)

# staff
READ, WRITE, MOD = perm("config.read"), perm("config.write"), perm("moderation")
class CfgIn(BaseModel): checkers: list[str] = Field(max_length=20); helpline: str = Field("104", pattern=r"^\d{3,11}$"); reason: str = Field(min_length=3, max_length=300)

@router.get("/admin/blood")
def admin_get(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    c = _cfg(db); return {"checkers": [N.person(db, i) for i in c["checkers"]], "helpline": c["helpline"], "open": _open(db)}

@router.put("/admin/blood")
def admin_put(b: CfgIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from .perms import STAFF_ROLES
    from .v2common import find_by_handle
    ids = []
    for h in b.checkers:
        o = db.get(M.User, h) or find_by_handle(db, h)
        if not o or o.role not in STAFF_ROLES or o.suspended: raise HTTPException(422, f"{h[:40]} is not a member of the staff")
        if o.id not in ids: ids.append(o.id)
    kv_put(db, *CFG, {"checkers": ids, "helpline": b.helpline}); audit(db, a.handle, "blood.checkers", f"{len(ids)} named: {b.reason}"[:300]); db.commit(); return admin_get(a, db)

def _checker(db: Session, a: M.User) -> None:
    if a.id not in _cfg(db)["checkers"]: raise HTTPException(403, "Only a named blood checker opens these")

@router.get("/admin/blood/requests")
def admin_list(a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    _checker(db, a); audit(db, a.handle, "blood.opened", "the requests that wait"); db.commit()
    return {"items": [{"id": r.key, **{k: r.value[k] for k in ("group", "units", "hospital", "when", "state", "at", "until")}, "note": r.value.get("note"), "phone": decrypt(r.value["phone"]), "by": N.person(db, r.value["by"])}
                      for r in db.scalars(select(M.KV).where(M.KV.ns == R, kv_ms("until") > M.now_ms()).order_by(kv_ms("at")).limit(200))]}

class DecideIn(BaseModel): ok: bool; note: str = Field(min_length=3, max_length=300)

@router.post("/admin/blood/requests/{i}")
def decide(i: str, b: DecideIn, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    _checker(db, a); r = kv_lock(db, R, i, {})
    if not r.value: db.rollback(); raise HTTPException(404, "Request not found")
    if r.value["state"] != "waiting": raise HTTPException(409, "Already decided")
    if r.value["by"] == a.id: raise HTTPException(403, "Somebody else checks your own request")
    v = r.value = {**r.value, "state": "open" if b.ok else "refused", "note": b.note, "checked": M.now_ms()}; audit(db, a.handle, "blood.checked", f"{i} {'yes' if b.ok else 'no'}: {b.note}"[:300]); told = []
    if b.ok:
        gap = N.count(db, a, "limits.bloodGapDays", 120, 56, 365)
        from datetime import date, timedelta
        soon = (date.fromisoformat(N.today()) - timedelta(days=gap)).isoformat()
        for x in N.rows(db, D, "town", v["town"], 5000):
            o, d = db.get(M.User, x.key), _donor(db, x.key)
            if _asked(db, o, v) and not (d["lastGiven"] and d["lastGiven"] > soon) and N.one_more(db, "bloodtold", o.id, 2): told.append(o.id)
            if len(told) >= 200: break
    db.commit(); N.tell(v["by"], "Your blood request is open" if b.ok else "Your blood request was not approved", b.note, "BloodHelp", {"id": i})
    for o in told: N.tell(o, f"{v['group']} blood is needed", f"{v['hospital']}, {v['when']}", "BloodHelp", {"id": i})
    return {"state": v["state"], "asked": len(told)}


def sweep(db: Session) -> int:
    """Old reports of a cut, and blood requests a day after their end, go."""
    now = M.now_ms(); n = 0
    for r in db.scalars(select(M.KV).where(M.KV.ns == C, kv_ms("at") < now - 3 * N.DAY).limit(200)): db.delete(r); n += 1
    for i in list(db.scalars(select(M.KV.key).where(M.KV.ns == R, kv_ms("until") < now - N.DAY).limit(100))): _drop(db, i); n += 1
    db.commit(); return n
