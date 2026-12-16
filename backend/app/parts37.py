"""The switches of the owner's 37 parts (preview of 16 Dec, "OK all"; release 23) that live in Create, Read and save, Chat, Creators and Ads. All OFF.
The parts themselves sit where they belong: studio_jobs (videoColour, moodSplit, fileChange).
Photo light, slides, posters and the camera are worked out on the phone, so here they are only a switch. Every person also has their own on and off (New parts)."""
from . import feature_center as _FC
from .config_resolver import BASE
from .feature_registry import META

SWITCHES = {      # key: (side, risk, what else must be on)
    "photoLight": ("glow", "normal", []), "videoColour": ("glow", "normal", ["studioJobs"]), "proCamera": ("glow", "normal", ["makeCamera"]), "swipeSplit": ("glow", "normal", []), "moodSplit": ("glow", "normal", ["studioJobs"]),
    "fileChange": ("glow", "normal", ["studioJobs"]), "birthdayNumber": ("glow", "normal", ["photoMaker"]), "sideBySide": ("glow", "normal", ["designMaker"]),
    }
for _k, (_side, _risk, _need) in SWITCHES.items(): BASE["features"].setdefault(_k, False); META[_k] = (_side, "vibeloop10", _risk, _need)
_FC.USER_OFF |= set(SWITCHES)
