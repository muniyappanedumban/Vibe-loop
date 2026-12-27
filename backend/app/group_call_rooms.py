"""#298 group calls v2 (HGV2-18 part 2) on top of group_calls.py (mesh, ≤ 6, raise hand + in-call chat from #319):
lobby (host admits / removes), per-participant permissions (host turns someone's mic / camera / screen share off),
screen share only when the host allows it, and group calls above 6 people on the self-hosted SFU (LiveKit) — reusing
routes_live.room_token / remove_participant, no second signer. Mesh stays for 6 or fewer.

Switch: features.groupCallRooms (off by default). Off → group_calls.py behaves exactly as before.
State per call in kv ns "gcall_room" (no migration):
  {lobby: bool, admitted: [uid], waiting: [uid], removed: [uid], perms: {uid: {mic, cam, screen}}}
Host = whoever started the call, plus the group's owner/admins (routes_groups.role).

  PUT  /calls/group/{cid}/lobby {on}             host: turn the lobby on/off
  POST /calls/group/{cid}/admit/{uid}            host: let a waiting person in
  POST /calls/group/{cid}/remove/{uid}           host: remove someone (kicked now; can't re-join this call)
  PUT  /calls/group/{cid}/perms/{uid} {mic?, cam?, screen?}   host: what they may send (screen is off unless allowed)
  GET  /calls/group/{cid}/room                   mode (mesh|sfu), my permissions, waiting list (host)
  POST /calls/group/{cid}/token                  SFU only: a media-server token whose canPublishSources follow my permissions
"""
import copy
from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .models import now_ms
from .models_group_calls import GroupCall
from .security import current_user

router = APIRouter()
NS = "gcall_room"
MESH_MAX, SFU_MAX = 6, 25


def enabled(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, "groupCallRooms")


def sfu_ready(db: Session) -> bool:
    from .routes_integrations import get_config
    cfg = get_config(db, "livekit") or {}
    return bool(cfg.get("url") and cfg.get("apiKey") and cfg.get("apiSecret"))


def max_for(db: Session, u: M.User, mesh_max: int) -> int:
    """group_calls._max hook: with rooms on and the media server set up, calls may grow past 6 (on the SFU)."""
    if not enabled(db, u) or not sfu_ready(db): return mesh_max
    from .config_resolver import resolve
    try: return max(mesh_max, min(SFU_MAX, int((resolve(db, u).get("limits") or {}).get("groupCallSfuMax", SFU_MAX))))
    except (TypeError, ValueError): return SFU_MAX


def state(db: Session, cid: str) -> dict:
    r = db.get(M.KV, (NS, cid)); d = copy.deepcopy(r.value) if r else {}
    for k, v in {"lobby": False, "locked": False, "admitted": [], "waiting": [], "removed": [], "perms": {}}.items(): d.setdefault(k, v)
    return d
def save(db: Session, cid: str, d: dict): db.merge(M.KV(ns=NS, key=cid, value=d))


def is_host(db: Session, c: GroupCall, uid: str) -> bool:
    if uid == c.started_by: return True
    conv = db.get(M.Conv, c.conv_id)
    if not conv: return False
    from .routes_groups import role
    return role(conv, uid) in ("owner", "admin")


def perms(d: dict, uid: str) -> dict:
    from .group_stage import stage_perms      # R164: on a stage only speakers send
    return stage_perms(d, uid, {"mic": True, "cam": True, "screen": False, **(d["perms"].get(uid) or {})})


