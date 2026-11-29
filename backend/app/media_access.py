"""Who may read an uploaded file: the ONE place that decides. serve() and hls ask here; features add a rule, they don't edit serve().

access(db, m, name, viewer, link) → Access
  viewer  the signed-in user, or None (a suspended or signed-out token is None)
  link    Link(exp, sig, key): what the address carries; nothing in it is trusted until its signature is checked
  Access  ok       may read (the caller answers 404 otherwise: never say that a file exists)
          private  not for shared caches
          ttl      how long a bucket link may live; None = the bucket's default. A rule that can be taken back (a refund) sets it.
          store    False: no-store, nothing may keep a copy
Order: view-once and chat grants as before, then every registered rule. A rule returns None (not its file) or an Access. Every rule
is asked: one refusal beats every permission, and several permissions together are as strict as the strictest (vibeloop6's design). A rule that raises is a refusal. Held files and the scanner's link stay in serve(), before and around this."""
import logging
from collections import Counter
from contextlib import nullcontext
from dataclasses import dataclass
from typing import Callable
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M

log = logging.getLogger("vibeloop.media")

@dataclass(frozen=True)
class Link:
    exp: int | None = None; sig: str | None = None; key: str | None = None

@dataclass(frozen=True)
class Access:
    ok: bool; private: bool = True; ttl: int | None = None; store: bool = True

DENY = Access(False)
Rule = Callable[[Session, M.MediaFile, str, "M.User | None", Link], "Access | None"]
FAILED: Counter = Counter()      # rule name → how often it raised in this process
RULES: list[tuple[str, Rule]] = []

def rule(name: str):
    def deco(fn: Rule): RULES[:] = [*[r for r in RULES if r[0] != name], (name, fn)]; return fn
    return deco

def _rules() -> list[tuple[str, Rule]]:
    """The modules that hold rules are loaded here, so a rule can't be missing because nothing had imported it yet."""
    from . import paid_files  # noqa: F401
    return RULES

def special(db: Session, m: M.MediaFile, name: str, viewer, link: Link) -> Access | None:
    try: rules = _rules()
    except Exception: log.exception("file rules could not be loaded"); return DENY
    found: list[Access] = []
    for what, fn in rules:
        try:
            with (db.begin_nested() if db is not None else nullcontext()): a = fn(db, m, name, viewer, link)   # a failed query must not break the rest of the request
        except Exception: FAILED[what] += 1; log.exception("ALARM file rule %s failed %s time(s), now for %s: files stay closed", what, FAILED[what], m.id); return DENY
        if a is None: continue
        if not a.ok: return DENY
        found.append(a)
    if not found: return None
    ttls = [a.ttl for a in found if a.ttl is not None]
    return Access(True, any(a.private for a in found), min(ttls) if ttls else None, all(a.store for a in found))

def access(db: Session, m: M.MediaFile, name: str, viewer, link: Link) -> Access:
    from .routes_media import readable
    a = special(db, m, name, viewer, link)
    if a is not None and (not a.ok or not m.view_once): return a      # a refusal always counts; a permission never widens view-once
    private = m.view_once or (not m.public and db.scalar(select(M.MediaGrant.conv_id).where(M.MediaGrant.media_id == m.id).limit(1)) is not None)
    return Access(not private or readable(db, m, name, viewer, link.exp, link.sig), private)

def open_to_all(db: Session, m: M.MediaFile) -> bool:
    """Public, and no rule claims it (hls has no viewer, so a file with a rule is never served there)."""
    return bool(m.public and not m.view_once and special(db, m, "", None, Link()) is None)
