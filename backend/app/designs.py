"""App designs (owner, 29 Nov 2026): Stage and Aura, each switched on or off by the admin. Off for both = today's look.

Config key `designs` {stage, tiles, aura, default, userChoice} (owner 2 Dec: all four, i.e. today's look + 1 Stage, 2 Tiles, 3 Aura; default "current" = today's look) in the normal layers (preview, history and rollback come with them). The app gets
theme.designs {default, userChoice, looks}: only designs that are on; layout and colours both follow the look. A live festival theme is laid over a
look only where its text stays readable."""
import copy

NAMES = ("stage", "tiles", "aura", "saffron")   # owner 2 Dec: five designs = today's look + these four
DEFAULT = {"stage": False, "tiles": False, "aura": False, "saffron": False, "default": "current", "userChoice": True}   # owner: today's look stays the default


def _t(primary, secondary, accent, bg, surface, ink, nav, border, dark, radius="round", type=None, **kw):
    return {"primary": primary, "secondary": secondary, "accent": accent, "bg": bg, "surface": surface, "ink": ink, "navStyle": nav, "radius": radius, "density": "comfy", **({"type": type} if type else {}),
            "border": border, "dark": dark, **kw}


_D_STAGE = {"bg": "#06070D", "surface": "#14172A", "card": "#14172A", "ink": "#F5F6FC", "border": "#2A2F4A"}
_D_TILES = {"bg": "#0A0B10", "surface": "#181A24", "card": "#181A24", "ink": "#F4F5FA", "border": "#262B4A"}
_D_SAFFRON = {"bg": "#140D07", "surface": "#22170E", "card": "#22170E", "ink": "#FBF3EA", "border": "#3A2A1C"}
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
    "aura": {"social": _t("#4A3FD0", "#7B3FC4", "#C2408F", "#EEF0FB", "#FAFAFF", "#14122B", "pill", "#D5D6EE", _D_AURA, radius="round", type={"headingWeight": 600, "bodyWeight": 400, "scale": 0.97}, tertiary="#2B4FC0"),
             "chat": _t("#1F5F8B", "#0B7A78", "#19A79B", "#EAF4F8", "#FAFDFF", "#10202B", "pill", "#CFE0E8", {**_D_AURA, "bg": "#08141B", "surface": "#14252E", "card": "#14252E", "border": "#2C4450"}, radius="round", type={"headingWeight": 600, "bodyWeight": 400, "scale": 0.97})},
}


def validate(v) -> str | None:
    if v is None: return None
    if not isinstance(v, dict) or set(v) - set(DEFAULT): return f"designs has {', '.join(DEFAULT)} only"
    for k in (*NAMES, "userChoice"):
        if k in v and not isinstance(v[k], bool): return f"designs.{k} must be true/false"
    if "default" in v and v["default"] not in (*NAMES, "current"): return f"designs.default is current or one of {', '.join(NAMES)}"
    return None


# Looks are deep-copied, so a resolved cfg never shares nested dicts with the module-level LOOKS (vibeloop2 read).
def resolve(cfg: dict, festival: dict | None, merge, unreadable) -> dict | None:
    """What the app may use, or None for today's look."""
    d = {**DEFAULT, **(cfg or {})}; on = [n for n in NAMES if d[n] is True]
    if not on: return None
    looks = {}
    for n in on:
        look = merge(copy.deepcopy(LOOKS[n]), {}); dressed = merge(look, festival) if festival else look
        looks[n] = look if unreadable(dressed) else dressed
    return {"default": d["default"] if d["default"] in (*on, "current") else on[0], "userChoice": d["userChoice"] is True and (len(on) > 1 or d["default"] == "current"), "looks": looks}
