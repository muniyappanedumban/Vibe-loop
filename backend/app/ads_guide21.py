"""R191 part 5: the guided 21-step way to make a campaign on the Ads website (web/src/guide21.ts). Only the switch lives here, OFF;
the guide walks the same form as Advanced and sends nothing of its own, so there is no route to protect."""
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("adworks.guide21", False)
META["adworks.guide21"] = ("glow", "vibeloop5", "normal", ["adsManager"])
