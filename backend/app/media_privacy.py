"""Strip hidden metadata (EXIF incl. GPS location, XMP, IPTC, camera serials, text chunks) from uploaded photos and
videos before they are stored, so a shared photo never reveals where it was taken (v7 §14 media, §35.3).

Images are handled losslessly in pure Python: only metadata blocks are dropped.
  JPEG: APP1 (EXIF/XMP), APP12, APP13 (IPTC/Photoshop) and COM segments are removed. Phones often
        store a photo sideways or upside down with a note saying how to turn it; that note goes too, so an upload (strip_file) turns the
        picture itself first. That one case is encoded again, at high quality.
  PNG:  eXIf, tEXt, iTXt, zTXt and tIME chunks are removed.
  WebP: EXIF and XMP chunks are removed and the VP8X flags are updated.
  GIF:  left as is (no location metadata).
Videos and voice recordings (m4a): ffmpeg copies picture and sound into a new file, nothing else (no re-encode). Without ffmpeg, or
when it fails, the tags of an MP4 or MOV are blanked in place.
"""
import io, logging, os, re, shutil, struct, subprocess, tempfile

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


def _turned(b: bytes) -> int:
    """How a JPEG says it is to be turned (EXIF orientation, 1 = not at all)."""
    i = 2
    while i + 10 <= len(b) and b[i] == 0xFF and b[i + 1] not in (0xDA, 0xD9):
        n = struct.unpack(">H", b[i + 2:i + 4])[0]; t = b[i + 10:i + 2 + n]
        if b[i + 1] == 0xE1 and b[i + 4:i + 10] == b"Exif\0\0" and len(t) >= 8:
            e = "<" if t[:2] == b"II" else ">"; at = struct.unpack(e + "I", t[4:8])[0]
            if at + 2 > len(t): return 1
            for k in range(struct.unpack(e + "H", t[at:at + 2])[0]):
                f = t[at + 2 + 12 * k:at + 14 + 12 * k]
                if len(f) == 12 and struct.unpack(e + "H", f[:2])[0] == 0x0112:
                    v = struct.unpack(e + "H", f[8:10])[0]; return v if 1 <= v <= 8 else 1
            return 1
        i += 2 + n
    return 1


def keep_turn(b: bytes, t: int) -> bytes:
    """A cleaned JPEG with one thing written back: how to turn it."""
    tiff = b"MM\0*" + struct.pack(">IHHHIHHI", 8, 1, 0x0112, 3, 1, t, 0, 0)
    return b[:2] + b"\xff\xe1" + struct.pack(">H", 8 + len(tiff)) + b"Exif\0\0" + tiff + b[2:]


_MAX_TURN = 64_000_000      # pixels: a bigger picture keeps the note instead of being opened whole
def upright(b: bytes, t: int) -> bytes:
    """A cleaned JPEG, turned the way its note said. When it can't be turned here, the note stays: never a picture on its head."""
    try:
        from PIL import Image, JpegImagePlugin
        how = {2: "FLIP_LEFT_RIGHT", 3: "ROTATE_180", 4: "FLIP_TOP_BOTTOM", 5: "TRANSPOSE", 6: "ROTATE_270", 7: "TRANSVERSE", 8: "ROTATE_90"}[t]
        with Image.open(io.BytesIO(b)) as im:
            if im.width * im.height > _MAX_TURN: return keep_turn(b, t)
            icc = im.info.get("icc_profile"); samp = JpegImagePlugin.get_sampling(im); out = io.BytesIO()
            im.transpose(getattr(Image.Transpose, how)).save(out, "JPEG", quality=95, subsampling=samp if samp >= 0 and t < 5 else 0, **({"icc_profile": icc} if icc else {}))
        return out.getvalue()
    except Exception as e:
        log.warning("photo not turned (%s)", type(e).__name__); return keep_turn(b, t)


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
        return _drawn_again(data, mime)
    return data


def _drawn_again(data: bytes, mime: str) -> bytes:
    """A picture whose parts can't be walked may still say where it was taken: draw it again without its notes. One that can't be opened at all is kept."""
    import io
    from PIL import Image, ImageOps
    try:
        with Image.open(io.BytesIO(data)) as im:
            fmt = {"image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP"}[mime]; im = ImageOps.exif_transpose(im)
            if fmt == "JPEG" and im.mode not in ("RGB", "L", "CMYK"): im = im.convert("RGB")
            new = Image.new(im.mode, im.size); new.paste(im)
            if im.mode == "P" and im.getpalette(): new.putpalette(im.getpalette())
            out = io.BytesIO(); new.save(out, fmt, **({} if fmt == "PNG" else {"quality": 92})); return out.getvalue()
    except Exception as e: log.warning("picture not drawn again (%s)", type(e).__name__); return data


def strip_file(path: str, mime: str) -> bool:
    """Strip in place. True when the file changed."""
    if mime.startswith("image/"):
        with open(path, "rb") as f: data = f.read()
        clean = strip_image(data, mime)
        if mime == "image/jpeg" and clean != data:
            try: t = _turned(data)
            except struct.error: t = 1                 # a broken note says nothing
            if t != 1: clean = upright(clean, t)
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
