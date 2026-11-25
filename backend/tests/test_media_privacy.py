"""Uploaded photos lose EXIF/GPS/XMP before storage; pixels stay byte-identical."""
import io, struct
from app.media_privacy import strip_jpeg, strip_png, strip_webp


def jpeg_with_exif():
    soi, eoi = b"\xff\xd8", b"\xff\xd9"
    exif = b"Exif\x00\x00" + b"GPS-12.9716N-77.5946E" * 4
    app1 = b"\xff\xe1" + struct.pack(">H", len(exif) + 2) + exif
    app0 = b"\xff\xe0" + struct.pack(">H", 16) + b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    sos = b"\xff\xda" + struct.pack(">H", 8) + b"\x01\x01\x00\x00\x3f\x00" + b"PIXELDATA"
    return soi + app0 + app1 + sos + eoi


def test_jpeg_exif_removed_pixels_kept():
    src = jpeg_with_exif(); out = strip_jpeg(src)
    assert b"GPS-12.97" not in out and b"Exif" not in out and b"JFIF" in out and out.endswith(b"PIXELDATA\xff\xd9")


def test_png_text_chunks_removed():
    def chunk(t, d): return struct.pack(">I", len(d)) + t + d + b"\x00\x00\x00\x00"
    src = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", b"x" * 13) + chunk(b"tEXt", b"Location\x0012.97,77.59") + chunk(b"eXIf", b"gps") + chunk(b"IDAT", b"pix") + chunk(b"IEND", b"")
    out = strip_png(src)
    assert b"Location" not in out and b"eXIf" not in out and b"IDAT" in out and b"IEND" in out


def test_webp_exif_removed():
    def ch(t, d): return t + struct.pack("<I", len(d)) + d + (b"\x00" if len(d) & 1 else b"")
    body = b"WEBP" + ch(b"VP8X", bytes([0x0C]) + b"\x00" * 9) + ch(b"VP8 ", b"pix!") + ch(b"EXIF", b"GPS12.97")
    out = strip_webp(b"RIFF" + struct.pack("<I", len(body)) + body)
    assert b"GPS12.97" not in out and out[20] & 0x0C == 0 and b"VP8 " in out


def test_upload_endpoint_strips(client, riya):
    r = client.post("/media", headers=riya, files={"file": ("p.jpg", jpeg_with_exif(), "image/jpeg")})
    assert r.status_code == 200, r.text
    url = r.json()["url"]
    got = client.get(url, headers=riya).content
    assert b"GPS-12.97" not in got and got.endswith(b"PIXELDATA\xff\xd9")
