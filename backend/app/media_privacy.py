"""Strip hidden metadata (EXIF incl. GPS location, XMP, IPTC, camera serials, text chunks) from uploaded photos and
videos before they are stored, so a shared photo never reveals where it was taken (v7 §14 media, §35.3).

Images are handled losslessly in pure Python. Pixels are never re-encoded: only metadata blocks are dropped.
  JPEG: APP1 (EXIF/XMP), APP12, APP13 (IPTC/Photoshop) and COM segments are removed. The image data is unchanged, so
        the EXIF orientation tag is lost too; phones apply orientation to pixels on export in most cases.
  PNG:  eXIf, tEXt, iTXt, zTXt and tIME chunks are removed.
  WebP: EXIF and XMP chunks are removed and the VP8X flags are updated.
  GIF:  left as is (no location metadata).
Videos: `ffmpeg -map_metadata -1 -c copy` (stream copy, no re-encode) when ffmpeg is installed. It drops ©xyz/location
and creation metadata. Without ffmpeg the video is kept unchanged, and that is logged.
"""
import logging, os, shutil, struct, subprocess, tempfile

log = logging.getLogger("vibeloop")
_JPEG_DROP = {0xE1, 0xEC, 0xED, 0xFE}           # APP1, APP12, APP13, COM
_PNG_DROP = {b"eXIf", b"tEXt", b"iTXt", b"zTXt", b"tIME"}


def strip_jpeg(b: bytes) -> bytes:
    if not b.startswith(b"\xff\xd8"): return b
    out, i, n = bytearray(b"\xff\xd8"), 2, len(b)
    while i + 4 <= n:
        if b[i] != 0xFF: return b                   # unexpected layout: keep the original rather than risk damage
        m = b[i + 1]
        if m == 0xDA:                               # start of scan: the rest is image data
            out += b[i:]; return bytes(out)
        if m in (0xD8, 0x01) or 0xD0 <= m <= 0xD7:  # markers without a length
            out += b[i:i + 2]; i += 2; continue
        ln = struct.unpack(">H", b[i + 2:i + 4])[0]
        if m not in _JPEG_DROP: out += b[i:i + 2 + ln]
        i += 2 + ln
    return b


def strip_png(b: bytes) -> bytes:
    sig = b"\x89PNG\r\n\x1a\n"
    if not b.startswith(sig): return b
    out, i = bytearray(sig), 8
    while i + 12 <= len(b):
        ln = struct.unpack(">I", b[i:i + 4])[0]; typ = b[i + 4:i + 8]; end = i + 12 + ln
        if end > len(b): return b
        if typ not in _PNG_DROP: out += b[i:end]
        i = end
        if typ == b"IEND": break
    return bytes(out)


def strip_webp(b: bytes) -> bytes:
    if not (b[:4] == b"RIFF" and b[8:12] == b"WEBP"): return b
    chunks, i = [], 12
    while i + 8 <= len(b):
        typ = b[i:i + 4]; ln = struct.unpack("<I", b[i + 4:i + 8])[0]; end = i + 8 + ln + (ln & 1)
        if end > len(b): return b
        if typ not in (b"EXIF", b"XMP "): chunks.append(bytearray(b[i:end]))
        i = end
    for c in chunks:
        if c[:4] == b"VP8X": c[8] &= ~0x0C & 0xFF    # clear EXIF (0x08) and XMP (0x04) flags
    body = b"WEBP" + b"".join(bytes(c) for c in chunks)
    return b"RIFF" + struct.pack("<I", len(body)) + body


def strip_image(data: bytes, mime: str) -> bytes:
    try:
        if mime == "image/jpeg": return strip_jpeg(data)
        if mime == "image/png": return strip_png(data)
        if mime == "image/webp": return strip_webp(data)
    except Exception as e:                         # never fail an upload over metadata; keep and log
        log.warning("metadata strip failed (%s)", type(e).__name__)
    return data


def strip_file(path: str, mime: str) -> bool:
    """Strip in place. True when the file changed."""
    if mime.startswith("image/"):
        with open(path, "rb") as f: data = f.read()
        clean = strip_image(data, mime)
        if clean != data:
            tmp = path + ".clean"
            with open(tmp, "wb") as f: f.write(clean)
            os.replace(tmp, path)                  # atomic: a concurrent reader sees the old or the new file, never half
            return True
        return False
    if mime.startswith("video/") and shutil.which("ffmpeg"):
        fd, tmp = tempfile.mkstemp(suffix=os.path.splitext(path)[1], dir=os.path.dirname(path)); os.close(fd)
        try:
            r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, "-map", "0", "-map_metadata", "-1", "-map_chapters", "-1",
                                "-c", "copy", "-movflags", "+faststart", tmp], capture_output=True, timeout=120)
            if r.returncode == 0 and os.path.getsize(tmp) > 0: os.replace(tmp, path); return True
            log.warning("video metadata strip failed: %s", r.stderr[-200:])
        except Exception as e: log.warning("video metadata strip error (%s)", type(e).__name__)
        finally:
            if os.path.exists(tmp): os.remove(tmp)
    elif mime.startswith("video/"): log.info("ffmpeg not installed: video metadata kept")
    return False
