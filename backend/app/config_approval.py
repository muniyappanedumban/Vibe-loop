"""Settings changes wait for a second person (R67 "change approval"; KV money/makerchecker.appSettings, OFF).

While it is ON, saving, publishing, rolling back or deleting a settings layer makes an approval request (makerchecker) instead. Only the DIFFERENCES are kept: who approves sees exactly
them, other people's changes in the meantime stay, and if one of the same values was changed meanwhile nothing is saved. Who may change what (settings_guard) is asked of the person who
asks, and again when it is approved; the second person needs config.write, or finance.write when money switches or fees change. Feature schedules wait too: they decide over the layers.
Never waiting: one person's own settings ("user:" layers), and holds, modes and rollouts, which can only take away from what the settings allow (an emergency stop is instant).
  GET /admin/config-approvals      ON or OFF, what waits, and whether I may decide it. Decide: POST /admin/approvals/requests/{id}/approve | reject | cancel"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import makerchecker as MC, models as M
from .db import get_db
from .perms import perm

router = APIRouter(tags=["config"])
TARGET = "config.layer"
ZONES, SIZES = "zones", "slabs"      # the list of zones and the sizes of creators (routes_config.py): the same second person, once settings changes wait
PLANNED = "planned-work"      # planned_work.py, kept the same way as the schedules
SCHEDULES = "schedules"      # not a layer: the list of feature schedules, by key, with its order (the order decides between two)


def diff(a, b, path: tuple = ()) -> list[dict]:
    """One row per value that differs. A key that isn't there has no "old" (or "new")."""
    if not (isinstance(a, dict) and isinstance(b, dict)):
        return [] if a == b and type(a) is type(b) else [{"path": list(path), **({} if a is None and not path else {"old": a}), **({} if b is None and not path else {"new": b})}]
    out = []
    for k in sorted({*a, *b}):
        if k not in b: out.append({"path": [*path, k], "old": a[k]})
        elif k not in a: out.append({"path": [*path, k], "new": b[k]})
        else: out += diff(a[k], b[k], (*path, k))
    return out


def apply(now, changes: list[dict]):
    """`now` with the changes. 409 if one of these values isn't what it was when the change was asked for."""
    import copy
    top = {"layer": copy.deepcopy(now)} if now is not None else {}
    for c in changes:
        *way, last = ["layer", *c["path"]]; at = top
        for k in way: at = at.get(k) if isinstance(at, dict) else None
        if not isinstance(at, dict) or ("old" in c) != (last in at) or ("old" in c and at[last] != c["old"]):
            raise HTTPException(409, f"{'.'.join(c['path']) or 'These settings'} changed after this was asked for. Nothing was saved: make the change again")
        if "new" in c: at[last] = c["new"]
        else: del at[last]
    return top.get("layer")


def zones_of(z: dict) -> dict: return {"order": list(z), "items": z}
def by_key(items: list) -> dict: return {"order": [s["key"] for s in items], "items": {s["key"]: s for s in items}}


def gate(db: Session, a: M.User, layer: str, before, after, why: str = ""):
    """Call after settings_guard.check, before anything is written. None = go ahead, otherwise the 202 answer."""
    if not MC.needed(db, "settings"): return None
    changes = diff(before, after)
    if not changes: return None
    from . import settings_guard as SG
    base = layer == "base"
    if layer in (ZONES, SIZES): money = any(w in str(k).lower() for c in changes for k in c["path"] for w in ("fee", "price", "commission", "share"))
    elif layer in (SCHEDULES, PLANNED): money = any((s.get("feature") or s.get("what")) in SG.money_switches() for side in (before, after) for k, s in side["items"].items() if before["items"].get(k) != after["items"].get(k))
    else: money = bool(SG._changed(before, after, "fees", base) or any(k.split(".")[-1] in SG.money_switches() for k in SG._changed(before, after, "features", base)))
    names = ", ".join(".".join(c["path"]) or "everything" for c in changes[:4]) + (f" and {len(changes) - 4} more" if len(changes) > 4 else "")
    return MC.gate(db, a, "settings", TARGET, {"layer": layer, "changes": changes, "by": a.id, "money": money, "why": why}, 0, f"{'Feature schedules' if layer == SCHEDULES else 'Planned maintenance' if layer == PLANNED else 'Zones' if layer == ZONES else 'Creator sizes' if layer == SIZES else f'Settings {layer}'}: {names}" + (f" ({why})" if why else ""), always=True)


@MC.register(TARGET)
def _run(db: Session, p: dict, approver: M.User) -> dict:
    from . import routes_config as C, settings_guard as SG
    from .perms import user_perms
    u = db.get(M.User, p["by"])
    if not u or u.suspended or (u.role != "owner" and "config.write" not in user_perms(db, u)): raise HTTPException(403, "Whoever asked for this can't change settings any more")
    SG.hold_settings(db)
    if p["layer"] == ZONES:
        from .kvutil import kv_lock
        kv_lock(db, "appcfg", "zones", {}); x = apply(zones_of(C.R.zones(db)), p["changes"]); z = {k: x["items"][k] for k in x["order"] if k in x["items"]}
        C.check_zones(z); C.keep_zones(db, u, z); db.commit(); return {"ok": True, "zones": len(z)}
    if p["layer"] == SIZES: x = apply(by_key(C.R.slabs(db)), p["changes"]); return {"ok": True, "sizes": len(C.keep_slabs(db, u, [x["items"][k] for k in x["order"] if k in x["items"]]))}
    if p["layer"] == PLANNED:
        from . import planned_work as PW
        x = apply(by_key(PW.items(db)), p["changes"]); return {"ok": True, "rows": len(PW.save(db, u, [x["items"][k] for k in x["order"] if k in x["items"]]))}
    if p["layer"] == SCHEDULES:
        from . import feature_schedule as FS
        x = apply(by_key(FS.items(db)), p["changes"]); return {"ok": True, "schedules": len(FS.save(db, u, [x["items"][k] for k in x["order"] if k in x["items"]]))}
    r = db.get(M.KV, ("config", p["layer"]), populate_existing=True); new = apply(r.value if r else None, p["changes"])
    SG.check(db, u, p["layer"], r.value if r else None, new)      # they may have lost a permission since, or the settings below changed
    if new is None: return C.remove_layer(db, approver, p["layer"])
    d = db.get(M.KV, ("config_draft", p["layer"]))
    if d and (d.value or {}).get("override") == new: db.delete(d)      # it was this draft
    return C.save_layer(db, approver, p["layer"], new, asked_by=u.id)


@router.get("/admin/config-approvals")
def waiting(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    from .perms import user_perms
    MC.expire_old(db); db.commit(); R = MC.ApprovalRequest
    mine = user_perms(db, a); rows = db.scalars(select(R).where(R.target == TARGET).order_by((R.status == "pending").desc(), R.at.desc()).limit(50))
    return {"on": MC.settings(db)["appSettings"],
            "items": [{"id": r.id, "status": r.status, "layer": r.payload["layer"], "why": r.payload.get("why") or "", "total": len(r.payload["changes"]), "changes": r.payload["changes"][:100],
                       "requestedBy": r.requested_handle, "decidedBy": r.decided_by, "note": r.note, "error": str((r.result or {}).get("error") or "")[:300], "at": r.at,
                       "mine": r.requested_by == a.id, "mayDecide": r.requested_by != a.id and (a.role == "owner" or MC.approver_perm(r) in mine)} for r in rows]}
