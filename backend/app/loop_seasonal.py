"""Seasonal and festival Loop templates (gap L1610; tab vibeloop6). features.loopSeasonal, OFF by default.
No second festival calendar: while the admin's scheduled festival theme (EM-04-036 theme campaigns: name, start, end, zones) is live
for a person's zone, the app offers "<festival> special" as the first Loop template; when it ends, the template goes. Switch only."""
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("loopSeasonal", False)
META["loopSeasonal"] = ("glow", "vibeloop6", "normal", [])
