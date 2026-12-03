"""Who may change the money switches through the general settings, and nobody overwriting somebody else's save (vibeloop1, 3 Dec 2026).

An admin page sends back the whole settings layer it loaded. An old page so undid other people's changes, also turning money ON again, and staff with
only the "config" permission could switch money on. Every route that writes a layer, schedules a switch or lifts a stop asks here first.
  hold(db)                     one save at a time: take it before reading what will be changed (kept until the commit)
  tag(value)                   short hash of a layer's content; a page sends back the one it loaded (?was=), "none" when there was no layer
  check(db, a, before, after, was)   409 settings_changed · 403 money_switch"""
import hashlib, json
from fastapi import HTTPException
from sqlalchemy.orm import Session
from . import models as M


def money_switches() -> tuple:
    from .routes_money import FLAGS
    return tuple(FLAGS)

def hold(db: Session) -> None:
    from .kvutil import kv_lock
    kv_lock(db, "config_lock", "layers"); db.flush(); db.expire_all()      # what was read before the wait may be old by now

def tag(value) -> str: return "none" if value is None else hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()[:16]

def may_money(db: Session, a: M.User) -> bool:
    from .perms import user_perms
    return a.role == "owner" or "finance.write" in user_perms(db, a)

def refuse(switches: list[str]) -> None:
    raise HTTPException(403, {"code": "money_switch", "switches": switches, "message": f"Only finance staff can change: {', '.join(switches)}. Use Money settings. Nothing was saved."})

def money_key(db: Session, a: M.User, key: str) -> None:
    """A route about ONE feature that could let a money switch come on (a schedule, a lifted hold or mode, a rollout)."""
    if key.split(".")[-1] in money_switches() and not may_money(db, a): refuse([key])

def _money(layer) -> dict:
    """What a layer says about money. A key left out says nothing: that differs from saying on or off."""
    layer = layer if isinstance(layer, dict) else {}; f = layer.get("features"); f = f if isinstance(f, dict) else {}
    return {**{k: v for k, v in f.items() if k.split(".")[-1] in money_switches()}, **({"fees": layer["fees"]} if layer.get("fees") else {})}

def check(db: Session, a: M.User, before, after, was: str | None = None) -> None:
    if was is not None and was != tag(before):
        from .config_resolver import version
        raise HTTPException(409, {"code": "settings_changed", "tag": tag(before), "version": version(db), "message": "Somebody changed these settings after you opened them. Nothing was saved: load them again."})
    b, c = _money(before), _money(after); changed = sorted(k for k in {*b, *c} if b.get(k, "unset") != c.get(k, "unset"))
    if changed and not may_money(db, a): refuse(changed)
