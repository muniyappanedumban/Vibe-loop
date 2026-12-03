"""Switches for parts that live only in the app and have no server module of their own. All OFF until the admin turns them on."""
from .config_resolver import BASE

BASE["features"].setdefault("homeLayout", False)      # audit A/W9: the person's own home page: feed, grid or Loops first
BASE["features"].setdefault("docPreview", False)      # audit E/077: a chat file says what it is before it opens
