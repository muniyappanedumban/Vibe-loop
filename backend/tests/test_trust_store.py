"""ID files with several servers (27 Dec): the sealed bytes go to the bucket too, so the staff member answered by another server can open them.
Off (default) nothing changes. A fake bucket stands in; the real one is never asked."""
import os
import pytest
from app import storage, trust_store as TS


class Bucket:
    def __init__(self, refuse=False): self.d = {}; self.refuse = refuse; self.calls = []
    def put_object(self, Bucket, Key, Body, **kw):
        self.calls.append(("put", Key, kw.get("ServerSideEncryption")))
        if self.refuse: raise RuntimeError("bucket says no")
        self.d[Key] = Body
    def get_object(self, Bucket, Key):
        if Key not in self.d:
            class NoSuchKey(Exception): pass
            raise NoSuchKey(Key)
        class B:
            def __init__(s, b): s.b = b
            def read(s): return s.b
        return {"Body": B(self.d[Key])}
    def delete_object(self, Bucket, Key): self.calls.append(("del", Key)); self.d.pop(Key, None)


@pytest.fixture
def bucket(monkeypatch):
    b = Bucket(); monkeypatch.setenv("TRUST_IN_BUCKET", "1"); monkeypatch.setenv("MEDIA_BACKEND", "s3"); monkeypatch.setenv("S3_BUCKET", "test-bucket")
    monkeypatch.setattr(storage, "client", lambda: b); return b


def test_off_by_default_touches_no_bucket(monkeypatch):
    monkeypatch.delenv("TRUST_IN_BUCKET", raising=False); monkeypatch.setattr(storage, "client", lambda: pytest.fail("the bucket was asked"))
    assert TS.put("a" * 32, b"x") == "disk" and TS.get("a" * 32) is None; TS.delete("a" * 32)


def test_put_get_delete_under_own_prefix_sealed_at_rest(bucket):
    assert TS.put("b" * 32, b"sealed") == "bucket" and bucket.calls == [("put", "trust/" + "b" * 32, "AES256")]
    assert TS.get("b" * 32) == b"sealed" and TS.get("c" * 32) is None
    TS.delete("b" * 32); assert TS.get("b" * 32) is None and bucket.calls[-1] == ("del", "trust/" + "b" * 32)


def test_a_file_from_another_server_opens_and_a_refused_bucket_leaves_no_half_file(client, dated, admin, riya, bucket, tmp_path, monkeypatch):
    from app import trust as T
    from tests.test_trust import on, upload
    monkeypatch.setattr(T, "BLOB_DIR", str(tmp_path)); on(client, admin)
    r = upload(client, riya); assert r.status_code == 200, r.text; name = r.json()["fileId"]
    assert os.path.exists(os.path.join(str(tmp_path), name)) and "trust/" + name in bucket.d
    os.remove(os.path.join(str(tmp_path), name))      # as if the staff member's server never had it
    assert T._read_blob(name) == bucket.d["trust/" + name]
    bucket.refuse = True; r = upload(client, riya); assert r.status_code == 503
    assert sorted(os.listdir(str(tmp_path))) == []      # nothing that only one server could see
