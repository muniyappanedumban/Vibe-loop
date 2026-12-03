"""R155: what an admin sets for each module that runs on shared sessions (loop_sessions.py). The module itself is OFF until features.<key> is on."""
from ..loop_modules import MODULES
def _s(path, label, type, default, help="", **kw):
    return {"path": path, "module": "glow", "label": label, "type": type, "default": default, "enforced": True, "help": help, **kw}

SESSION_MODULES = ("skillSwap",)      # a module is added here when its screens are built

SETTINGS: list[dict] = []
for _k in SESSION_MODULES:
    _n, _p = MODULES[_k][0], f"addons.glow.{_k}Session"
    SETTINGS += [
        _s(_p + "Video", f"{_n}: video sessions", "bool", True), _s(_p + "Audio", f"{_n}: audio sessions", "bool", True),
        _s(_p + "InPerson", f"{_n}: sessions in person", "bool", False, "Strangers can meet. Adults only; the place is shown only to people who were accepted."),
        _s(_p + "Minutes", f"{_n}: longest session (minutes)", "int", 120, min=15, max=480),
        _s(_p + "People", f"{_n}: most people in a session", "int", 20, min=1, max=200),
        _s(_p + "Verified", f"{_n}: only verified people publish in Glow", "bool", False),
        _s(_p + "Review", f"{_n}: staff approve public sessions first", "bool", True),
    ]
