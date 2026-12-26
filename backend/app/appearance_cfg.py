"""APPEAR-2 (owner 28 Nov): admin-controlled appearance, served in /app-config → appearance.

- modes: which modes users may pick per module ("light" | "dark" | "system"); split = Glow and Hush may differ
  (e.g. Glow light + Hush dark); defaults per module for people who never chose.
- wallpapers: chat backgrounds in Hush — kinds plain / colour / gradient / photo (admin presets) / personal (own photo) /
  dark / filter (photo + tint overlay); presets curated by admin.
- keyboard: whether people may pick the keyboard look (follow app / light / dark; iOS honours it, Android follows the system).
Every layer (base / country / zone / slab) may override; a language layer may not (checked in config_resolver).
- skyline (R190, owner 11 Dec): the one Skyline design. Who gets it is the switch features.skyline (OFF), so the usual engine decides per
  person, group, place and rollout (access grants, location rules, cohorts). appearance.skyline.legacyDesigns (True until Skyline is
  verified on devices) keeps the older designs (theme.designs) for people who have Skyline; turning it off retires them for them.
  The "glass" mode exists only with Skyline: for anyone without it, for_person takes glass out of the modes and defaults the server sends.
"""
import re

MODES = ("light", "dark", "system", "schedule", "glass")  # schedule = dark between schedule.from and schedule.to (phone time); glass: Skyline only (R190)
KINDS = ("plain", "color", "gradient", "photo", "personal", "dark", "filter")
HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
MEDIA = re.compile(r"^/media/[A-Za-z0-9_-]{4,40}\.[a-z0-9]{2,5}$")

DEFAULT = {
    "modes": {"social": ["light", "dark", "glass"], "chat": ["light", "dark", "glass"]},   # owner order 11 Dec (repeated 12 Dec): people get light, dark and glass only; system / schedule stay available, the admin adds them   # glass: Skyline is ON by default (R190); for_person drops it for anyone without Skyline
    "amoled": {"enabled": True},                      # pure-black dark variant; the switch people see is features.amoledTheme (R90 Black)
    "schedule": {"from": "19:00", "to": "07:00"},     # when "schedule" mode turns dark
    "split": False,                                   # separate Glow/Hush controls: people get light, dark and glass only; the admin turns the rest on (owner, 15 Dec)
    "defaults": {"social": "light", "chat": "light"},   # owner order 11 Dec: light for Glow and Hush
    "wallpapers": {
        "enabled": True,                                # Hush chat wallpapers: ON as in the released app
        "home": False,                                  # a background of one's own behind Glow home: only when the admin turns it on (owner, 15 Dec)
        "kinds": {k: True for k in KINDS},
        "presets": [
            {"id": "plain", "name": "Plain", "kind": "plain"},
            {"id": "mist", "name": "Mist", "kind": "color", "color": "#EAF4F4"},
            {"id": "lagoon", "name": "Lagoon", "kind": "gradient", "colors": ["#0E7C86", "#1E4C80"]},
            {"id": "dusk", "name": "Dusk", "kind": "gradient", "colors": ["#FF8A5B", "#7B5CFF"]},
            {"id": "midnight", "name": "Midnight", "kind": "dark", "color": "#05090B"},
        ],
    },
    "keyboard": {"enabled": False},                   # only when the admin turns it on (owner, 15 Dec)
    "colorStudio": {"enabled": False},                          # APPEAR-3: people pick their own colours (WCAG AA enforced)
    "sharedThemes": {"enabled": False, "maxPublished": 10},     # APPEAR-3: share / import themes by code, report → staff hide
    "skyline": {"legacyDesigns": False},                        # R190: Skyline ON (owner 12 Dec): the older eleven designs are no longer sent
}


