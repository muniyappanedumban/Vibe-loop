"""R21-font: server PDFs carry Noto fonts so Tamil / Hindi / Telugu chat lines are not empty boxes. No database needed."""
import re
from app import pdf_fonts
from app.lead_billing import export_bytes


def test_markup_wraps_each_script_run_and_escapes():
    m = pdf_fonts.markup("Hi <b>&</b> வணக்கம் நண்பா! नमस्ते హలో")
    assert "&lt;b&gt;&amp;&lt;/b&gt;" in m                       # user text never becomes markup
    assert '<font name="NotoSansTamil">வணக்கம் நண்பா! </font>' in m  # the space/punctuation stays with the run
    assert '<font name="NotoSansDevanagari">नमस्ते </font>' in m and '<font name="NotoSansTelugu">హలో</font>' in m


def test_pdf_embeds_the_noto_fonts_for_indian_text():
    pdf, mime = export_bytes("pdf", "Chat · வணக்கம்", ["When", "Who", "Message"], [["10:00", "Aanya", "வணக்கம் नमस्ते హలో & <ok>"]])
    assert mime == "application/pdf" and pdf.startswith(b"%PDF")
    names = set(re.findall(rb"/BaseFont\s*/(?:[A-Z]{6}\+)?([A-Za-z-]+)", pdf))
    for want in (b"NotoSans", b"NotoSansTamil", b"NotoSansDevanagari", b"NotoSansTelugu"):
        assert any(n.startswith(want) for n in names), (want, names)


def test_font_files_and_licence_are_shipped():
    import os
    d = pdf_fonts._DIR
    assert os.path.exists(os.path.join(d, "OFL.txt"))
    for n in ("NotoSans", *pdf_fonts.SCRIPTS): assert os.path.getsize(os.path.join(d, f"{n}-Regular.ttf")) > 50_000


def test_indic_text_is_shaped_when_harfbuzz_is_installed():
    """Owner 'yes harfbuzz' (1 Dec): with uharfbuzz present, reportlab shapes Devanagari/Telugu/Tamil, so conjuncts join."""
    import os, pytest
    hb = pytest.importorskip("uharfbuzz")
    from reportlab.pdfbase.ttfonts import TTFont
    from app import pdf_fonts
    for name in ("NotoSansDevanagari", "NotoSansTelugu"):
        f = TTFont(name + "_t", os.path.join(pdf_fonts._DIR, f"{name}-Regular.ttf")); assert getattr(f, "shapable", False), name
    font = hb.Font(hb.Face(hb.Blob.from_file_path(os.path.join(pdf_fonts._DIR, "NotoSansDevanagari-Regular.ttf"))))
    b = hb.Buffer(); b.add_str("क्षत्रिय"); b.guess_segment_properties(); hb.shape(font, b, {})
    assert len(b.glyph_infos) < len("क्षत्रिय")   # the conjuncts became joined glyphs

def test_every_pdf_style_joins_letters():
    """Reportlab shapes only when the style says so: without it vowel signs stand on the wrong side of their letter."""
    from app import pdf_fonts  # noqa: F401
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    assert ParagraphStyle("x").shaping == 1 and getSampleStyleSheet()["BodyText"].shaping == 1
