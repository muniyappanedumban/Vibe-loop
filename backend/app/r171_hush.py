"""R171 Hush redesign (vibeloop2): server switches for app-only parts of the redesign, so the admin turns them on and off (all OFF).
  callsHub   the Ring Log's top: call link, plan a call, favourites (pinned 1:1 chats); no new server route"""
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("callsHub", False); META["callsHub"] = ("hush", "vibeloop2", "normal", [])
