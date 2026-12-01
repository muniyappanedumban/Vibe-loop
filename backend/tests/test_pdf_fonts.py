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
