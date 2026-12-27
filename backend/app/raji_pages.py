"""RAJI opens any page of the menus by its name in the chat: "open my bookings", "where is the story archive", "gift cards kholo".
The list (data/raji_pages.json) is written from the app's own menus and gates by mobile/scripts/raji-pages.mjs. A page is offered only while every switch it needs is on for this person,
its side (Glow or Hush) is open and the admin has not closed the page; a missing switch counts as off. RAJI only offers a button: it opens nothing by itself, pays nothing, changes nothing.
Pages about paying and receipts are not in the list: raji_why and the payment rules answer those."""
import json
import re
from functools import lru_cache
from pathlib import Path

from sqlalchemy.orm import Session

from . import models as M

PAGES: dict[str, dict] = json.loads((Path(__file__).parent / "data" / "raji_pages.json").read_text())
ASK = re.compile(r"^(?:please\s|raji\s)?(?:open|go to|show(?: me)?|take me to|where (?:is|are)|i want to (?:see|open))\s(.{2,60})$|^(.{2,60})\s(?:kholo|dikhao|kahan hai|खोलो|दिखाओ|कहाँ है)$", re.I)


def bare(s: str) -> str:
    """A name as people type it: small letters, no signs, no "my" or "the" in front, no "page" behind."""
    s = " ".join(re.sub(r"[^\w\s]", " ", s.lower().replace("&", " and ").replace("’", "").replace("'", "")).split())
    return re.sub(r"\s(?:page|screen)$", "", re.sub(r"^(?:(?:all|my|mera|meri|the)\s)+(?=\S)", "", s))


@lru_cache(maxsize=1)
def names() -> dict[str, str]:
    out: dict[str, str] = {}
    for route, p in PAGES.items(): out.setdefault(bare(p["t"]), route)
    return out


def open_for(cfg: dict, route: str) -> bool:
    p, f = PAGES[route], cfg.get("features") or {}; side, _, key = (p.get("addon") or "").partition(".")
    return (all(any(f.get(k) is True for k in g.split("|")) for g in p["needs"]) and ((cfg.get("addons") or {}).get(side) or {}).get(key) is not False
            and (cfg.get("modules") or {}).get(p.get("side")) is not False and (cfg.get("screens") or {}).get(route) is not False)


def find(db: Session, u: M.User, text: str) -> dict | None:
    """{label, route, say} when the sentence names a page that is open for this person, else None and RAJI goes on as before."""
    text = text.strip(" .!?"); m = ASK.match(text); asked = (m[1] or m[2]) if m else text if 2 <= len(text.split()) <= 7 else ""      # one word alone may mean anything
    route = names().get(bare(asked)) if asked else None
    if not route: return None
    from .config_resolver import resolve
    from .feature_registry import CLIENT
    if not open_for(resolve(db, u, client=CLIENT.get()), route): return None
    t = PAGES[route]["t"]; return {"label": f"Open {t}", "route": route, "say": f"Open {t}?"}
