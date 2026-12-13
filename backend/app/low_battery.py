"""Low-battery mode (owner yes, 13 Dec; the package was approved on 12 Dec). features.lowBatteryMode is OFF by default.
The person's own choice is settings.lowBattery: off | on | auto (auto = the app turns it on when the phone's battery is low). The default is auto, so
turning the admin switch on makes the mode follow the battery for everyone who has not chosen otherwise.
The server only keeps the choice and the admin switch; what the mode does (fewer animations, no autoplay, slower refresh) is the app's part (vibeloop2)."""
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("lowBatteryMode", False)
META["lowBatteryMode"] = ("core", "vibeloop5", "normal", [])
