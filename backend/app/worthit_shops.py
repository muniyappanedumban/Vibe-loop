"""WorthIt "Find in a shop": a shop's own search page for a product's name. Only shown: the person buys there with their own account. No partner mark, nothing about the
person, and nothing but the name is put in. The list is Our Apps' (routes_app_family "shops": proposed, always approved by a second person); this file has its rules.
Checked when it is proposed, when it is approved and each time it is shown, so a row that came another way isn't shown."""
import re
from urllib.parse import quote
from fastapi import HTTPException

MARK = re.compile(r"(?i)[?&#](tag|affid|affExtParam\d*|aff_id|aff|ref|subid|partner|utm_[a-z]+)=")

def build(search: str, q: str) -> tuple[str, str]:
    """(url, host). The host must be the same whatever is searched for: {q} stands in the path or the query."""
    from .routes_worthit import clean, clean_url
    bad = HTTPException(400, "Enter the shop's search page with {q} once, after its name, and without a partner mark")
    parts = (search or "").split("{q}")
    if len(parts) != 2 or "#" in search or "{" in "".join(parts) or "/" not in parts[0][8:] or MARK.search(search): raise bad
    name = clean(q)
    if not 2 <= len(name) <= 120: raise bad
    url, host = clean_url(parts[0] + quote(name, safe="") + parts[1]); _, plain = clean_url(parts[0] + "x" + parts[1])
    if host != plain: raise bad
    return url, host

def search_address(search: str) -> None: build(search, "sample name")

def shops_for(shops: dict, name: str, here) -> list[dict]:
    """Only the ones that are on, here for this person and still allowed. A wrong row is left out, the others stay."""
    out = []
    for sid, s in sorted(shops.items(), key=lambda kv: (kv[1].get("order", 99), kv[0])):
        if s.get("enabled") is not True or not here(s): continue
        try: url, host = build(s.get("search") or "", name)
        except HTTPException: continue
        out.append({"id": sid, "name": s.get("name") or host, "host": host, "url": url})
    return out