def _preset_err(p) -> str | None:
    if not isinstance(p, dict) or not re.fullmatch(r"[a-z0-9-]{2,20}", str(p.get("id", ""))): return "Each wallpaper preset needs an id (a–z, 0–9, -, 2–20)"
    if p.get("kind") not in KINDS or p["kind"] == "personal": return f"Preset {p['id']}: kind is one of {', '.join(k for k in KINDS if k != 'personal')}"
    if not isinstance(p.get("name"), str) or not 1 <= len(p["name"]) <= 24: return f"Preset {p['id']}: name is 1–24 characters"
    allowed = {"id", "name", "kind", "color", "colors", "image", "tint", "tintOpacity"}
    if set(p) - allowed: return f"Preset {p['id']}: unknown fields {sorted(set(p) - allowed)}"
    k = p["kind"]
    if k in ("color", "dark") and not HEX.match(str(p.get("color", ""))): return f"Preset {p['id']}: color must be #RRGGBB"
    if k == "gradient" and not (isinstance(p.get("colors"), list) and 2 <= len(p["colors"]) <= 3 and all(HEX.match(str(c)) for c in p["colors"])): return f"Preset {p['id']}: gradient needs 2–3 #RRGGBB colours"
    if k in ("photo", "filter") and not MEDIA.match(str(p.get("image", ""))): return f"Preset {p['id']}: image must be an uploaded /media/… file"
    if k == "filter" and not (HEX.match(str(p.get("tint", ""))) and isinstance(p.get("tintOpacity"), (int, float)) and 0.05 <= p["tintOpacity"] <= 0.8):
        return f"Preset {p['id']}: filter needs tint #RRGGBB and tintOpacity 0.05–0.8"
    return None


