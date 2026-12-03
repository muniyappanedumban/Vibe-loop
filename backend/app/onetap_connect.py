"""The other app's server, as VibeLoop sees it. There is one implementation: none. Nothing here invents an order, a price or a state.
A real one is written when a partner gives a connection; it must be idempotent on `key` and able to say what became of one."""
from dataclasses import dataclass

APPS = {"food": "Food partner", "ride": "Ride partner"}   # ids; the names people see are admin settings (onetap.partners.<id>.name), these are the defaults


from . import config_resolver as _CR
_CR.BASE.setdefault("onetap", {"partners": {a: {"name": ""} for a in APPS}})   # admin: onetap.partners.<id>.name ("" = the default above)
_CR.TOP_KEYS.setdefault("onetap", dict)


def name_of(db, app: str) -> str:
    """The partner's name as the admin typed it (R111/R114: no outside brand in code)."""
    v = None
    if db is not None:      # not one of user_app's settings, so read from the layers themselves
        p = (_CR.resolve(db, None).get("onetap") or {}).get("partners"); p = p.get(app) if isinstance(p, dict) else None
        v = p.get("name") if isinstance(p, dict) else None
    return v.strip()[:40] if isinstance(v, str) and v.strip() else APPS[app]

class NotConnectedError(Exception):
    def __init__(self, app: str): self.app = app; super().__init__(f"{APPS[app]} isn't connected yet.")
class Refused(Exception):
    """The other app said no, in words for the person. Nothing was placed."""
class Changed(Exception):
    """The total isn't what the person agreed to. Nothing was placed."""
    def __init__(self, total_minor: int, currency: str): self.total_minor, self.currency = total_minor, currency; super().__init__("The total has changed. Please look at it again.")

@dataclass(frozen=True)
class Answer:
    ref: str; state: str; total_minor: int; currency: str; text: str

class NotConnected:
    connected = False
    def __init__(self, app: str): self.app = app
    def catalog(self, *_a, **_k): raise NotConnectedError(self.app)
    def quote(self, *_a, **_k): raise NotConnectedError(self.app)
    def place(self, *_a, **_k): raise NotConnectedError(self.app)
    def ask(self, *_a, **_k): raise NotConnectedError(self.app)
    def event(self, *_a, **_k): raise NotConnectedError(self.app)

def connector(app: str): return NotConnected(app)
