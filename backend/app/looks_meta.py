"""Registry rows (feature_registry.META) for look switches that had none (vibeloop7's admin-switch audit, 5 Dec). Defaults are NOT changed here.
Pure looks also get a per-person off (feature_center.USER_OFF): each person may turn the look off for themselves; the admin still decides on/off.
rewardSkin is a game reward a lawyer checks first (post_upgrade.KEEP_OFF): registered, no per-person rule."""
from .feature_registry import META
from .feature_center import USER_OFF
from .config_resolver import BASE

_LOOKS = {
    "lookRecipes": ("glow", []), "magicLooks": ("glow", ["lookRecipes"]), "placeLooks": ("glow", ["magicLooks"]), "snapLooks": ("hush", ["lookRecipes"]),
    "typingThemes": ("hush", []), "appIcons": ("core", []),
}
for _k, (_mod, _deps) in _LOOKS.items():
    META.setdefault(_k, (_mod, "vibeloop2" if _k == "placeLooks" else "vibeloop6", "normal", _deps))
USER_OFF.update(k for k in _LOOKS if k != "appIcons")      # the app's icon is chosen on the phone already; the rest are looks inside the app
META.setdefault("rewardSkin", ("glow", "vibeloop6", "money", ["gameRewards"]))   # a reward: treated like money

# BubbleMoji gallery is already released: ON by default, admin and per-person can turn it off (vibeloop7 admin sweep, 5 Dec).
BASE["features"].setdefault("bubbleMojiGallery", True); META["bubbleMojiGallery"] = ("hush", "vibeloop6", "normal", [])
USER_OFF.add("bubbleMojiGallery")
