"""The tool that cleans positions out of older files (app/media_positions.py). Files made here only; nothing calls it."""
import os, struct
import pytest
from app import media_positions as MP, models as M, routes_media, storage
from app.db import SessionLocal
from tests.test_media_position import POS, film, films, seg, streams

def photo(turn=6) -> bytes:
    tiff = b"II*\0" + struct.pack("<IHHHIHHI", 8, 1, 0x0112, 3, 1, turn, 0, 0) + POS
    return b"\xff\xd8" + seg(0xE0, b"JFIF") + seg(0xE1, b"Exif\0\0" + tiff) + seg(0xDA, b"\x01\x01\x00\x00\x3f\x00") + b"PIXELS" + b"\xff\xd9"

def test_a_turned_photo_stays_turned():
    out = MP.clean_image(photo(), "image/jpeg")
    assert POS not in out and b"PIXELS" in out and MP._turned(out) == 6 and MP.clean_image(out, "image/jpeg") == out
    flat = MP.clean_image(photo(1), "image/jpeg"); assert b"Exif" not in flat and MP.clean_image(flat, "image/jpeg") == flat
    assert MP._turned(b"\xff\xd8\xff\xe1\x00\x10Exif\0\0II*\0\xff\xff\xff\xff") == 1, "a broken one"

@films
def test_a_film_that_would_change_is_refused(tmp_path, monkeypatch):
    a, b = tmp_path / "a.mov", tmp_path / "b.mov"; film(a, b"mebx"); was = a.read_bytes(); assert MP.tells(str(a), "video/quicktime")
    MP.clean_copy(str(a), str(b), "video/quicktime"); assert a.read_bytes() == was and POS not in b.read_bytes() and streams(b) == ["video", "audio"] and not MP.tells(str(b), "video/quicktime")
    monkeypatch.setattr(MP, "strip_file", lambda *_: False)
    with pytest.raises(RuntimeError, match="position is left"): MP.clean_copy(str(a), str(b), "video/quicktime")
    monkeypatch.setattr(MP, "strip_file", lambda p, _: os.truncate(p, 100))
    with pytest.raises(RuntimeError): MP.clean_copy(str(a), str(b), "video/quicktime")


@pytest.fixture
def mdir(tmp_path, monkeypatch):
    d = tmp_path / "media"; d.mkdir(); monkeypatch.setattr(routes_media, "MEDIA_DIR", str(d)); return d

@pytest.fixture
def old(client, mdir):
    """Files as they lay there before uploads were cleaned."""
    with SessionLocal() as db:
        for f in db.query(M.MediaFile).filter(M.MediaFile.scan_status == "clean"): f.scan_status = "pending"      # the seed's have no file here
        for i, st in (("posa", "clean"), ("posb", "clean"), ("posc", "blocked")):
            (mdir / f"{i}.jpg").write_bytes(photo()); db.merge(M.MediaFile(id=i, owner_id="usr_riya", mime="image/jpeg", size=len(photo()), kind="image", public=True, scan_status=st))
        db.commit()
    return lambda i: (mdir / f"{i}.jpg").read_bytes()

@films
def test_off_until_the_owner_says_so_then_one_after_the_other(old, monkeypatch, capsys):
    monkeypatch.delenv("MEDIA_POSITIONS_APPLY", raising=False)
    assert MP.main([]) == 0 and "to clean 2 " in capsys.readouterr().out and MP.main(["--apply"]) == 2 and all(old(i) == photo() for i in ("posa", "posb", "posc"))
    monkeypatch.setenv("MEDIA_POSITIONS_APPLY", "1")
    assert MP.main(["--apply", "--limit", "1"]) == 0 and POS not in old("posa") and old("posb") == photo()
    with SessionLocal() as db: assert db.get(M.MediaFile, "posa").size == len(old("posa"))
    assert MP.main(["--apply"]) == 0 and POS not in old("posb") and old("posc") == photo(), "a blocked one is left alone"
    assert MP.state()["cleaned"] == 2 and MP.main([]) == 0 and "to clean 0 " in capsys.readouterr().out

@films
def test_evidence_stays_and_a_failure_changes_nothing(old, monkeypatch):
    monkeypatch.setenv("MEDIA_POSITIONS_APPLY", "1")
    with SessionLocal() as db: db.merge(M.KV(ns="childsafety", key="mediaHolds", value={"posa": M.now_ms() + 86_400_000})); db.commit()
    def broken(*_): raise RuntimeError("no")
    with monkeypatch.context() as m: m.setattr(MP, "clean_copy", broken); assert MP.main(["--apply"]) == 1
    assert old("posa") == old("posb") == photo() and list(MP.state()["failed"]) == ["posb"]
    assert MP.main(["--apply", "--again"]) == 0 and POS not in old("posb") and old("posa") == photo() and not MP.state()["failed"]

@films
def test_in_the_bucket(old, mdir, monkeypatch):
    """A bucket that only exists in this test."""
    class Bucket:
        def __init__(self): self.o = {}
        def upload_file(self, path, _b, key, ExtraArgs=None): self.o[key] = open(path, "rb").read()
        def download_file(self, _b, key, path): open(path, "wb").write(self.o[key])
        def head_object(self, Bucket, Key):
            if Key not in self.o: e = Exception("none"); e.response = {"Error": {"Code": "404"}}; raise e
            return {"ContentLength": len(self.o[Key])}
        def delete_objects(self, Bucket, Delete): [self.o.pop(x["Key"], None) for x in Delete["Objects"]]; return {}
    b = Bucket(); monkeypatch.setattr(storage, "client", lambda: b)
    for k, v in {"MEDIA_BACKEND": "s3", "S3_BUCKET": "x", "MEDIA_POSITIONS_APPLY": "1"}.items(): monkeypatch.setenv(k, v)
    for k in ("MEDIA_KEEP_LOCAL", "S3_VERSIONED", "S3_PREFIX"): monkeypatch.delenv(k, raising=False)
    storage.push(str(mdir / "posa.jpg"), "posa.jpg", "image/jpeg", evict=True); assert list(b.o) == ["media/posa"]
    assert MP.main(["--apply"]) == 0
    assert sorted(b.o) == ["media/posa", "media/posb"] and all(POS not in x and b"PIXELS" in x for x in b.o.values())
    assert not (mdir / "posa.jpg").exists() and os.listdir(mdir / ".s3tmp") == []
    with SessionLocal() as db: db.get(M.MediaFile, "posa").scan_note = MP.OWNER_GONE; db.commit()
    MP.still_wanted(["posa.jpg", "posb.jpg"]); assert list(b.o) == ["media/posb"], "deleted meanwhile: deleted again"
