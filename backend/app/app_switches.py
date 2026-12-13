"""Switches for parts that live only in the app and have no server module of their own. All OFF until the admin turns them on."""
from .config_resolver import BASE

BASE["features"].setdefault("homeLayout", False)      # audit A/W9: the person's own home page: feed, grid or Loops first
BASE["features"].setdefault("docPreview", False)      # audit E/077: a chat file says what it is before it opens
BASE["features"].setdefault("postQr", False)      # owner 12 Dec (d): a post's own QR and link page; the in-app scanner also opens post and profile links
BASE["features"].setdefault("copyText", False)    # owner 12 Dec (d): long-press a caption or comment to copy its text
BASE["features"].setdefault("faceTagNudge", False)  # owner 12 Dec (c), owner yes: count faces on the phone only, offer to @tag; never identifies anyone
