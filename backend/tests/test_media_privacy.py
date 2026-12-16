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


def _turned_photo(t, size=(64, 32)):
    """A photo stored turned, as phones do: red at the top left corner once it stands upright."""
    from PIL import Image, ImageOps
    from app.media_privacy import keep_turn
    up = Image.new("RGB", size, "blue"); up.paste("red", (0, 0, size[0] // 2, size[1] // 2))
    back = {3: "ROTATE_180", 6: "ROTATE_90", 8: "ROTATE_270", 2: "FLIP_LEFT_RIGHT", 4: "FLIP_TOP_BOTTOM", 5: "TRANSPOSE", 7: "TRANSVERSE"}[t]
    b = io.BytesIO(); up.transpose(getattr(Image.Transpose, back)).save(b, "JPEG", quality=95); src = keep_turn(b.getvalue(), t)
    shown = ImageOps.exif_transpose(Image.open(io.BytesIO(src))).size
    assert shown == size
    return src


def _stands(b, size=(64, 32)):
    from PIL import Image
    im = Image.open(io.BytesIO(b)).convert("RGB"); r, g, bl = im.getpixel((4, 4)); far = im.getpixel((size[0] - 4, size[1] - 4))
    return im.size == size and r > 200 and bl < 60 and far[2] > 200 and far[0] < 60


def test_an_uploaded_photo_is_never_on_its_head(client, riya):
    for t in (2, 3, 4, 5, 6, 7, 8):
        r = client.post("/media", headers=riya, files={"file": ("p.jpg", _turned_photo(t), "image/jpeg")}); assert r.status_code == 200, r.text
        got = client.get(r.json()["url"], headers=riya).content
        assert _stands(got), t
        assert b"Exif" not in got, t


def test_a_photo_that_cant_be_turned_here_keeps_its_note(monkeypatch):
    from app import media_privacy as P
    monkeypatch.setattr(P, "_MAX_TURN", 1)
    src = _turned_photo(6); out = P.upright(strip_jpeg(src), 6)
    assert P._turned(out) == 6 and P._turned(strip_jpeg(src)) == 1


def test_a_photo_that_cannot_be_walked_is_drawn_again_without_its_place(monkeypatch):
    from PIL import Image
    from app import media_privacy as MP
    im = Image.new("RGB", (8, 6), (200, 30, 30)); ex = im.getexif(); ex[0x010E] = "GPS-12.9716N"; b = io.BytesIO(); im.save(b, "JPEG", exif=ex)
    assert b"GPS-12.97" in b.getvalue()
    def broken(_): raise ValueError("cut short")
    monkeypatch.setattr(MP, "strip_jpeg", broken); out = MP.strip_image(b.getvalue(), "image/jpeg")
    assert b"GPS-12.97" not in out; got = Image.open(io.BytesIO(out)); assert got.size == (8, 6)
    assert MP.strip_image(b"not a picture", "image/jpeg") == b"not a picture"
