"""Hush night look (owner 19 Dec, "DESIGN APPROVED"): the new Hush screens, switch hushNight, ON by default since the owner asked for the new look everywhere (19 Dec); admin can turn it off. Look only, no data."""
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("hushNight", True); META["hushNight"] = ("hush", "vibeloop3", "normal", [])