def gate_join(db: Session, c: GroupCall, u: M.User) -> dict | None:
    """group_calls join hook. None = go ahead; otherwise the frame to send back instead of joining."""
    if not enabled(db, u): return None
    d = state(db, c.id)
    if u.id in d["removed"]: return {"type": "error", "code": "removed", "message": "The host removed you from this call", "for": "call.group.join", "ref": "call.group.join"}
    if d["locked"] and not is_host(db, c, u.id) and u.id not in d["admitted"] and not any(p["id"] == u.id and not p.get("leftAt") for p in c.participants or []):
        return {"type": "error", "code": "locked", "message": "This call is locked. Ask the host to open it.", "for": "call.group.join", "ref": "call.group.join"}
    if d["lobby"] and not is_host(db, c, u.id) and u.id not in d["admitted"]:
        if u.id not in d["waiting"]:
            d["waiting"] = (d["waiting"] + [u.id])[-100:]; save(db, c.id, d); db.commit()
            from .realtime import publish
            from .v2common import user_json
            hosts = [p["id"] for p in (c.participants or []) if not p.get("leftAt") and is_host(db, c, p["id"])]
            from .v2common import blocked_with
            no = blocked_with(db, u.id, hosts); publish([h for h in hosts if h not in no], {"type": "call.group.waiting", "callId": c.id, "user": user_json(u)})
        return {"type": "call.group.lobby", "callId": c.id, "status": "waiting"}
    return None


def mode(c: GroupCall, live_count: int, db: Session) -> str:
    """mesh for 6 or fewer. Once a call passes 6 (and the media server is set up) it moves to the SFU and stays there
    for the rest of the call, so people aren't bounced between the two as others come and go."""
    if state(db, c.id).get("sfu"): return "sfu"
    return "sfu" if live_count > MESH_MAX and sfu_ready(db) else "mesh"


def after_join(db: Session, c: GroupCall, u: M.User, live_ids: list[str]):
    """group_calls join hook (after the person is added): the 7th person moves everyone to the SFU (call.group.mode)."""
    if not enabled(db, u): return
    d = state(db, c.id)
    if d.get("sfu") or len(live_ids) <= MESH_MAX or not sfu_ready(db): return
    d["sfu"] = True; save(db, c.id, d); db.commit()
    _tell(live_ids, {"type": "call.group.mode", "callId": c.id, "mode": "sfu"})


def _call(db: Session, cid: str, u: M.User, host: bool = False) -> GroupCall:
    if not enabled(db, u): raise HTTPException(403, "Group call rooms are switched off")
    c = db.get(GroupCall, cid)
    conv = db.get(M.Conv, c.conv_id) if c else None
    if not c or not conv or u.id not in (conv.members or []): raise HTTPException(404, "Call not found")
    if c.ended_at is not None: raise HTTPException(409, "This call has ended")
    if host and not is_host(db, c, u.id): raise HTTPException(403, "Only the host can do that")
    return c


def _room(c: GroupCall) -> str: return f"gcall_{c.id}"


def _tell(uids: list[str], evt: dict):
    from .realtime import publish
    publish(uids, evt)


