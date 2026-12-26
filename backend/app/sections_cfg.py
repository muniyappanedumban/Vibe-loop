"""Admin control of collapsible sections (owner 30 Nov): app-config `sections` = {screen: {sectionId: {shown?, open?}}}.

`shown: false` hides a section; `open` sets whether it starts open (the person's own choice on their device still wins).
`forced: true` (owner R26 "admin mandatory sections", vibeloop1 1 Dec) = always shown and open, the person can't hide or collapse it.
Only where the admin sets it: safety sections are never HIDDEN but stay foldable (vibeloop1 decision (A); a folded section is one tap away).
Sections that hold Report, Block, child safety, Delete account, or a person's own privacy, devices or sign-out
controls can never be hidden (vibeloop5 C1, owner spec §14 "privacy preferences enforced"): validation refuses it and resolve
drops it, so an old or hand-edited layer cannot hide them either. Mirrors mobile/src/lib/sectionsOpen.ts (SAFETY_SECTIONS,
SAFETY_WORDS); tests/test_sections_cfg.py keeps the two lists equal.
Hiding a section only removes the app's entry point; the routes still work. It is not a security boundary.
"""
import re

SAFETY_SECTIONS = {
    "Settings": ["account-security", "privacy-data"], "Trust": ["accounts", "report-hub"], "PrivacyDashboard": ["your-controls"],
    "HushSettings": ["account", "vibe-check", "more"], "ChatMe": ["privacy", "accounts"], "EditProfile": ["lastseen"], "ChatInfo": ["controls"],
    "HushCalls": ["who-can-call"], "SettingsHub": ["settings", "help-safety"],
}
# Word match on purpose over-protects: "design", "signature" or "accounting" also count and can't be hidden (fails closed).
SAFETY_WORDS = re.compile(r"report|block|child|safety|delete|privacy|device|security|sign|account|who-can|guard", re.I)
_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")
MAX_SCREENS, MAX_PER_SCREEN = 200, 40
# Staff move sections (pos) and put their own between them (own); drawn only while features.sectionsBuild is on (27 Dec, OFF). A safety section can be moved, never hidden.
OWN_ID, MOST_OWN, _SLUG, _OWN = re.compile(r"^own-[0-9]{1,6}$"), 6, re.compile(r"^[a-z0-9][a-z0-9-]{0,79}$"), {"title": 60, "text": 600, "button": 40}


def _own_wrong(o) -> str | None:
    if not isinstance(o, dict) or set(o) - {*_OWN, "page"}: return "has title, text, button and page only"
    for k, most in _OWN.items():
        w = o.get(k, {})
        if not isinstance(w, dict) or set(w) - {"en", "ta", "hi"} or any(not isinstance(x, str) or len(x) > most for x in w.values()): return f"{k}: words in en, ta, hi, at most {most} letters"
    if not (o.get("title") or {}).get("en", "").strip(): return "needs an English title"
    if "page" in o and not (isinstance(o["page"], str) and _SLUG.match(o["page"])): return "page is the address of a page from Page Studio"
    if bool((o.get("button") or {}).get("en", "").strip()) != ("page" in o): return "a button needs its words and a page"
    return None


def _pos(v) -> bool: return isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= 99


def is_safety(screen: str, sid: str) -> bool:
    return sid in SAFETY_SECTIONS.get(screen, []) or bool(SAFETY_WORDS.search(sid))


def validate(v) -> str | None:
    if v is None: return None
    if not isinstance(v, dict) or len(v) > MAX_SCREENS: return f"sections maps screens to sections (at most {MAX_SCREENS} screens)"
    for screen, secs in v.items():
        if not isinstance(screen, str) or not _NAME.match(screen): return "Section screen names are letters, digits, - and _ (≤64)"
        if not isinstance(secs, dict) or len(secs) > MAX_PER_SCREEN: return f"sections.{screen} maps section ids to settings (at most {MAX_PER_SCREEN})"
        for sid, s in secs.items():
            if not isinstance(sid, str) or not _NAME.match(sid): return "Section ids are letters, digits, - and _ (≤64)"
            if not isinstance(s, dict) or set(s) - {"shown", "open", "forced", "pos", "own"} or any(not isinstance(x, bool) for k, x in s.items() if k not in ("pos", "own")):
                return f"sections.{screen}.{sid} has shown, open and forced (true/false), a place and own words only"
            if "pos" in s and not _pos(s["pos"]): return f"sections.{screen}.{sid}: the place is a number from 1 to 99"
            if "own" in s and not OWN_ID.match(sid): return f"sections.{screen}.{sid}: an own section is named own-1, own-2 and so on"
            if "own" in s and (why := _own_wrong(s["own"])): return f"sections.{screen}.{sid} {why}"
            if s.get("forced") is True and s.get("shown") is False:
                return f"sections.{screen}.{sid}: a forced section is always shown (forced and shown: false contradict)"
            if s.get("shown") is False and is_safety(screen, sid):
                return f"sections.{screen}.{sid} holds safety controls (report, block, child safety, delete) and can't be hidden"
        if sum(isinstance(s, dict) and "own" in s for s in secs.values()) > MOST_OWN: return f"sections.{screen}: at most {MOST_OWN} own sections on one page"
    return None


def clean(v) -> dict:
    """What the app gets: only well-formed entries, and never a hidden safety section."""
    out: dict = {}
    if not isinstance(v, dict): return out
    for screen, secs in v.items():
        if not isinstance(screen, str) or not _NAME.match(screen) or not isinstance(secs, dict): continue
        for sid, s in secs.items():
            if not isinstance(sid, str) or not _NAME.match(sid) or not isinstance(s, dict): continue
            e = {k: s[k] for k in ("shown", "open", "forced") if isinstance(s.get(k), bool)}
            if e.get("shown") is False and is_safety(screen, sid): e.pop("shown")
            if e.get("forced") is True: e.pop("shown", None); e["open"] = True       # forced: always shown and open
            elif "forced" in e: e.pop("forced")
            if _pos(s.get("pos")): e["pos"] = s["pos"]
            if "own" in s and OWN_ID.match(sid) and not _own_wrong(s["own"]): e["own"] = s["own"]
            if e: out.setdefault(screen, {})[sid] = e
    return out
