"""App designs (owner, 29 Nov 2026): Stage and Aura, each switched on or off by the admin. Off for both = today's look.

Config key `designs` {stage, tiles, aura, default, userChoice} (owner 2 Dec: all four, i.e. today's look + 1 Stage, 2 Tiles, 3 Aura; default "current" = today's look) in the normal layers (preview, history and rollback come with them). The app gets
theme.designs {default, userChoice, looks}: only designs that are on; layout and colours both follow the look. A live festival theme is laid over a
look only where its text stays readable."""
import copy

from . import designs_eleven as X

SIX = ("stage", "tiles", "aura", "saffron", "clean", "midnight")   # owner 2 Dec: seven designs = today's look + these six, each light and dark
NAMES = (*SIX, *X.NAMES)
DEFAULT = {**dict.fromkeys(X.NAMES, False), "edit": {}, "stage": False, "tiles": False, "aura": False, "saffron": False, "clean": False, "midnight": False, "default": "current", "userChoice": True}   # owner: today's look stays the default


def _t(primary, secondary, accent, bg, surface, ink, nav, border, dark, radius="round", type=None, **kw):
    return {"primary": primary, "secondary": secondary, "accent": accent, "bg": bg, "surface": surface, "ink": ink, "navStyle": nav, "radius": radius, "density": "comfy", **({"type": type} if type else {}),
            "border": border, "dark": dark, **kw}


