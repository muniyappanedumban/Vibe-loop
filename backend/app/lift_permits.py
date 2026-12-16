"""The state's permission for paid lifts (owner 16 Dec, LIFT_PLAN.md rule 6). One paper per state and vehicle: bike, auto, car.

    paid_ok(db, "TN", "bike")      THE question before a paid lift is switched on, offered, searched or booked. False until the paper is in, has not ended, and a person checked it.
    need_paid(db, "TN", "bike")    the same as an answer 409 in plain words
The server asks here, so no desk and no settings page can go round it. Own-way drop (sharing the cost) and parcels are not paid lifts and don't ask.
Papers are given and checked in "Before we go live" (shop_opening, line live_lift). Nothing is filled in by us. Whoever gave a paper doesn't check it, unless it is the owner."""
from fastapi import HTTPException
from sqlalchemy.orm import Session
from . import models as M, shop_admin as SA, shop_opening as SO
from .kvutil import kv_lock

NS, KEY = "shop", "liftpermits"; KINDS = {"bike": "Bike", "auto": "Auto", "car": "Car"}
FIELDS = [SO._f("who", "Who gave the permission"), SO._f("day", "Day", "date"), SO._f("ref", "Number of the paper"), SO._f("ends", "Ends on", "date"), SO._f("paper", "The paper", "paper", note="A photo or scan. Only staff open it.")]

def _all(db: Session) -> dict[str, dict]:
    r = db.get(M.KV, (NS, KEY), populate_existing=True); return dict(r.value) if r and isinstance(r.value, dict) else {}
def _state(p: dict | None) -> str:
    if not p: return "Not given"
    return "Ended" if p["values"]["ends"] < SO._today() else "Checked" if p.get("checked") else "Given"
def paid_ok(db: Session, state: str | None, kind: str) -> bool: return bool(state) and kind in KINDS and _state(_all(db).get(f"{state}:{kind}")) == "Checked"
def need_paid(db: Session, state: str | None, kind: str) -> None:
    if not paid_ok(db, state, kind): raise HTTPException(409, f"Paid lifts by {KINDS.get(kind, kind).lower()} need the state's permission first. See Before we go live")

def _name(db: Session, k: str) -> str: s, _, v = k.partition(":"); return f"{(SA._names(db, s) or {}).get('name', s)}, {KINDS.get(v, v).lower()}"
def line(db: Session) -> tuple[bool, str]:
    st = [_state(p) for p in _all(db).values()]; n = st.count("Checked"); return n > 0, f"{n} of {len(st)} papers checked" if st else ""
def one(db: Session) -> dict:
    """What the line shows besides its name."""
    from .routes_media import signed_attachment
    ps = _all(db); pick = [[k, _name(db, k)] for k in sorted(ps)]; left = [x for x in pick if _state(ps[x[0]]) == "Given"]
    return {"facts": [["Without a checked paper", "", "A paid lift can't be switched on there"], ["Own-way drop and parcels", "", "Don't need this paper"]], "pictures": [signed_attachment({"url": ps[k]["values"]["paper"]})["url"] for k, _ in pick],
            "table": {"head": ["State and vehicle", "State of it", "Given by", "Number", "Ends on", "Written by", "Checked by"], "rows": [[n, _state(p := ps[k]), p["values"]["who"], p["values"]["ref"], p["values"]["ends"], p["by"], (p.get("checked") or {}).get("by") or ""] for k, n in pick]},
            "actions": [{"key": "permit", "name": "Add a paper", "fields": [SO._f("state", "State", note="Two letters, like TN"), SO._f("kind", "Vehicle", "choice", choices=[[k, n] for k, n in KINDS.items()]), *FIELDS]},
                        *([{"key": "permit_ok", "name": "I checked a paper", "fields": [SO._f("at", "Which one", "choice", choices=left)]}] if left else []),
                        *([{"key": "permit_off", "name": "Not true any more", "danger": True, "fields": [SO._f("at", "Which one", "choice", choices=pick)]}] if pick else [])]}
def act(db: Session, a: M.User, action: str, v: dict) -> dict:
    r = kv_lock(db, NS, KEY); ps = _all(db)
    if action == "permit":
        s, kind = str(v.pop("state", "") or "").strip().upper(), v.pop("kind", None)
        if len(s) != 2 or not SA._names(db, s) or kind not in KINDS: raise HTTPException(422, "Choose a state, like TN, and a vehicle")
        k = f"{s}:{kind}"; r.value = {**ps, k: {"values": SO._clean(db, a, FIELDS, v, (ps.get(k) or {}).get("values") or {}), "by": a.handle, "at": M.now_ms()}}; return {"said": "Saved. Now a person checks it"}
    k = str(v.get("at") or "")
    if k not in ps: raise HTTPException(404, "We can't find that paper")
    if action == "permit_off": r.value = {x: y for x, y in ps.items() if x != k}; return {"said": "Taken away. Paid lifts stop there"}
    if _state(ps[k]) != "Given": raise HTTPException(409, "This paper can't be checked: it has ended, or it is checked already")
    if ps[k]["by"] == a.handle and a.role != "owner": raise HTTPException(409, "Someone else checks what you filled in")
    r.value = {**ps, k: {**ps[k], "checked": {"by": a.handle, "at": M.now_ms()}}}; return {"said": "Checked"}
