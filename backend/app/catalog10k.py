"""CAT10K: the 10,000-entry feature catalogue (100 modules x 10 areas x 10 patterns) as ONE server-side switch tree.

Switch levels (most general first): "*" (entire catalogue) -> "M001" (module) -> "M001.A03" (section) -> "00023" (single item).
Each switch is stored per app: "global" | "hush" | "glow". An entry is ON for an app only when no level above it is OFF for
that app or for "global" — so the emergency kill ("*", global) wins over everything. State lives in kv ns "catalog10k".

This is the only on/off source for catalogue entries; it reuses the config cache/version (routes_config.bump) and the
/app-config payload (key "catalog"), and backend routes guard with require_on(item, app). No parallel flag system."""
from functools import lru_cache
from pathlib import Path
from fastapi import HTTPException
from sqlalchemy.orm import Session
from . import models as M

APPS = ("global", "hush", "glow")
PATTERNS = ("quick toggle", "user preference", "per-chat override", "per-contact override", "per-group override",
            "preview before apply", "scheduled activation", "one-tap reset", "usage insight", "admin policy control")
NS, KEY = "catalog10k", "state"

@lru_cache(maxsize=1)
def modules() -> list[dict]:
    out = []
    for i, line in enumerate((Path(__file__).parent / "data" / "catalog10k.txt").read_text().strip().splitlines(), 1):
        name, areas = line.split("|")
        out.append({"key": f"M{i:03d}", "name": name, "areas": [{"key": f"M{i:03d}.A{j:02d}", "name": a} for j, a in enumerate(areas.split(";"), 1)]})
    assert len(out) == 100 and all(len(m["areas"]) == 10 for m in out)
    return out

def item_id(m: int, a: int, p: int) -> str: return f"{(m - 1) * 100 + (a - 1) * 10 + p:05d}"
def parse_item(iid: str) -> tuple[int, int, int]:
    if len(iid) != 5 or not iid.isdigit() or not 1 <= int(iid) <= 10000: raise HTTPException(400, "item must be 00001-10000")
    n = int(iid) - 1; return n // 100 + 1, n % 100 // 10 + 1, n % 10 + 1
def chain(iid: str) -> list[str]:
    m, a, _ = parse_item(iid); return ["*", f"M{m:03d}", f"M{m:03d}.A{a:02d}", iid]
def item(iid: str) -> dict:
    m, a, p = parse_item(iid); mod = modules()[m - 1]; area = mod["areas"][a - 1]
    return {"id": iid, "module": mod["key"], "moduleName": mod["name"], "section": area["key"], "sectionName": area["name"],
            "pattern": PATTERNS[p - 1], "title": f"{area['name']} — {PATTERNS[p - 1]}"}

def valid_key(k: str) -> bool:
    if k == "*": return True
    if len(k) == 4 and k[0] == "M" and k[1:].isdigit(): return 1 <= int(k[1:]) <= 100
    if len(k) == 8 and k[:1] == "M" and k[4:6] == ".A" and k[1:4].isdigit() and k[6:].isdigit(): return 1 <= int(k[1:4]) <= 100 and 1 <= int(k[6:]) <= 10
    try: parse_item(k); return True
    except HTTPException: return False

def state(db: Session) -> dict:
    r = db.get(M.KV, (NS, KEY)); return dict(r.value) if r and isinstance(r.value, dict) else {}
def save(db: Session, st: dict):
    db.merge(M.KV(ns=NS, key=KEY, value={k: v for k, v in st.items() if v}))

def switch_on(st: dict, key: str, app: str) -> bool:
    s = st.get(key) or {}; return s.get("global", True) is not False and s.get(app, True) is not False

def enabled(st: dict, iid: str, app: str) -> bool:
    if app not in ("hush", "glow"): raise HTTPException(400, "app must be hush or glow")
    return all(switch_on(st, k, app) for k in chain(iid))

def off(iid: str) -> HTTPException:
    """What people read when an entry is switched off: no number of ours in it (a phone said "Feature 03501 is turned off", 26 Dec). The number is in the header."""
    return HTTPException(403, "This part is turned off right now.", headers={"X-Catalogue-Entry": iid})

def require_on(db: Session, iid: str, app: str):
    """Route guard: 403 when the entry (or its section/module/catalogue) is switched off for this app."""
    if not enabled(state(db), iid, app): raise off(iid)

def public(db: Session) -> dict:
    """/app-config payload: only the OFF switches per app (compact). Clients turn an entry off if any of its chain keys is listed."""
    st = state(db); out = {"hush": [], "glow": []}
    for k, s in st.items():
        for app in ("hush", "glow"):
            if s.get("global") is False or s.get(app) is False: out[app].append(k)
    return {"off": {a: sorted(v) for a, v in out.items()}, "levels": ["*", "module", "section", "item"]}

def set_switch(st: dict, key: str, app: str, on: bool | None):
    """on=None clears the switch back to inherit."""
    if not valid_key(key): raise HTTPException(400, f"Unknown catalogue key {key}")
    if app not in APPS: raise HTTPException(400, "app must be global, hush or glow")
    s = dict(st.get(key) or {})
    if on is None or on is True: s.pop(app, None)  # default is ON; storing only OFFs keeps the state small
    else: s[app] = False
    st[key] = s

# Owner decision 33 (12 Dec): the "Admin billing" (M068) and "Admin content" (M069) areas are switches over pages that already
# exist; each area names the admin page that does the work, so the catalogue opens it instead of a second copy.
AREA_PAGE = {
    "M068.A01": "plans", "M068.A02": "subsdesk", "M068.A03": "subsdesk", "M068.A04": "noticewords", "M068.A05": "taxdesk",
    "M068.A06": "refunds", "M068.A07": "paymethods", "M068.A08": "audit", "M068.A09": "countries", "M068.A10": "supportdesk",
    "M069.A01": "safetyrules", "M069.A02": "safetyrules", "M069.A03": "wordrules", "M069.A04": "abuse", "M069.A05": "uploads",
    "M069.A06": "uploads", "M069.A07": "limits", "M069.A08": "appeals", "M069.A09": "compliance", "M069.A10": "audit",
}

def summary(db: Session) -> dict:
    st = state(db); mods = []
    for m in modules():
        secs = [{"key": a["key"], "name": a["name"], "switch": st.get(a["key"], {}), "page": AREA_PAGE.get(a["key"]),
                 "itemsOff": {app: sum(not enabled(st, item_id(int(m["key"][1:]), j, p), app) for p in range(1, 11)) for app in ("hush", "glow")}}
                for j, a in enumerate(m["areas"], 1)]
        mods.append({"key": m["key"], "name": m["name"], "switch": st.get(m["key"], {}), "sections": secs,
                     "itemsOff": {app: sum(s["itemsOff"][app] for s in secs) for app in ("hush", "glow")}})
    return {"total": 10000, "patterns": list(PATTERNS), "catalogue": st.get("*", {}), "modules": mods}

def section_items(db: Session, skey: str) -> list[dict]:
    if not valid_key(skey) or ".A" not in skey: raise HTTPException(400, "section key like M001.A01")
    st = state(db); m, a = int(skey[1:4]), int(skey[6:])
    return [{**item(iid), "switch": st.get(iid, {}), "on": {app: enabled(st, iid, app) for app in ("hush", "glow")}}
            for iid in (item_id(m, a, p) for p in range(1, 11))]
