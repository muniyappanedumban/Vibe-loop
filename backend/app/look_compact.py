"""The 19 Dec compact look (owner boards in .coord/look_refs_19dec). features.lookCompact OFF: screens keep today's look.
Only a switch: admin turns it on for all, a test group or one person; each person can turn it off for themselves. No route."""
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("lookCompact", False); META["lookCompact"] = ("core", "vibeloop10", "low", [])
