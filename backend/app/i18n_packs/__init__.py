"""Code-shipped language packs (vibeloop2, lexicon i18n). One JSON per scheduled language:
{"meta": {source: machine|native, reviewed, updatedAt, notes}, "strings": {key: text}}. Keys follow the agreed format
(name.<NewName>, nav.<Route>, ui.<area>.<key>); _catalog.json lists every key the app asks for.

Precedence: a pack is the floor. Anything set in the DB layer `lang:<code>` (admin translations, vibeloop3 ADMIN-1) wins.
meta.coverage = share of catalogue keys this language has, after merging, so the picker can say Full/Partial honestly."""
import json, os
from functools import lru_cache

_DIR = os.path.dirname(__file__)

@lru_cache(maxsize=1)
def catalog() -> list[str]:
    with open(os.path.join(_DIR, "_catalog.json"), encoding="utf-8") as f: c = json.load(f)
    # name.* (Lexicon names) are coined brand words that stay in Latin script in every language (vibeloop1 decision,
    # 2026-11-27), so they're "brand name", not "missing": coverage counts only translatable text (nav + actions).
    return c["nav"] + c["action"]

@lru_cache(maxsize=64)
def pack(code: str) -> dict:
    p = os.path.join(_DIR, f"{code}.json")
    if not code.isalpha() or not os.path.isfile(p): return {"meta": {}, "strings": {}}
    with open(p, encoding="utf-8") as f: return json.load(f)

def merged_strings(code: str, db_strings: dict) -> dict:
    """Pack strings under the DB layer's strings (DB wins)."""
    return {**pack(code)["strings"], **(db_strings or {})}

def meta_for(code: str, db_strings: dict | None = None) -> dict:
    if code == "en": return {"coverage": 1.0, "source": "native", "reviewed": True}
    keys = catalog(); have = merged_strings(code, db_strings or {})
    m = pack(code)["meta"]
    return {"coverage": round(sum(1 for k in keys if have.get(k)) / len(keys), 3), "source": m.get("source", "machine"),
            "reviewed": bool(m.get("reviewed", False)), "updatedAt": m.get("updatedAt")}
