"""Admin control of collapsible sections (owner 30 Nov): app-config `sections` = {screen: {sectionId: {shown?, open?}}}.

`shown: false` hides a section; `open` sets whether it starts open (the person's own choice on their device still wins).
Sections that hold Report, Block, child safety or Delete account can never be hidden: validation refuses it and resolve
drops it, so an old or hand-edited layer cannot hide them either. Mirrors mobile/src/lib/sectionsOpen.ts (SAFETY_SECTIONS,
SAFETY_WORDS); tests/test_sections_cfg.py keeps the two lists equal.
"""
import re

SAFETY_SECTIONS = {
    "Settings": ["account-security", "privacy-data"], "Trust": ["accounts", "report-hub"], "PrivacyDashboard": ["your-controls"],
    "HushSettings": ["account", "vibe-check"],
}
SAFETY_WORDS = re.compile(r"report|block|child|safety|delete")
_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")
MAX_SCREENS, MAX_PER_SCREEN = 200, 40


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
            if not isinstance(s, dict) or set(s) - {"shown", "open"} or any(not isinstance(x, bool) for x in s.values()):
                return f"sections.{screen}.{sid} has shown and open (true/false) only"
            if s.get("shown") is False and is_safety(screen, sid):
                return f"sections.{screen}.{sid} holds safety controls (report, block, child safety, delete) and can't be hidden"
    return None


def clean(v) -> dict:
    """What the app gets: only well-formed entries, and never a hidden safety section."""
    out: dict = {}
    if not isinstance(v, dict): return out
    for screen, secs in v.items():
        if not isinstance(screen, str) or not _NAME.match(screen) or not isinstance(secs, dict): continue
        for sid, s in secs.items():
            if not isinstance(sid, str) or not _NAME.match(sid) or not isinstance(s, dict): continue
            e = {k: s[k] for k in ("shown", "open") if isinstance(s.get(k), bool)}
            if e.get("shown") is False and is_safety(screen, sid): e.pop("shown")
            if e: out.setdefault(screen, {})[sid] = e
    return out
