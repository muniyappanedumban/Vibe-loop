"""Staging only: switch every built feature ON so the staging app shows everything with the new design (owner, 13 Dec).

  python scripts/staging_preset.py            dry run: lists what would turn ON and what stays OFF
  python scripts/staging_preset.py --apply    writes it into the base config layer, with an audit row "staging preset"
  python scripts/staging_preset.py --undo     puts the base layer back as it was before the last --apply

Never on production: it refuses unless ENV is dev or staging. What stays OFF, always:
  money switches (live payments stay in test mode), game cash and rewards, payouts, matched audiences,
  protected / high-impact / security / staff switches, anything under a legal hold, demo mode, switches
  whose part is not built (admin/src/deadSwitches.ts), blocking filters that would hide content, and the
  switches for languages other than English (owner, 13 Dec: English only until an admin turns them on)."""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(HERE)
SKIP_KINDS = {"money", "protected", "high", "security", "staff"}
SKIP_NAME = re.compile(r"(?i)cash|payout|reward|matchedaudience|demomode|legal|deviceblock|adultblock|livepay|realmoney|kill|maintenance|readonly|lockdown|freeze|twoStepPin|deviceRateLimit")      # the last two could lock the owner out of staging
NS = "stagingPreset"
# Named by the owner (via vibeloop1): ON even where their kind would keep them off. Payments still run in test mode (a separate setting).
ALWAYS = {"rji", "rjiChat", "rjiOutreach", "rjiLeads", "rjiCreate", "rjiStudio", "rjiShield", "skyline", "adsManager", "adsManagerApp", "ads",
          "phoneFirstSignup", "leadChat", "bootstrapBundle"}


# Earlier presets turned these ON. The first --apply with this rule turns them back OFF, once; after that an admin's own choice stays.
ENGLISH_ONLY = {"languagePacks", "langDrafts", "pushInLanguage"}
NEEDS_KEYS = {"sealed", "sealedGroups"}      # while on, a chat where somebody's phone has no key yet refuses every message (seen 14 Dec); turned back OFF once too
NOT_READY = {"myDayMove", "myDayWorkouts", "myDayYoga", "faceLenses", "staffGoogleSignIn", "adsEasy", "adsHold", "adsSlots", "adsSlotPrices", "adsAge", "adsGender",
             "adsDevice", "adsReadLang", "adsSmallZones", "adsRajiFill"}      # unfinished or waiting for a check (14 Dec); take a name out when its part is proved
MAP_TERMS = {"travelOfflineMap"}      # saves many map pictures at once: an admin turns it on only when the map provider's terms allow that (VibeMap)


def allowed_env() -> bool:
    return os.environ.get("ENV", "dev").strip().lower() in ("dev", "staging")


def _dead() -> set:
    try:
        with open(os.path.join(ROOT, "admin/src/deadSwitches.ts")) as f: src = f.read()
        m = re.search(r"DEAD_FEATURES: string\[\] = (\[.*?\]);", src, re.S)
        return set(json.loads(m.group(1))) if m else set()
    except OSError: return set()


def plan(db) -> tuple[list, dict]:
    import app.main  # noqa: F401  registers every switch
    from app import config_resolver as R
    from app.feature_registry import META
    held = set((R.meta_cached(db, 0).get("holds") or {}).keys()) if hasattr(R, "meta_cached") else set()
    dead = _dead(); on, kept = [], {}
    for k, v in sorted(R.BASE["features"].items()):
        if v is True: continue
        kind = (META.get(k) or ("", "", "normal"))[2]
        if k in ALWAYS and not SKIP_NAME.search(k) and k not in held: on.append(k); continue
        why = ("kind " + kind) if kind in SKIP_KINDS else "name" if SKIP_NAME.search(k) else "legal hold" if k in held else "not built" if k in dead else "English only" if k in ENGLISH_ONLY else "needs keys on every phone" if k in NEEDS_KEYS else "map provider terms" if k in MAP_TERMS else "not ready" if k in NOT_READY else None
        if why: kept[k] = why
        else: on.append(k)
    return on, kept


def stops_on(db) -> list[str]:
    """Emergency stops that are on (13 Dec: AI stood still on staging and nobody saw why). Only told: taking one off is never automatic."""
    from sqlalchemy import select
    from app import models as M
    from app.v2common import stopped
    return sorted(r.key for r in db.scalars(select(M.KV).where(M.KV.ns == "kill")) if stopped(r.value))


def main(argv) -> int:
    if not allowed_env(): print("refused: ENV must be dev or staging"); return 2
    sys.path.insert(0, HERE)
    from app.db import SessionLocal
    from app import models as M
    from app.security import audit
    from app.routes_config import bump
    with SessionLocal() as db:
        if "--undo" in argv:
            saved = db.get(M.KV, (NS, "before"))
            if not saved: print("nothing to undo"); return 1
            db.merge(M.KV(ns="config", key="base", value=saved.value)); v = bump(db)
            audit(db, "system:staging_preset", "config.layer_put", f"staging preset undone v{v}"); db.commit(); print(f"undone, config v{v}"); return 0
        for k in stops_on(db): print(f"::warning::the emergency stop '{k}' is ON here, so its part answers \"paused\". The preset never takes a stop off: the owner or two people do that in admin, Emergency stops")
        on, kept = plan(db)
        print(f"turn ON: {len(on)}  stay OFF: {len(kept)}")
        for k, why in sorted(kept.items()): print(f"  off  {k}  ({why})")
        if "--apply" not in argv: print("dry run: add --apply to write"); return 0
        if not _dead(): print("refused: admin/src/deadSwitches.ts not found, so unbuilt switches cannot be kept off"); return 3
        cur = db.get(M.KV, ("config", "base"), populate_existing=True); before = dict(cur.value) if cur and isinstance(cur.value, dict) else {}
        if not db.get(M.KV, (NS, "before")): db.merge(M.KV(ns=NS, key="before", value=before))      # the first apply keeps the original for --undo
        after = dict(before); after["features"] = {**(before.get("features") or {}), **{k: True for k in on}}
        for mark, names in (("englishOnly", ENGLISH_ONLY), ("needsKeys", NEEDS_KEYS), ("notReady14", NOT_READY)):
            if db.get(M.KV, (NS, mark)): continue
            after["features"].update({k: False for k in names}); db.merge(M.KV(ns=NS, key=mark, value={"done": True}))
            print("turned OFF: " + ", ".join(sorted(names)))
        db.merge(M.KV(ns="config", key="base", value=after)); v = bump(db)
        audit(db, "system:staging_preset", "config.layer_put", f"staging preset: {len(on)} switches ON, config v{v}")
        db.commit(); print(f"applied, config v{v}"); return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
