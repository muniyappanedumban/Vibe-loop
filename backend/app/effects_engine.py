"""Effects engine (owner yes on the demo, 26 Dec): one catalogue of effects inside the existing motion system, all OFF by default.

The catalogue is data/effects.json (copies for the clients: scripts/gen_effects.py). Families (the owner's 61, the five named ones it lacked,
38 3D ones, the app's own motion kit) each play in 18 presets: speed slow|base|fast x strength soft|mid|bold x feel smooth|spring.
The 42 named effects (fx_001_float ... fx_042_heart_beat) are a family and a preset each. The 220 ready movements of the Studio motion
library (motion_presets.py, switch motionLibrary) are listed here too, so every motion sits in one list.

Settings: config `motion.effects` (every config layer: base, state, zone ... ; a person's own layer switches the features off for them):
  sides     {glow|hush|ads|shop|lift|raji|web: bool}   a side plays nothing until it is true
  groups    {group: bool}       families  {family: bool}      items  {named | family~preset | ready.<id>: bool}
            the most exact one that is set wins; nothing set = OFF (ready movements: nothing set = as today, under motionLibrary)
  speed 0.5-2 (2 = twice as fast)   strength 0.3-2   presets {named | family: preset}
  places    {motion place key: {fx, preset?} | null}   which effect plays at a place instead of today's movement; null = today's
  ads       {entrance: [...], highlight: [...]}        what advertisers may choose from (switch adEffects)
Switches: effectsEngine (the main switch), adEffects. motion.master = false and Theme Studio's motion switch stop everything too.

Routes
  GET  /admin/effects                 the whole list + counts + the layer's settings (perm config; only the Effects desk loads it)
  PUT  /admin/effects?layer=base      {effects?, features?} merged into that layer (perm config, audited; the config version, history and
                                      second-person rules of routes_config.save_layer apply)
  GET  /effects/defs?ids=a,b          the definitions of a few effects (public; the web app loads them when one is needed)
  GET  /business/ad-effects           the entrance and highlight effects an advertiser may choose      (404 while adEffects is OFF)
  GET|PUT /business/creatives/{id}/effects   the advertiser's choice for one creative (KV adEffects)   (404 while adEffects is OFF)
The delivered ad (routes_advertisers ad slot) carries `effects` only while both switches are on for the viewer."""
import copy, json
from pathlib import Path
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .security import audit, current_user

BASE["features"].setdefault("effectsEngine", False); META["effectsEngine"] = ("glow", "vibeloop8", "normal", [])     # the main switch (motion.master is above it)
BASE["features"].setdefault("adEffects", False); META["adEffects"] = ("glow", "vibeloop8", "normal", ["effectsEngine"])

router = APIRouter()
STAFF = perm("config")
CAT: dict = json.loads(Path(__file__).with_name("data").joinpath("effects.json").read_text(encoding="utf-8"))
SPEEDS = [s for s, _ in CAT["presets"]["speed"]]; STRENGTHS = [s for s, _ in CAT["presets"]["strength"]]; FEELS = [s for s, _ in CAT["presets"]["feel"]]
PRESETS = [f"{a}-{b}-{c}" for a in SPEEDS for b in STRENGTHS for c in FEELS]          # 18
DEFAULT_PRESET = "base-mid-smooth"
GROUPS = [g for g, _ in CAT["groups"]]; SIDES = [s for s, _ in CAT["sides"]]
FAMILIES = {f["key"]: f for f in CAT["families"]}
NAMED = {k: fam for k, _, fam in CAT["named"]}
from .motion_cfg import DEFAULT as _MOTION
DEFAULT = _MOTION["effects"]      # one definition: motion_cfg.DEFAULT (served in /app-config with the rest of motion)
KV_NS = "adEffects"


