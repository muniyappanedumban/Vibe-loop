"""ONE LIST 1554: words that make a paid or partner message read like a notice from LoopVib itself. One check for promotions and
Ads Manager creatives (vibeloop5). The text is normalised first, so look-alikes and hidden characters don't get round it."""
import re, unicodedata

# letters that look like Latin ones (Cyrillic/Greek), and digits used as letters
_LOOK = str.maketrans({"а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x", "і": "i", "ӏ": "l", "ο": "o", "ν": "v", "ι": "i", "β": "b",
                       "0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s", "|": "l"})
_BRANDS = ("vibeloop", "vibel00p", "loopvib", "l00pvib")   # searched with every non-letter removed: Vibe-Loop, V1be.Loop, V i b e L o o p…
_PHRASES = re.compile(
    r"\bofficial\s+(notice|message|update|announcement|team|alert)\b|\bsystem\s+(notice|message|alert|update)\b|\bsecurity\s+(alert|notice|warning|check)\b"
    r"|\byour\s+account\b|\baccount\s+(locked|blocked|limited|suspended|disabled)\b|\bverify\s+(your|now|account)\b|\bsuspend|\bpassword\b|\botp\b|\bkyc\b"
    r"|\b(sign|log)\s*in\s+to\b|\baction\s+required\b|\bpayment\s+failed\b|\brefund\s+(pending|issued|failed)\b"
    r"|\bsupport\s+team\b|\b(hush|glow)\s+(team|notice|support|alert|update)\b|\bteam\s+(vibe|hush|glow)\b|^\s*(hush|glow)\s*$", re.I | re.M)


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "")   # NFKD splits "í" into i + accent, so the accent drop below sees it (vibeloop5)
    s = "".join(ch for ch in s if unicodedata.category(ch) not in ("Cf", "Mn"))   # zero-width and format characters, accents
    return s.lower().translate(_LOOK)


def impersonates(*texts: str | None) -> str | None:
    """The first piece of our voice found in any of the texts, or None."""
    for t in texts:
        n = _norm(t or "")
        squashed = re.sub(r"[^a-z0-9]", "", n)
        if any(b in squashed for b in _BRANDS): return "LoopVib"
        if (m := _PHRASES.search(n)): return m.group(0).strip()
    return None
