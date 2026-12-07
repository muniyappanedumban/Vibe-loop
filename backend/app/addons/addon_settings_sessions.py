"""R155: what an admin sets for each module that runs on shared sessions (loop_sessions.py). ON/OFF, people, places, plans and functions are in the Feature Control Centre (feature_center.py)."""
from ..loop_modules import MODULES, POST_MODULES, SESSION_MODULES
def _s(path, label, type, default, **kw):
    return {"path": path, "module": "glow", "label": label, "type": type, "default": default, "enforced": True, "help": "", **kw}

SETTINGS: list[dict] = []
for _k in SESSION_MODULES:
    _n, _p = MODULES[_k][0], f"addons.glow.{_k}Session"
    SETTINGS += [
        _s(_p + "Minutes", f"{_n}: longest session (minutes)", "int", 120, min=15, max=480),
        _s(_p + "People", f"{_n}: most people in a session", "int", 20, min=1, max=200),
    ]
SETTINGS += [_s(f"addons.glow.{_k}PostDays", f"{MODULES[_k][0]}: days a post stays open", "int", 30, min=1, max=180) for _k in POST_MODULES]