@router.get("/calls/group/{cid}/room")
def room(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .group_calls import _live
    c = _call(db, cid, u); d = state(db, cid); live = _live(c); host = is_host(db, c, u.id)
    return {"callId": c.id, "mode": mode(c, len(live), db), "host": host, "lobby": d["lobby"], "locked": d["locked"], "myPerms": perms(d, u.id),
            **({"waiting": d["waiting"], "perms": {p["id"]: perms(d, p["id"]) for p in live}} if host else {})}


@router.put("/calls/group/{cid}/lobby")
def lobby(cid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _call(db, cid, u, host=True); d = state(db, cid); d["lobby"] = bool(b.get("on"))
    if d["lobby"]:  # people already in the call stay in
        from .group_calls import _live
        d["admitted"] = sorted(set(d["admitted"]) | {p["id"] for p in _live(c)})
    save(db, cid, d); db.commit(); return room(cid, u, db)


@router.put("/calls/group/{cid}/lock")
def lock(cid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """callAddPeople: nobody else comes in until the host unlocks it. Whoever is in the call stays, also after a lost connection."""
    from .call_parts import on
    _call(db, cid, u, host=True)
    if not on(db, u, "callAddPeople"): raise HTTPException(404, "Not found")
    d = state(db, cid); d["locked"] = b.get("on") is True; save(db, cid, d); db.commit(); return room(cid, u, db)


@router.post("/calls/group/{cid}/mute-all")
def mute_all(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """callAddPeople: everyone else's microphone goes off once; each person can turn their own on again."""
    from .call_parts import on
    from .group_calls import _live
    c = _call(db, cid, u, host=True)
    if not on(db, u, "callAddPeople"): raise HTTPException(404, "Not found")
    ids = [p["id"] for p in _live(c) if p["id"] != u.id]; db.commit(); _tell(ids, {"type": "call.group.mute", "callId": c.id}); return {"ok": True, "people": len(ids)}


@router.post("/calls/group/{cid}/admit/{uid}")
def admit(cid: str, uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _call(db, cid, u, host=True); d = state(db, cid)
    if uid not in d["waiting"]: raise HTTPException(404, "They aren't waiting")
    d["waiting"] = [w for w in d["waiting"] if w != uid]; d["admitted"] = sorted(set(d["admitted"]) | {uid}); d["removed"] = [r for r in d["removed"] if r != uid]
    save(db, cid, d); db.commit(); _tell([uid], {"type": "call.group.admitted", "callId": c.id}); return room(cid, u, db)


@router.post("/calls/group/{cid}/remove/{uid}")
def remove(cid: str, uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .group_calls import _set, _live
    c = _call(db, cid, u, host=True)
    if uid == u.id: raise HTTPException(400, "Leave the call instead")
    if uid == c.started_by and u.id != c.started_by: raise HTTPException(403, "You can't remove the person who started the call")
    d = state(db, cid); d["removed"] = sorted(set(d["removed"]) | {uid}); d["waiting"] = [w for w in d["waiting"] if w != uid]
    d["admitted"] = [a for a in d["admitted"] if a != uid]; save(db, cid, d)
    ids = [p["id"] for p in _live(c)]
    _set(c, uid, leftAt=now_ms()); db.commit()
    if sfu_ready(db):
        from .routes_live import drop_person
        drop_person(db, _room(c), uid)  # drop them from the media server at once
    _tell([uid], {"type": "call.group.removed", "callId": c.id})
    _tell([i for i in ids if i != uid], {"type": "call.group.left", "callId": c.id, "userId": uid})
    return room(cid, u, db)


@router.put("/calls/group/{cid}/perms/{uid}")
def set_perms(cid: str, uid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _call(db, cid, u, host=True); d = state(db, cid)
    if uid == c.started_by and u.id != c.started_by: raise HTTPException(403, "You can't change the starter's permissions")
    cur = perms(d, uid)
    for k in ("mic", "cam", "screen"):
        if k in b: cur[k] = bool(b[k])
    d["perms"][uid] = cur; save(db, cid, d); db.commit()
    _tell([uid], {"type": "call.group.perms", "callId": c.id, "perms": cur})  # the app turns the track off at once
    if sfu_ready(db) and (not cur["mic"] or not cur["cam"] or not cur["screen"]):
        from .routes_live import drop_person
        drop_person(db, _room(c), uid)  # SFU: re-join with a token that only allows what's still permitted
    return room(cid, u, db)


SOURCES = {"mic": ["microphone"], "cam": ["camera"], "screen": ["screen_share", "screen_share_audio"]}


@router.post("/calls/group/{cid}/token")
def token(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .group_calls import _live
    c = _call(db, cid, u); d = state(db, cid)
    if u.id not in [p["id"] for p in _live(c)]: raise HTTPException(403, "Join the call first")
    if u.id in d["removed"]: raise HTTPException(403, "The host removed you from this call")
    if d["lobby"] and not is_host(db, c, u.id) and u.id not in d["admitted"]: raise HTTPException(403, "Wait for the host to let you in")
    if not sfu_ready(db): raise HTTPException(503, "Calls with this many people aren't available yet")
    from .routes_live import room_token, _server
    cfg = _server(db); p = perms(d, u.id)
    src = [s for k, v in SOURCES.items() if p[k] for s in v]
    if c.media == "audio": src = [s for s in src if s != "camera"]
    from .routes_live import media_url
    return {"url": media_url(db, cfg, _room(c)), "room": _room(c), "token": room_token(cfg, _room(c), u.id, u.name, True, sources=src), "sources": src}
