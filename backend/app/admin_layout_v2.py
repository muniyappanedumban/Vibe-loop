"""Admin Manager V2 layout switch (owner approved the preview, 7 Dec; tab vibeloop6). OFF by default: the old admin layout stays
until the owner switches it on. The admin app reads it from config base features, the same way as the Promos switch. Only the
layout changes: the pages, their permissions and the server rules stay as they are."""
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("adminLayoutV2", False)
META["adminLayoutV2"] = ("core", "vibeloop6", "normal", [])

# Owner decision 34 (12 Dec): the 20 numbered sidebar sections (admin/src/adminSections.ts). OFF by default; layout only.
BASE["features"]["adminNav20"] = True   # owner approved the numbered sidebar on 12 Dec (redesign preview, decision 1); an admin can still switch it off
META["adminNav20"] = ("core", "vibeloop5", "normal", [])
