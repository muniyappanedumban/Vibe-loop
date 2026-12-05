"""L1373: burned-in subtitles pick the font of the line's script; a script whose font isn't installed, or a shaped script when FFmpeg
can't shape, isn't burned in (the subtitle side file keeps it). Pure: no database, no FFmpeg."""
import os
from app import timeline_render as T

SAMPLES = {"ta": "வணக்கம்", "hi": "नमस्ते", "te": "నమస్కారం", "bn": "নমস্কার", "gu": "નમસ્તે", "pa": "ਸਤਿ ਸ੍ਰੀ", "kn": "ನಮಸ್ಕಾರ",
           "ml": "നമസ്കാരം", "or": "ନମସ୍କାର", "sat": "ᱥᱟᱱᱛᱟᱲᱤ", "mni": "ꯃꯤꯇꯩ", "ur": "اردو"}


def test_every_script_has_its_own_font_or_none():
    fonts = {k: T.font_for(v) for k, v in SAMPLES.items()}
    for k, f in fonts.items():
        assert f is None or os.path.exists(f), k
    assert fonts["ta"].endswith("NotoSansTamil-Regular.ttf") and fonts["hi"].endswith("NotoSansDevanagari-Regular.ttf")
    assert len({f for f in fonts.values() if f}) == sum(1 for f in fonts.values() if f)      # no two scripts share a font
    assert T.font_for("hello").endswith(T.DEFAULT_FONT) and not T.shaped("hello")


def test_a_line_without_its_font_or_shaping_is_not_burned():
    w = lambda s: "f"
    assert [x["row"] for x in T.caption_lines([{"text": "नमस्ते", "alt": "namaste"}], w, shape=False)] == [1]     # only the Latin line
    assert len(T.caption_lines([{"text": "नमस्ते", "alt": "namaste"}], w, shape=True)) == 2
    missing = [k for k, v in SAMPLES.items() if T.font_for(v) is None]
    for k in missing: assert T.caption_lines([{"text": SAMPLES[k]}], w) == [], k


def test_skipped_lines_are_counted():
    w = lambda s: "/tmp/x.txt"; sk = []
    T.caption_lines([{"text": "नमस्ते", "alt": "namaste"}], w, shape=False, skipped=sk)
    assert sk == ["नमस्ते"]


def test_a_line_in_two_indian_scripts_is_skipped():
    w = lambda s: "/tmp/x.txt"; sk = []
    assert T.caption_lines([{"text": "नमस्ते வணக்கம்"}], w, skipped=sk) == [] and len(sk) == 1


def test_urdu_needs_bidi_too():
    w = lambda s: "/tmp/x.txt"; sk = []
    assert T.caption_lines([{"text": "سلام دوستو"}], w, shape=True, bidi=False, skipped=sk) == [] and len(sk) == 1
    assert T.can_bidi("/nonexistent/ffmpeg") is False


def test_no_captions_counts_nothing_and_does_not_crash():
    """Second read: a timeline with no captions (None or []) must not crash where drawtext is missing."""
    assert T.all_lines(None) == [] and T.all_lines([]) == []
    assert T.all_lines([{"text": "a", "alt": "b"}, {"text": " "}]) == ["a", "b"]
