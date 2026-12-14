"""R114 Remarks (owner 29 Nov: "remarks given that also show for apps"; vibeloop1 decision (a)): a short admin note per screen or per feature,
shown by the apps on Gate / NotReady. Config top key `remarks` = {screens: {ScreenKey: text}, features: {featureKey: text}}, in the normal layers
(base / country / zone / slab / ...; versioned, audited and rolled back by routes_config). Not in a language layer: English only (R100).
Served in /app-config only while features.remarks is ON (default OFF). Plain text: no links, handles, markup or long numbers."""
import re

DEFAULT = {"screens": {}, "features": {}}
MAX_LEN, MAX_ITEMS = 280, 300
NOT_PLAIN = re.compile(r"(https?:|www\.|\.(com|in|net|org|io|app|co)\b|@\w|<|>|\[[^\]]{0,200}\]\(|javascript:|data:|\d{7})", re.I)
# English only (R100): Latin letters, digits, common punctuation and the rupee sign; no other scripts while languagePacks is OFF.
ENGLISH = re.compile(r"[A-Za-z0-9 .,;:!?'\"()\-–—’‘“”/&%+₹*#]+")


def _text_err(where: str, v) -> str | None:
    if not isinstance(v, str): return f"remarks.{where} must be text"
    t = " ".join(v.split())
    if not 1 <= len(t) <= MAX_LEN: return f"remarks.{where}: 1–{MAX_LEN} characters"
    if NOT_PLAIN.search(t): return f"remarks.{where}: plain text only (no links, @handles, markup or long numbers)"
    if not ENGLISH.fullmatch(t): return f"remarks.{where}: English letters, digits and common punctuation only"
    return None


def validate(key: str, override: dict, screens: dict, features: dict) -> str | None:
    r = override.get("remarks")
    if r is None: return None
    if key.startswith("lang:"): return "A language layer may not change remarks (English only)"
    if not isinstance(r, dict) or set(r) - {"screens", "features"}: return "remarks has screens and features"
    n = 0
    for part, known in (("screens", screens), ("features", features)):
        m = r.get(part, {})
        if not isinstance(m, dict): return f"remarks.{part} must be an object"
        for k, v in m.items():
            n += 1
            if k not in known: return f"remarks.{part}: unknown key {k[:40]}"
            if v is None: continue      # null takes a remark of a wider layer away
            if (e := _text_err(f"{part}.{k}", v)): return e
    if n > MAX_ITEMS: return f"remarks: at most {MAX_ITEMS} notes"
    return None


def served(cfg: dict) -> dict:
    """What /app-config carries: nothing at all while features.remarks is OFF; else only set notes of screens/features that exist."""
    if (cfg.get("features") or {}).get("remarks") is not True: return {k: v for k, v in cfg.items() if k != "remarks"}
    r = cfg.get("remarks") or {}
    out = {p: {k: " ".join(v.split()) for k, v in (r.get(p) or {}).items() if isinstance(v, str) and v.strip()} for p in ("screens", "features")}
    return {**cfg, "remarks": out}
