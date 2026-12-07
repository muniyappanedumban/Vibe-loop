"""Admin Manager V2 layout switch (owner approved the preview, 7 Dec; tab vibeloop6). OFF by default: the old admin layout stays
until the owner switches it on. The admin app reads it from config base features, the same way as the Promos switch. Only the
layout changes: the pages, their permissions and the server rules stay as they are."""
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("adminLayoutV2", False)
META["adminLayoutV2"] = ("core", "vibeloop6", "normal", [])
