"""One site, two addresses (the LoopVib rename): HOST_ALIASES="old=new,old=new", from the deploy's .env. A pair with an empty side is ignored."""
import os


def pairs() -> list[tuple[str, str]]:
    out = [tuple(h.strip().lower() for h in p.split("=", 1)) for p in os.environ.get("HOST_ALIASES", "").split(",") if "=" in p]
    return [(a, b) for a, b in out if a and b and a != b]


def same_site(a: str | None, b: str | None) -> bool:
    """Both names are the same site: equal, or the two sides of one pair. An empty name never matches."""
    return bool(a and b) and (a == b or (a, b) in pairs() or (b, a) in pairs())