def validate(override: dict) -> str | None:
    a = override.get("appearance")
    if a is None: return None
    if set(a) - {"modes", "split", "defaults", "wallpapers", "keyboard", "amoled", "schedule", "colorStudio", "sharedThemes", "skyline"}: return "appearance has modes, split, defaults, wallpapers, keyboard, amoled, schedule, colorStudio, sharedThemes, skyline"
    sk = a.get("skyline", {})
    if not isinstance(sk, dict) or set(sk) - {"legacyDesigns"} or any(not isinstance(v, bool) for v in sk.values()): return "appearance.skyline has legacyDesigns (true/false)"
    cs = a.get("colorStudio", {})
    if set(cs) - {"enabled"} or any(not isinstance(v, bool) for v in cs.values()): return "appearance.colorStudio has enabled (true/false)"
    sh = a.get("sharedThemes", {})
    if set(sh) - {"enabled", "maxPublished"} or ("enabled" in sh and not isinstance(sh["enabled"], bool)) or ("maxPublished" in sh and not (isinstance(sh["maxPublished"], int) and not isinstance(sh["maxPublished"], bool) and 0 <= sh["maxPublished"] <= 100)):
        return "appearance.sharedThemes has enabled (true/false) and maxPublished (0–100)"
    am = a.get("amoled", {})
    if set(am) - {"enabled"} or any(not isinstance(v, bool) for v in am.values()): return "appearance.amoled has enabled (true/false)"
    sc = a.get("schedule", {})
    sun = sc.get("from") == "sunset" and sc.get("to") == "sunrise"   # owner 21 Dec ideas: dark from sunset to sunrise (the phone works out the times)
    if set(sc) - {"from", "to"} or (not sun and any(not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", str(v)) for v in sc.values())): return "appearance.schedule has from/to as HH:MM, or sunset/sunrise"
    if sc.get("from") and sc.get("from") == sc.get("to"): return "appearance.schedule from and to must differ"
    modes = a.get("modes", {})
    if set(modes) - {"social", "chat"}: return "appearance.modes has social and chat"
    for m, v in modes.items():
        if not isinstance(v, list) or not v or any(x not in MODES for x in v) or len(set(v)) != len(v): return f"appearance.modes.{m}: a non-empty list of light / dark / system / schedule / glass"
    if "split" in a and not isinstance(a["split"], bool): return "appearance.split must be true/false"
    d = a.get("defaults", {})
    if set(d) - {"social", "chat"} or any(v not in MODES for v in d.values()): return "appearance.defaults: social/chat → light / dark / system / schedule / glass"
    for m, v in d.items():
        if m in modes and v not in modes[m]: return f"appearance.defaults.{m} must be one of the allowed modes"
    w = a.get("wallpapers", {})
    if set(w) - {"enabled", "home", "kinds", "presets"}: return "appearance.wallpapers has enabled, home, kinds, presets"
    if any(k in w and not isinstance(w[k], bool) for k in ("enabled", "home")): return "appearance.wallpapers.enabled and home must be true/false"
    if set(w.get("kinds", {})) - set(KINDS) or any(not isinstance(x, bool) for x in w.get("kinds", {}).values()): return f"appearance.wallpapers.kinds: {', '.join(KINDS)} → true/false"
    ps = w.get("presets")
    if ps is not None:
        if not isinstance(ps, list) or len(ps) > 40: return "appearance.wallpapers.presets: up to 40"
        if len({p.get("id") for p in ps if isinstance(p, dict)}) != len(ps): return "Wallpaper preset ids must be unique"
        for p in ps:
            if err := _preset_err(p): return err
    kb = a.get("keyboard", {})
    if set(kb) - {"enabled"} or any(not isinstance(v, bool) for v in kb.values()): return "appearance.keyboard has enabled (true/false)"
    return None


def wallpaper_ok(cfg: dict, value: str | None, owner_media: bool) -> str | None:
    """Check a per-chat wallpaper choice against the resolved config. value: none | preset:<id> | color:#RRGGBB | personal:/media/… """
    if value in (None, "none"): return None
    w = (cfg.get("appearance") or DEFAULT).get("wallpapers", {})
    if not w.get("enabled", True): return "Chat wallpapers are turned off"
    kinds = w.get("kinds", {})
    kind, _, arg = value.partition(":")
    if kind == "preset":
        p = next((p for p in w.get("presets", []) if p["id"] == arg), None)
        if not p: return "Unknown wallpaper"
        return None if kinds.get(p["kind"], True) else "That wallpaper style is turned off"
    if kind == "color": return None if HEX.match(arg) and kinds.get("color", True) else "Colour wallpapers need #RRGGBB (or are turned off)"
    if kind in ("personal", "video"):
        if not kinds.get("personal", True): return "Personal photo wallpapers are turned off"
        return None if MEDIA.match(arg) and owner_media else "Use a video you uploaded" if kind == "video" else "Use a photo you uploaded"
    if kind == "sky":      # the living theme (social_engines.py): only its three lands, only while its switch is on
        return None if arg in ("Hills", "Sea", "City") and (cfg.get("features") or {}).get("skyTheme") is True else "That background is turned off"
    return "wallpaper is none | preset:<id> | color:#RRGGBB | personal:/media/…"


def for_person(cfg: dict) -> dict:
    """R190: what one person's app gets. Without Skyline: no glass mode (a default of glass falls back to system), the older designs as before.
    With Skyline: theme.skyline = true, and theme.designs only while appearance.skyline.legacyDesigns is on."""
    a = cfg.get("appearance") or {}
    sky = (cfg.get("features") or {}).get("skyline") is True
    theme = dict(cfg.get("theme") or {})
    if sky:
        theme["skyline"] = True
        if not (a.get("skyline") or {}).get("legacyDesigns", True): theme.pop("designs", None)
        return {**cfg, "theme": theme}
    modes = {m: [x for x in v if x != "glass"] or ["system"] for m, v in (a.get("modes") or {}).items()}
    defaults = {m: ("system" if v == "glass" else v) for m, v in (a.get("defaults") or {}).items()}
    return {**cfg, "appearance": {**a, "modes": modes, "defaults": defaults}, "theme": theme}
