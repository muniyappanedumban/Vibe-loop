"""Open-licence Noto fonts for server PDFs (owner OK, R21-font, 1 Dec 2026). SIL OFL 1.1 — see assets/fonts/OFL.txt.

reportlab's built-in Helvetica has no Indian-script glyphs. Here every run of Tamil, Devanagari or Telugu text is wrapped
in that script's Noto font and everything else uses Noto Sans. When `uharfbuzz` is installed reportlab also shapes the
text (conjuncts, vowel signs); without it the glyphs are present but some conjuncts show in their simple form.
"""
import os, re
from xml.sax.saxutils import escape

_DIR = os.path.join(os.path.dirname(__file__), "assets", "fonts")
BASE = "NotoSans"
SCRIPTS = {"NotoSansTamil": (0x0B80, 0x0BFF), "NotoSansDevanagari": (0x0900, 0x097F), "NotoSansTelugu": (0x0C00, 0x0C7F)}
_ready: bool | None = None

try:      # reportlab joins letters only for a style that asks; without it a Tamil or Hindi vowel sign stands on the wrong side of its letter
    from reportlab.lib.styles import ParagraphStyle
    ParagraphStyle.defaults["shaping"] = 1
except Exception: pass


def ready() -> bool:
    """Register the fonts once. False (and the caller keeps reportlab's default font) if a file is missing."""
    global _ready
    if _ready is None:
        try:
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.ttfonts import TTFont
            for name in (BASE, *SCRIPTS):
                if name not in pdfmetrics.getRegisteredFontNames():
                    pdfmetrics.registerFont(TTFont(name, os.path.join(_DIR, f"{name}-Regular.ttf")))
            _ready = True
        except Exception:
            _ready = False
    return _ready


def _font_for(ch: str) -> str | None:
    o = ord(ch)
    for name, (lo, hi) in SCRIPTS.items():
        if lo <= o <= hi: return name
    return None


def markup(text: str) -> str:
    """Escape `text` for a reportlab Paragraph and wrap each Indian-script run in its Noto font."""
    if not ready(): return escape(text)
    out, run, cur = [], [], None
    def flush():
        if not run: return
        s = escape("".join(run))
        out.append(f'<font name="{cur}">{s}</font>' if cur else s); run.clear()
    for ch in text:
        f = _font_for(ch)
        # spaces and punctuation stay inside the current run so words are not split
        if f != cur and not (f is None and cur and not ch.isalnum()):
            flush(); cur = f
        run.append(ch)
    flush()
    return "".join(out)