_D_STAGE = {"bg": "#06070D", "surface": "#14172A", "card": "#14172A", "ink": "#F5F6FC", "border": "#2A2F4A"}
_D_TILES = {"bg": "#0A0B10", "surface": "#181A24", "card": "#181A24", "ink": "#F4F5FA", "border": "#262B4A"}
_D_SAFFRON = {"bg": "#140D07", "surface": "#22170E", "card": "#22170E", "ink": "#FBF3EA", "border": "#3A2A1C"}
_D_CLEAN = {"bg": "#0E1116", "surface": "#171B22", "card": "#171B22", "ink": "#F2F4F7", "border": "#2A303A"}
_D_MIDNIGHT = {"bg": "#05070F", "surface": "#0E1324", "card": "#0E1324", "ink": "#EEF1FB", "border": "#222A45"}
_D_AURA = {"bg": "#0B0A1C", "surface": "#1D1B36", "card": "#1D1B36", "ink": "#F6F5FF", "border": "#37345A"}
LOOKS = {
    "stage": {"social": _t("#2746E8", "#4A35C9", "#E5488A", "#F4F5F9", "#FFFFFF", "#0B0F22", "dock", "#D9DDEA", _D_STAGE, radius="round", type={"headingWeight": 800, "scale": 1.0}, tertiary="#1B2A7A"),
              "chat": _t("#173B66", "#0E7C86", "#19A79B", "#F4F5F9", "#FFFFFF", "#0B0F22", "dock", "#D9DDEA", _D_STAGE, radius="round", type={"headingWeight": 800, "scale": 1.0})},
    # 2 Tiles (29 Nov picture): bold tiles in electric blue with a lime accent
    "tiles": {"social": _t("#2442EC", "#12152A", "#5A7A00", "#ECEEF3", "#FFFFFF", "#10131F", "dock", "#DADDE6", _D_TILES, radius="soft", type={"headingWeight": 900, "scale": 1.08}, tertiary="#1B2A7A"),
              "chat": _t("#1B3FD6", "#0A6B74", "#19A79B", "#ECEEF3", "#FFFFFF", "#10131F", "dock", "#DADDE6", _D_TILES, radius="soft", type={"headingWeight": 900, "scale": 1.08})},
    # 4 Saffron (new, 2 Dec): warm Indian palette, saffron and deep teal on warm white, square corners, hairline edges
    "saffron": {"social": _t("#C2410C", "#0F766E", "#B45309", "#FFF8F1", "#FFFFFF", "#1E130A", "pill", "#EADBC8", _D_SAFFRON, radius="sharp", type={"headingWeight": 700, "scale": 1.02}, tertiary="#9A3412"),
                "chat": _t("#0F766E", "#C2410C", "#B45309", "#FFF8F1", "#FFFFFF", "#1E130A", "pill", "#EADBC8", _D_SAFFRON, radius="sharp", type={"headingWeight": 700, "scale": 1.02})},
    # 5 Clean light (29 Nov Pro A): white, deep blue for Glow, green for Hush, thin lines, calm
    "clean": {"social": _t("#1D4ED8", "#1E3A8A", "#0369A1", "#FFFFFF", "#FFFFFF", "#0B1220", "dock", "#E5E7EB", _D_CLEAN, radius="soft", type={"headingWeight": 600, "bodyWeight": 400, "scale": 1.0}, tertiary="#1E40AF"),
              "chat": _t("#15803D", "#166534", "#0F766E", "#FFFFFF", "#FFFFFF", "#0B1220", "dock", "#E5E7EB", _D_CLEAN, radius="soft", type={"headingWeight": 600, "bodyWeight": 400, "scale": 1.0})},
    # 6 Midnight (29 Nov Pro B): deep navy night with a cool cyan edge; its light mode is a pale slate day
    "midnight": {"social": _t("#3B4FD8", "#1E2A78", "#0E7490", "#EEF1F8", "#FFFFFF", "#0A0F1F", "pill", "#D6DCEB", _D_MIDNIGHT, radius="round", type={"headingWeight": 700, "scale": 1.0}, tertiary="#312E81"),
                 "chat": _t("#1E3A8A", "#0E7490", "#0F766E", "#EEF1F8", "#FFFFFF", "#0A0F1F", "pill", "#D6DCEB", _D_MIDNIGHT, radius="round", type={"headingWeight": 700, "scale": 1.0})},
    "aura": {"social": _t("#4A3FD0", "#7B3FC4", "#C2408F", "#EEF0FB", "#FAFAFF", "#14122B", "pill", "#D5D6EE", _D_AURA, radius="round", type={"headingWeight": 600, "bodyWeight": 400, "scale": 0.97}, tertiary="#2B4FC0"),
             "chat": _t("#1F5F8B", "#0B7A78", "#19A79B", "#EAF4F8", "#FAFDFF", "#10202B", "pill", "#CFE0E8", {**_D_AURA, "bg": "#08141B", "surface": "#14252E", "card": "#14252E", "border": "#2C4450"}, radius="round", type={"headingWeight": 600, "bodyWeight": 400, "scale": 0.97})},
}

# R110 bucket "dark-mode text-primary": in dark mode the brand colour is drawn a step lighter, so links and highlighted words read
# at >= 4.5:1 on the dark ground and cards, and white button text stays >= 3:1 (bold/large). Computed per design and tested.
_DARK_PRIMARY = {("stage", "social"): "#6077EE", ("stage", "chat"): "#3E82D3", ("tiles", "social"): "#6278F1", ("tiles", "chat"): "#5F7AEB",
                 ("saffron", "social"): "#E64D0E", ("saffron", "chat"): "#129187", ("clean", "social"): "#577DE8", ("clean", "chat"): "#199647",
                 ("midnight", "social"): "#6575E0", ("midnight", "chat"): "#5679DA", ("aura", "social"): "#8079DE", ("aura", "chat"): "#3190D1"}
for (_n, _m), _c in _DARK_PRIMARY.items(): LOOKS[_n][_m]["dark"] = {**LOOKS[_n][_m]["dark"], "primary": _c}
LOOKS.update(X.LOOKS)

EDIT_COLOURS = ("primary", "secondary", "accent", "bg", "surface", "ink", "border")