def ready() -> list[dict]:
    """The Studio's ready movements (motion_presets.py), one row each."""
    from .motion_presets import GROUPS as RG, PRESETS as RP
    return [{"id": f"ready.{pid}", "group": f"ready.{g}", "groupName": RG[g][0], "name": name} for pid, (g, name, _) in RP.items()]


def counts() -> dict:
    n = len(FAMILIES)
    r = len(ready())
    return {"families": n, "presetsEach": len(PRESETS), "presets": n * len(PRESETS), "threeD": sum(1 for f in FAMILIES.values() if f["group"] == "3d"),
            "named": len(NAMED), "ready": r, "total": n * len(PRESETS) + r}


def family_of(fx: str) -> str | None:
    """fx_007_rise_in -> reveal.rise_in; reveal.rise_in~fast-bold-spring -> reveal.rise_in; an unknown id -> None."""
    fam = NAMED.get(fx) or fx.split("~")[0]
    if fam not in FAMILIES: return None
    if "~" in fx and fx.split("~", 1)[1] not in PRESETS: return None
    return fam


def known(fx: str) -> bool:
    return family_of(fx) is not None


def switched_on(e: dict, fx: str) -> bool:
    """The most exact switch that is set wins (single effect, family, group); none set = OFF."""
    fam = family_of(fx)
    if not fam: return False
    for v in ((e.get("items") or {}).get(fx), (e.get("families") or {}).get(fam), (e.get("groups") or {}).get(FAMILIES[fam]["group"])):
        if isinstance(v, bool): return v
    return False


def allowed(cfg: dict, fx: str, side: str) -> bool:
    """Server side of the rule (the apps add the phone's reduce motion, the person's choice and low-end phones)."""
    m = cfg.get("motion") or {}; e = m.get("effects") or {}
    if (cfg.get("features") or {}).get("effectsEngine") is not True or m.get("master") is False: return False
    if side in ("glow", "hush") and ((cfg.get("theme") or {}).get("social" if side == "glow" else "chat") or {}).get("motion", {}).get("enabled") is False: return False
    return (e.get("sides") or {}).get(side) is True and switched_on(e, fx)


def ready_off(e: dict | None) -> set[str]:
    """Ready movements the admin switched off by name (nothing set = as today: the Studio's own switch motionLibrary decides)."""
    if not isinstance(e, dict): return set()
    items, fams, groups = e.get("items") or {}, e.get("families") or {}, e.get("groups") or {}
    out = set()
    for r in ready():
        v = next((x for x in (items.get(r["id"]), fams.get(r["group"]), groups.get("ready")) if isinstance(x, bool)), None)
        if v is False: out.add(r["id"][6:])
    return out


def validate(e) -> str | None:
    if not isinstance(e, dict): return "motion.effects must be an object"
    bad = set(e) - set(DEFAULT)
    if bad: return f"motion.effects: unknown keys {sorted(bad)}"
    rid = {r["id"] for r in ready()}; rgroups = {r["group"] for r in ready()}
    for name, ok in (("sides", lambda k: k in SIDES), ("groups", lambda k: k in GROUPS or k == "ready"),
                     ("families", lambda k: k in FAMILIES or k in rgroups), ("items", lambda k: known(k) or k in rid)):
        m = e.get(name, {})
        if not isinstance(m, dict): return f"motion.effects.{name} must be an object"
        if (unk := [k for k in m if not ok(k)]): return f"motion.effects.{name}: unknown {sorted(unk)[:5]}"
        if any(not isinstance(x, bool) for x in m.values()): return f"motion.effects.{name} values must be true/false"
    for name, lo, hi in (("speed", 0.5, 2), ("strength", 0.3, 2)):
        if name in e and (isinstance(e[name], bool) or not isinstance(e[name], (int, float)) or not lo <= e[name] <= hi): return f"motion.effects.{name} is a number from {lo} to {hi}"
    p = e.get("presets", {})
    if not isinstance(p, dict) or any(not (k in NAMED or k in FAMILIES) or v not in PRESETS for k, v in p.items()): return "motion.effects.presets: an effect or family, and one of the 18 presets"
    pl = e.get("places", {})
    if not isinstance(pl, dict): return "motion.effects.places must be an object"
    from .motion_cfg import KEYS
    for k, v in pl.items():
        if k not in KEYS: return f"motion.effects.places: unknown place {k}"
        if v is None: continue
        if not isinstance(v, dict) or set(v) - {"fx", "preset"} or not isinstance(v.get("fx"), str) or not known(v["fx"]): return f"motion.effects.places.{k}: {{fx, preset?}} with a known effect"
        if "preset" in v and v["preset"] not in PRESETS: return f"motion.effects.places.{k}.preset: one of the 18 presets"
    a = e.get("ads", {})
    if not isinstance(a, dict) or set(a) - {"entrance", "highlight"} or any(not isinstance(x, list) or len(x) > 40 or any(not isinstance(i, str) or not known(i) for i in x) for x in a.values()):
        return "motion.effects.ads: {entrance: [effects], highlight: [effects]}"
    return None


