"""Hush night look (owner 19 Dec, "DESIGN APPROVED"): the new Hush screens, switch hushNight, OFF. Look only, no data."""
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("hushNight", False); META["hushNight"] = ("hush", "vibeloop3", "normal", [])