def _edit_error(edit) -> str | None:
    """designs.edit.<name> = {social, chat: colours, corners, text; parts: which design's bar, feed, profile and chat list}. Refused where the text couldn't be read."""
    from .config_resolver import check_contrast, contrast, deep_merge, validate_theme
    if not isinstance(edit, dict): return "designs.edit must be an object"
    for n, e in edit.items():
        if n not in NAMES: return f"designs.edit: unknown design {str(n)[:40]}"
        if not isinstance(e, dict) or set(e) - {"social", "chat", "parts"}: return f"designs.edit.{n} has social, chat and parts only"
        parts = e.get("parts", {})
        if not isinstance(parts, dict) or (parts and n not in X.NAMES): return f"designs.edit.{n}.parts can't be used here"
        for k, v in parts.items():
            if k not in X.PARTS or v not in X.NAMES: return f"designs.edit.{n}.parts: {', '.join(X.PARTS)}, each one of {', '.join(X.NAMES)}"
        mods = {m: e[m] for m in ("social", "chat") if m in e}
        for m, t in mods.items():
            if not isinstance(t, dict) or set(t) - {*EDIT_COLOURS, "radius", "type", "dark"}: return f"designs.edit.{n}.{m}: colours, radius, type and dark only"
        if err := validate_theme(mods): return f"designs.edit.{n}: {err}"
        look = deep_merge(copy.deepcopy(LOOKS[n]), mods)
        if err := check_contrast(look): return f"designs.edit.{n}: {err}"
        for m in mods:
            t, d = look[m], look[m]["dark"]
            for what, a, b, need in (("button text", "#FFFFFF", t["primary"], 4.5), ("main colour on the page", t["primary"], t["bg"], 4.5), ("main colour on cards", t["primary"], t["surface"], 4.5), ("text on cards", t["ink"], t["surface"], 4.5),
                                     ("dark text on cards", d["ink"], d["surface"], 4.5), ("dark main colour on cards", d["primary"], d["surface"], 4.5), ("dark button text", "#FFFFFF", d["primary"], 3)):
                if (c := contrast(a, b)) < need: return f"designs.edit.{n}.{m}: {what} can't be read well ({c:.1f}:1, needs {need}:1)"
            for light, dark in X.GROUNDS.get(n, {}).get(m, []):
                for what, a, b in (("text", t["ink"], light), ("dark text", d["ink"], dark)):
                    if (c := contrast(a, b)) < 4.5: return f"designs.edit.{n}.{m}: {what} can't be read on this design's own cards and background ({c:.1f}:1, needs 4.5:1)"
    return None

def validate(v) -> str | None:
    if v is None: return None
    if not isinstance(v, dict) or set(v) - set(DEFAULT): return f"designs has {', '.join(DEFAULT)} only"
    for k in (*NAMES, "userChoice"):
        if k in v and not isinstance(v[k], bool): return f"designs.{k} must be true/false"
    if "edit" in v and (err := _edit_error(v["edit"])): return err
    if "default" in v and v["default"] not in (*NAMES, "current"): return f"designs.default is current or one of {', '.join(NAMES)}"
    return None


# Looks are deep-copied, so a resolved cfg never shares nested dicts with the module-level LOOKS (vibeloop2 read).
def resolve(cfg: dict, festival: dict | None, merge, unreadable) -> dict | None:
    """What the app may use, or None for today's look."""
    d = {**DEFAULT, **(cfg or {})}; on = [n for n in NAMES if d[n] is True]
    if not on: return None
    looks = {}
    for n in on:
        e = (d.get("edit") or {}).get(n) or {}; look = merge(copy.deepcopy(LOOKS[n]), {m: e[m] for m in ("social", "chat") if m in e}); dressed = merge(look, festival) if festival else look
        looks[n] = look if unreadable(dressed) else dressed
        if e.get("parts"): looks[n]["parts"] = dict(e["parts"])
    return {"default": d["default"] if d["default"] in (*on, "current") else on[0], "userChoice": d["userChoice"] is True and (len(on) > 1 or d["default"] == "current"), "looks": looks}
