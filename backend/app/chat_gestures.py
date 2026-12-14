"""Owner, 15 Dec ("OK all", calls preview screens 9, 10 and 14): finger shortcuts in chats and comments. Each OFF.
  chatDoubleTap  double tap a message: a heart, when the person has not reacted yet (it never takes a reaction away)
  chatPullReply  pull a message or a Glow comment to the right to reply
Both only open what the buttons already do (POST /messages/{id}/react, the reply box), so there is no new address here: those check every request themselves.
A person's own choice: GET/PATCH /me/hush-settings doubleTap and pullReply (routes_hush_settings.py)."""
from .config_resolver import BASE
from .feature_registry import META

for _k in ("chatDoubleTap", "chatPullReply"):
    BASE["features"].setdefault(_k, False)
    META[_k] = ("hush", "vibeloop3", "normal", [])
