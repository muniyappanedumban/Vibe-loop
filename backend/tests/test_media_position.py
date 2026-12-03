"""Where a photo or film was taken also stands behind the picture (motion photos, second pictures) and in tracks of their own (phones, action cameras). Reading check, 4 Dec."""
import shutil, struct, subprocess
import pytest
from app import media_privacy as MP

POS = b"+12.9716+077.5946"
films = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")


def seg(m: int, p: bytes) -> bytes: return bytes([0xFF, m]) + struct.pack(">H", len(p) + 2) + p

def test_nothing_stays_behind_the_picture():
    scan = lambda d: seg(0xDA, b"\x01\x01\x00\x00\x3f\x00") + d   # noqa: E731
    pixels = b"PIX\xff\x00EL\xff\xd0DATA"
    main = b"\xff\xd8" + seg(0xE0, b"JFIF") + seg(0xE1, b"Exif" + POS) + b"\xff" + seg(0xE2, b"MPF\0" + POS) + seg(0xE2, b"ICC_PROFILE") + scan(pixels) + seg(0xC4, b"table") + scan(b"MORE") + b"\xff\xd9"
    second = b"\xff\xd8" + seg(0xE1, b"Exif" + POS) + scan(b"SECOND") + b"\xff\xd9"
    out = MP.strip_jpeg(main + second + b"\0\0\0\x18ftypmp42" + POS)
    assert POS not in out and b"SECOND" not in out and out.endswith(b"MORE\xff\xd9") and all(x in out for x in (pixels, b"table", b"ICC_PROFILE", b"JFIF"))
    assert MP.strip_jpeg(out) == out, "a clean one isn't touched"


def box(t: bytes, p: bytes) -> bytes: return struct.pack(">I4s", 8 + len(p), t) + p

def film(path, tag: bytes):
    """A small film with its place in the tags, and a data track with a position, as phones (mebx) and action cameras (gpmd) write."""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=d=1:s=160x120", "-f", "lavfi", "-i", "sine=d=1", "-c:v", "mpeg4", "-c:a", "aac", "-metadata", f"location={POS.decode()}/", str(path)], check=True, timeout=60)
    b = path.read_bytes(); i = b.rindex(b"moov") - 4; n = struct.unpack(">I", b[i:i + 4])[0]; assert i + n == len(b)
    data = b"GPS " + POS; z = bytes(4)
    entry = box(tag, bytes(6) + b"\0\1" + (box(b"keys", box(b"\0\0\0\1", box(b"keyd", b"mdtacom.apple.quicktime.location.ISO6709"))) if tag == b"mebx" else b""))
    table = box(b"stsd", z + struct.pack(">I", 1) + entry) + box(b"stts", z + struct.pack(">III", 1, 1, 1000)) + box(b"stsc", z + struct.pack(">IIII", 1, 1, 1, 1)) \
        + box(b"stsz", z + struct.pack(">II", len(data), 1)) + box(b"stco", z + struct.pack(">II", 1, i + 8))
    info = box(b"gmhd", box(b"gmin", bytes(16))) + box(b"dinf", box(b"dref", z + struct.pack(">I", 1) + box(b"url ", b"\0\0\0\1"))) + box(b"stbl", table)
    media = box(b"mdhd", z + struct.pack(">IIIIHH", 0, 0, 1000, 1000, 0x55C4, 0)) + box(b"hdlr", z + b"mhlrmeta" + bytes(13)) + box(b"minf", info)
    track = box(b"trak", box(b"tkhd", struct.pack(">6I", 15, 0, 0, 9, 0, 1000) + bytes(16) + struct.pack(">9I", 0x10000, 0, 0, 0, 0x10000, 0, 0, 0, 0x40000000) + bytes(8)) + box(b"mdia", media))
    path.write_bytes(b[:i] + box(b"mdat", data) + box(b"moov", b[i + 8:] + track))

def streams(path) -> list[str]:
    return subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(path)], capture_output=True, text=True, timeout=60).stdout.split()

@films
@pytest.mark.parametrize("tag", [b"mebx", b"gpmd"])
def test_a_film_keeps_picture_and_sound_only(tmp_path, tag):
    p = tmp_path / "a.mov"; film(p, tag); assert p.read_bytes().count(POS) >= 2 and streams(p) == ["video", "audio", "data"]
    assert MP.strip_file(str(p), "video/quicktime") and POS not in p.read_bytes() and streams(p) == ["video", "audio"]

@films
def test_a_voice_recording_loses_its_place(tmp_path):
    p = tmp_path / "v.m4a"; subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=d=1", "-c:a", "aac", "-metadata", "title=Home street 5", str(p)], check=True, timeout=60)
    assert b"Home street" in p.read_bytes() and MP.strip_file(str(p), "audio/mp4") and b"Home street" not in p.read_bytes() and streams(p) == ["audio"]

@films
def test_without_ffmpeg_the_tags_are_blanked(tmp_path, monkeypatch):
    p = tmp_path / "a.mov"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=d=1:s=160x120", "-c:v", "mpeg4", "-metadata", f"location={POS.decode()}/", str(p)], check=True, timeout=60)
    size = p.stat().st_size; assert POS in p.read_bytes(); monkeypatch.setattr(MP.shutil, "which", lambda _: None)
    assert MP.strip_file(str(p), "video/quicktime") and POS not in p.read_bytes() and p.stat().st_size == size and streams(p) == ["video"]


def test_a_phone_photo_in_a_films_box_is_no_video():
    from app.routes_media import sniff_video
    assert sniff_video(b"\0\0\0\x18ftypheic\0\0\0\0") is None and sniff_video(b"\0\0\0\x18ftypmif1\0\0\0\0") is None
    assert sniff_video(b"\0\0\0\x18ftypmp42\0\0\0\0")[1] == "mp4" and sniff_video(b"\0\0\0\x18ftypqt  \0\0\0\0")[1] == "mov"
