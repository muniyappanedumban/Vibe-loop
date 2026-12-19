"""The 19 Dec compact look (owner boards in .coord/look_refs_19dec). features.lookCompact OFF: screens keep today's look.
Only a switch: admin turns it on for all, a test group or one person; each person can turn it off for themselves. No route."""
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("lookCompact", False); META["lookCompact"] = ("core", "vibeloop10", "low", [])

# Creative Studio (owner 19 Dec): one design editor for every size (Post, Story and Blink, Square, Cover). OFF; needs the Design maker.
BASE["features"].setdefault("designSizes", False); META["designSizes"] = ("core", "vibeloop10", "low", ["designMaker"])

# My buttons (owner 20 Dec): each person hides buttons they never use; must-haves stay (button_rules.py). OFF.
BASE["features"].setdefault("myButtons", False); META["myButtons"] = ("core", "vibeloop10", "low", [])

# Help spelling (owner 20 Dec): when no help page fits, RAJI fixes misspelt words against the help pages' own words (free, on the server) and tries once more. OFF.
BASE["features"].setdefault("helpSpelling", False); META["helpSpelling"] = ("core", "vibeloop10", "low", [])
