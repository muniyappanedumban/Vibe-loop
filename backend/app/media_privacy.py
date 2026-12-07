"""Strip hidden metadata (EXIF incl. GPS location, XMP, IPTC, camera serials, text chunks) from uploaded photos and
videos before they are stored, so a shared photo never reveals where it was taken (v7 §14 media, §35.3).

Images are handled losslessly in pure Python. Pixels are never re-encoded: only metadata blocks are dropped.
  JPEG: APP1 (EXIF/XMP), APP12, APP13 (IPTC/Photoshop) and COM segments are removed. The image data is unchanged, so
        the EXIF orientation tag is lost too; phones apply orientation to pixels on export in most cases.
  PNG:  eXIf, tEXt, iTXt, zTXt and tIME chunks are removed.
  WebP: EXIF and XMP chunks are removed and the VP8X flags are updated.
  GIF:  left as is (no location metadata).
Videos and voice recordings (m4a): ffmpeg copies picture and sound into a new file, nothing else (no re-encode). Without ffmpeg, or
when it fails, the tags of an MP4 or MOV are blanked in place.
"""
import logging, os, re, shutil, struct, subprocess, tempfile

log = logging.getLogger("vibeloop")
_JPEG_DROP = {0xE1, 0xEC, 0xED, 0xFE}           # APP1, APP12, APP13, COM
_PNG_DROP = {b"eXIf", b"tEXt", b"iTXt", b"zTXt", b"tIME"}


_NEXT = re.compile(rb"\xff+[^\x00\xd0-\xd7\xff]")      # the next real marker after image data


def strip_jpeg(b: bytes) -> bytes:
    """Up to the end of the picture: what phones put behind it (a second picture, a motion photo's film) has a position of its own."""
    if not b.startswith(b"\xff\xd8"): return b
    out, i, n = bytearray(b"\xff\xd8"), 2, len(b)
    while i + 2 <= n:
        if b[i] != 0xFF: return b                   # unexpected layout: keep the original rather than risk damage
        m = b[i + 1]
        if m == 0xFF: i += 1; continue              # padding before a marker
        if m == 0xD9: out += b"\xff\xd9"; return bytes(out)
        if m in (0xD8, 0x01) or 0xD0 <= m <= 0xD7:  # markers without a length
            out += b[i:i + 2]; i += 2; continue
        if i + 4 > n: return b
        end = i + 2 + struct.unpack(">H", b[i + 2:i + 4])[0]
        if m == 0xDA:                               # a scan: its image data runs to the next marker (a progressive picture has several scans)
            nxt = _NEXT.search(b, end); end = nxt.start() if nxt else n
        if m not in _JPEG_DROP and not (m == 0xE2 and b[i + 4:i + 8] == b"MPF\0"): out += b[i:end]      # MPF: the list of those second pictures
        i = end
    return bytes(out) if len(out) > 2 else b        # cut off at the end: as far as it goes, without its metadata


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
    if not mime.startswith("video/") and mime != "audio/mp4": return False
    if shutil.which("ffmpeg") and _rewrite(path, mime): return True
    return _blank_tags(path)


def _rewrite(path: str, mime: str) -> bool:
    """Picture and sound only. Phones and action cameras also write tracks of data or subtitles with a position for every second: they are left out."""
    sound = mime.startswith("audio/")
    for maps in (["0:a"],) if sound else (["0:V?", "0:a?"], ["0:V:0", "0:a:0?"]):      # the second: without a further sound track ffmpeg can't copy
        fd, tmp = tempfile.mkstemp(suffix=os.path.splitext(path)[1], dir=os.path.dirname(path)); os.close(fd)
        try:
            r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, *[x for m in maps for x in ("-map", m)], "-map_metadata", "-1", "-map_metadata:s", "-1", "-map_chapters", "-1",
                                "-c", "copy", *([] if sound or path.endswith(".webm") else ["-movflags", "+faststart"]), tmp], capture_output=True, timeout=120)
            if r.returncode == 0 and os.path.getsize(tmp) > 0: os.replace(tmp, path); return True
            log.warning("media metadata strip failed: %s", r.stderr[-200:])
        except Exception as e: log.warning("media metadata strip error (%s)", type(e).__name__); return False
        finally:
            if os.path.exists(tmp): os.remove(tmp)
    return False


_INSIDE = {b"moov", b"trak"}
def _blank_tags(path: str) -> bool:
    """Without ffmpeg, or when it can't (too slow, unknown): an MP4's or MOV's tags (udta, meta: where it was filmed, with what) are overwritten where they stand. Nothing moves, so any size takes
    a moment. A data track keeps its bytes."""
    n = 0
    def walk(f, i, end):
        nonlocal n
        while i + 8 <= end:
            f.seek(i); size, typ = struct.unpack(">I4s", f.read(8)); head = 8
            if size == 1: size = struct.unpack(">Q", f.read(8))[0]; head = 16
            elif size == 0: size = end - i
            if size < head or i + size > end: return
            if typ in _INSIDE: walk(f, i + head, i + size)
            elif typ in (b"udta", b"meta") and size < 1 << 26: f.seek(i + 4); f.write(b"free"); f.seek(i + head); f.write(bytes(size - head)); n += 1
            i += size
    try:
        with open(path, "r+b") as f:
            if f.read(8)[4:] == b"ftyp": walk(f, 0, os.path.getsize(path))
    except Exception as e: log.warning("media tags not blanked (%s)", type(e).__name__)
    if not n: log.info("no tags found to blank: the file is kept as it is")
    return n > 0
