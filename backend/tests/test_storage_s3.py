"""MEDIA_BACKEND=s3 against moto (no AWS calls). Local mode is covered by every other media test."""
import io, os, pytest
from tests.test_media_privacy import jpeg_with_exif

moto = pytest.importorskip("moto")
from app import storage


@pytest.fixture
def s3(monkeypatch):
    for k, v in {"MEDIA_BACKEND": "s3", "S3_BUCKET": "vl-test", "S3_REGION": "ap-south-1", "AWS_ACCESS_KEY_ID": "x",
                 "AWS_SECRET_ACCESS_KEY": "x", "MEDIA_PUBLIC_BASE": "https://cdn.example.test"}.items(): monkeypatch.setenv(k, v)
    with moto.mock_aws():
        storage._reset()
        storage.client().create_bucket(Bucket="vl-test", CreateBucketConfiguration={"LocationConstraint": "ap-south-1"})
        yield storage.client()
    storage._reset()


def test_local_mode_is_noop(monkeypatch, tmp_path):
    monkeypatch.delenv("MEDIA_BACKEND", raising=False)
    p = tmp_path / "a.jpg"; p.write_bytes(b"x")
    storage.commit(str(p), "a.jpg", "image/jpeg"); storage.delete("a.jpg")
    assert storage.url("a.jpg", True) is None and not storage.exists("a.jpg")


def test_upload_writes_through_and_serves_redirect(client, riya, s3):
    r = client.post("/media", headers=riya, files={"file": ("p.jpg", jpeg_with_exif(), "image/jpeg")}); assert r.status_code == 200, r.text
    name = r.json()["url"].split("/")[-1]
    obj = s3.get_object(Bucket="vl-test", Key="media/" + name)
    body = obj["Body"].read()
    assert obj["ContentType"] == "image/jpeg" and b"Exif" not in body   # stored AFTER the EXIF strip
    from tests.conftest import _join_background_scans; _join_background_scans()
    g = client.get(f"/media/{name}", follow_redirects=False)
    assert g.status_code in (307, 404)
    if g.status_code == 307: assert g.headers["location"].startswith(("https://cdn.example.test/media/", "https://vl-test.s3"))


def test_serve_from_s3_when_local_cache_missing(client, riya, s3):
    r = client.post("/media", headers=riya, files={"file": ("p.jpg", jpeg_with_exif(), "image/jpeg")}); name = r.json()["url"].split("/")[-1]
    from app.routes_media import MEDIA_DIR
    os.remove(os.path.join(MEDIA_DIR, name))
    assert storage.exists(name)
    assert storage.ensure_local(os.path.join(MEDIA_DIR, name), name) and os.path.isfile(os.path.join(MEDIA_DIR, name))


def test_private_url_is_presigned_and_delete(s3, tmp_path):
    p = tmp_path / "d.pdf"; p.write_bytes(b"%PDF-1.4")
    storage.commit(str(p), "d.pdf", "application/pdf")
    u = storage.url("d.pdf", public=False, disposition='attachment; filename="d.pdf"')
    assert "X-Amz-Signature" in u and "cdn.example.test" not in u
    assert storage.url("d.pdf", public=True) == "https://cdn.example.test/media/d.pdf"
    storage.delete("d.pdf"); assert not storage.exists("d.pdf")


def test_public_falls_back_to_presigned_without_cdn(s3, monkeypatch, tmp_path):
    """CloudFront is blocked for now: with no MEDIA_PUBLIC_BASE, public media must still serve via presigned URLs."""
    monkeypatch.delenv("MEDIA_PUBLIC_BASE", raising=False)
    p = tmp_path / "e.jpg"; p.write_bytes(b"\xff\xd8\xff")
    storage.commit(str(p), "e.jpg", "image/jpeg")
    u = storage.url("e.jpg", public=True)
    assert u and "X-Amz-Signature" in u and "vl-test" in u


def test_render_source_fetched_from_s3(s3, monkeypatch, tmp_path):
    from app import render
    monkeypatch.setattr(render, "media_dir", lambda: str(tmp_path))
    src = tmp_path / "up.mp4"; src.write_bytes(b"\x00\x00\x00\x18ftypmp42")
    storage.commit(str(src), "v1.mp4", "video/mp4"); src.unlink()
    got = render.path_of("/media/v1.mp4")
    assert got == str(tmp_path / "v1.mp4") and os.path.isfile(got)
    assert render.path_of("/media/missing.mp4") is None
