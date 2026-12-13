"""What a closed side (Glow or Hush) takes with it where no address tells: search results and live frames. Addresses are closed in middleware.MODULE_MORE."""
from __future__ import annotations

import functools


def side_off(db, u, side: str) -> bool:
    """For what doesn't come in by an address: live frames and pushes."""
    from .config_resolver import resolve
    from .v2common import stop_row
    return resolve(db, u)["modules"].get(side) is not True or bool(stop_row(db, side))


FOUND = {**dict.fromkeys(("posts", "flicks", "blinks", "audio", "hashtags", "tags", "tag", "loops"), "social"), **dict.fromkeys(("groups", "hoods", "hood"), "chat")}


def search_follows(fn):
    """Search is shared, what it finds is not: posts, tags and loops go with Glow, local groups with Hush. People always stay."""
    @functools.wraps(fn)
    def run(*a, **kw):
        out = fn(*a, **kw)
        from .config_resolver import resolve
        m = resolve(kw["db"], kw["u"])["modules"]; off = {k for k, side in FOUND.items() if m.get(side) is not True}
        if not off: return out
        keep = lambda xs: [x for x in xs if not (isinstance(x, dict) and (x.get("type") in off or x.get("kind") in off))]      # noqa: E731
        if isinstance(out, list): return keep(out)
        trim = lambda d: {k: ([] if k in off else keep(v)) if isinstance(v, list) else v for k, v in d.items()}      # noqa: E731
        return {**trim(out), **({"results": trim(out["results"])} if isinstance(out.get("results"), dict) else {})}
    return run