def _def(fx: str, preset: str | None = None) -> dict:
    """What a client needs to play one effect: its family's movement and the preset (never the whole list)."""
    fam = FAMILIES[family_of(fx)]
    return {"id": fx, "family": fam["key"], "preset": preset or (fx.split("~", 1)[1] if "~" in fx else DEFAULT_PRESET),
            **{k: fam.get(k) for k in ("name", "group", "play", "ms", "it", "heavy", "d3", "ov", "origin", "turns", "linear", "web", "n")}}


# ---------------- admin ----------------
def _layer(db: Session, key: str) -> dict:
    r = db.get(M.KV, ("config", key)); return copy.deepcopy(r.value) if r and isinstance(r.value, dict) else {}


@router.get("/admin/effects")
def admin_list(layer: str = Query("base", max_length=60), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from . import config_resolver as R
    if not R.LAYER_RE.match(layer) or layer.startswith("user:"): raise HTTPException(400, "Choose a settings layer (base, a state, a zone …)")
    lay = _layer(db, layer); f = lay.get("features") or {}
    base = R.resolve(db, None, narrow=False)
    return {"counts": counts(), "presets": PRESETS, "presetAxes": CAT["presets"], "groups": CAT["groups"], "sides": CAT["sides"], "named": CAT["named"],
            "families": [{k: v for k, v in x.items() if k != "n"} for x in CAT["families"]], "ready": ready(), "adsDefault": CAT["ads"],
            "layer": layer, "effects": (lay.get("motion") or {}).get("effects") or {}, "live": (base.get("motion") or {}).get("effects") or DEFAULT,
            "features": {k: f.get(k) for k in ("effectsEngine", "adEffects")}, "liveFeatures": {k: (base.get("features") or {}).get(k) is True for k in ("effectsEngine", "adEffects")}}


def _merge(cur: dict, patch: dict) -> dict:
    """A part's keys merge; null takes a key out again ("as the group", "the family's preset"). In places, null means today's movement."""
    out = dict(cur)
    for k, v in patch.items():
        if isinstance(v, dict) and k != "ads":
            m = {**(cur.get(k) or {}), **v}
            out[k] = m if k == "places" else {x: y for x, y in m.items() if y is not None}
        else: out[k] = v
    return out


@router.put("/admin/effects")
def admin_put(body: dict = Body(...), layer: str = Query("base", max_length=60), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from . import config_resolver as R
    from .routes_config import save_layer
    if not R.LAYER_RE.match(layer): raise HTTPException(400, "Choose a settings layer")
    if set(body) - {"effects", "features"}: raise HTTPException(400, "Send effects and/or features")
    feats = body.get("features") or {}
    if not isinstance(feats, dict) or set(feats) - {"effectsEngine", "adEffects"} or any(not isinstance(v, bool) for v in feats.values()): raise HTTPException(400, "features: effectsEngine / adEffects true or false")
    patch = body.get("effects") or {}
    if not isinstance(patch, dict): raise HTTPException(400, "effects must be an object")
    if layer.startswith("user:") and patch: raise HTTPException(400, "A person's own layer takes only the two switches (off for them)")
    lay = _layer(db, layer)
    if patch:
        mo = dict(lay.get("motion") or {}); mo["effects"] = _merge(mo.get("effects") or {}, patch)
        if (err := validate(mo["effects"])): raise HTTPException(400, err)
        lay["motion"] = mo
    if feats: lay["features"] = {**(lay.get("features") or {}), **feats}
    out = save_layer(db, a, layer, lay, commit=False)
    audit(db, a.handle, "effects.set", f"{layer} {sorted(patch)} {feats}"[:300]); db.commit()
    return out


# ---------------- clients ----------------
@router.get("/effects/defs")
def defs(ids: str = Query(..., max_length=2000)):
    want = [x for x in ids.split(",") if x][:60]
    return {"presets": CAT["presets"], "defs": {x: _def(x) for x in want if known(x)}}


def _cfg(db: Session, u: M.User) -> dict:
    from . import config_resolver as R
    return R.resolve(db, u)


def choices(cfg: dict) -> dict:
    lists = {**CAT["ads"], **(((cfg.get("motion") or {}).get("effects") or {}).get("ads") or {})}
    return {k: [_def(x) for x in lists.get(k, []) if allowed(cfg, x, "ads")] for k in ("entrance", "highlight")}


def _ads_on(db: Session, u: M.User) -> dict:
    from .realtime import feature
    if not feature(db, u, "adEffects") or not feature(db, u, "effectsEngine"): raise HTTPException(404, "Not available")
    return _cfg(db, u)


@router.get("/business/ad-effects")
def ad_choices(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return choices(_ads_on(db, u))


class AdPick(BaseModel):
    entrance: str | None = Field(default=None, max_length=80); highlight: str | None = Field(default=None, max_length=80)


def _own(db: Session, u: M.User, crid: str):
    from .routes_ad_creatives import _own_creative
    return _own_creative(db, u, crid)[2]


@router.get("/business/creatives/{crid}/effects")
def get_pick(crid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _ads_on(db, u); cr = _own(db, u, crid); r = db.get(M.KV, (KV_NS, cr.id))
    return {k: (r.value or {}).get(k) if r else None for k in ("entrance", "highlight")}


@router.put("/business/creatives/{crid}/effects")
def put_pick(crid: str, b: AdPick, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    cfg = _ads_on(db, u); cr = _own(db, u, crid); ok = choices(cfg)
    for k in ("entrance", "highlight"):
        x = getattr(b, k)
        if x is not None and x not in {d["id"] for d in ok[k]}: raise HTTPException(400, "Choose one of the effects shown")
    if b.entrance is None and b.highlight is None:
        r = db.get(M.KV, (KV_NS, cr.id))
        if r: db.delete(r)
    else: db.merge(M.KV(ns=KV_NS, key=cr.id, value={"entrance": b.entrance, "highlight": b.highlight, "by": u.id, "at": M.now_ms()}))
    audit(db, u.handle, "creative.effects", f"{cr.id} {b.entrance} {b.highlight}"); db.commit()
    return {"entrance": b.entrance, "highlight": b.highlight}


def for_ad(db: Session, u: M.User, crid: str | None) -> dict | None:
    """The delivered ad's effects for this viewer, only while both switches are on for them and each effect is still allowed."""
    if not crid or not (r := db.get(M.KV, (KV_NS, crid))) or not isinstance(r.value, dict): return None
    from .realtime import feature
    if not feature(db, u, "adEffects") or not feature(db, u, "effectsEngine"): return None
    cfg = _cfg(db, u); out = {k: _def(r.value[k]) for k in ("entrance", "highlight") if r.value.get(k) and known(r.value[k]) and allowed(cfg, r.value[k], "ads")}
    return out or None
