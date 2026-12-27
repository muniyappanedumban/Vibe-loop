"""R164 always-on voice rooms and the stage, on the existing group calls (group_calls.py mesh, group_call_rooms.py lobby / SFU). Tab vibeloop9.
Switches features.voiceRooms and features.groupStage, both OFF. No migration: the room flag is in Conv.state._g, the stage in the call's
gcall_room kv (group_call_rooms.state).

Voice room: a group's owner or admins mark the group's audio call as a standing room. Starting it rings nobody and sends no push, and it
  does not end when the last person leaves, so people drop in and out like a room. Turning the room off lets the call end normally.
Stage: on a group call, the host turns the stage on. Then only speakers (the host and up to MAX_SPEAKERS people the host invites) may send
  sound, video or screen; everyone else listens (their SFU token can publish nothing). Listeners ask with the existing raised hand."""
from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy.orm import Session
from .config_resolver import BASE, resolve
from .db import get_db
from .feature_registry import META
from . import models as M
from .security import current_user

BASE["features"].setdefault("voiceRooms", False); META["voiceRooms"] = ("hush", "vibeloop9", "normal", [])
BASE["features"].setdefault("groupStage", False); META["groupStage"] = ("hush", "vibeloop9", "normal", [])
router = APIRouter()
MAX_SPEAKERS = 10


def _on(db: Session, u: M.User | None, key: str) -> bool:
    if u is None: return resolve(db, None)["features"].get(key) is True
    from .realtime import feature
    return feature(db, u, key)


def standing(db: Session, conv: M.Conv | None) -> bool:
    """group_calls hook: is this group's call a standing voice room (no ringing, doesn't end when empty)?"""
    return bool(conv and conv.group and (((conv.state or {}).get("_g") or {}).get("voiceRoom")) and _on(db, None, "voiceRooms"))


def stage_perms(d: dict, uid: str, p: dict) -> dict:
    """group_call_rooms.perms hook: on a stage only speakers send anything."""
    st = d.get("stage") or {}
    if st.get("on") and uid not in (st.get("speakers") or []): return {"mic": False, "cam": False, "screen": False}
    return p


def faces(db: Session, call, viewer: str, most: int = 8) -> dict:
    """Who is in the talk room now, for somebody of its group: names and the photos they show, never anybody blocked by either side (they are not counted either)."""
    if call is None: return {"n": 0, "people": []}
    from .group_calls import _state
    ps = _state(db, call, viewer)["participants"]
    return {"n": len(ps), "people": [{k: p.get(k) for k in ("id", "name", "hue", "avatar", "host")} for p in ps[:most]]}


@router.put("/conv/{cid}/voice-room")
def put_room(cid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u, "voiceRooms"): raise HTTPException(403, "Voice rooms are turned off")
    from .routes_groups import group, need_admin, save, changed
    c = group(db, cid, u); need_admin(c, u); on = bool(b.get("on"))
    g = dict((c.state or {}).get("_g") or {}); g["voiceRoom"] = on; save(c, g)
    changed(db, c, u, f"{u.name} {'opened' if on else 'closed'} the group's voice room"); return {"voiceRoom": on}


@router.get("/conv/{cid}/voice-room")
def get_room(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_groups import group
    from .group_calls import active_for, blocked_with, _live
    c = group(db, cid, u); call = active_for(db, c.id) if standing(db, c) else None
    ids = [p["id"] for p in _live(call)] if call else []; no = blocked_with(db, u.id, ids) if ids else set()
    return {"voiceRoom": standing(db, c), "callId": call.id if call else None, "inRoom": [i for i in ids if i not in no], "people": faces(db, call, u.id)["people"]}


def _host_call(db: Session, cid: str, u: M.User):
    if not _on(db, u, "groupStage"): raise HTTPException(403, "The stage is turned off")
    from .group_call_rooms import _call
    return _call(db, cid, u, host=True)


@router.put("/calls/group/{cid}/stage")
def put_stage(cid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """{"on": bool, "speakers": [uid]}: host only. The host is always a speaker."""
    from .group_call_rooms import state, save, _tell
    from .group_calls import _live
    c = _host_call(db, cid, u); d = state(db, cid); conv = db.get(M.Conv, c.conv_id)
    sp = b.get("speakers", (d.get("stage") or {}).get("speakers") or [])
    if not isinstance(sp, list) or any(x not in (conv.members or []) for x in sp): raise HTTPException(400, "Speakers must be members of the group")
    sp = list(dict.fromkeys([u.id, *sp]))
    most = MAX_SPEAKERS
    if _on(db, u, "audioRoomPlus") and c.media == "audio":      # the audio room of the social engines page: two to six people on the stage
        from .engine_friends import number
        most = min(6, max(2, number(db, u, "roomStage", 4)))
    if len(sp) > most: raise HTTPException(400, f"Up to {most} speakers")
    d["stage"] = {"on": bool(b.get("on", True)), "speakers": sp}; save(db, cid, d); db.commit()
    _tell([p["id"] for p in _live(c)], {"type": "call.group.stage", "callId": cid, **d["stage"]})
    return d["stage"]


@router.get("/calls/group/{cid}/stage")
def get_stage(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .group_call_rooms import _call, state
    _call(db, cid, u); st = state(db, cid).get("stage") or {"on": False, "speakers": []}
    return {**st, "speaking": not st.get("on") or u.id in st.get("speakers", [])}
