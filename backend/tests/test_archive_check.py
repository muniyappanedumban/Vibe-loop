"""#149: zip/docx/xlsx/pptx uploads are checked for traversal, bombs, symlinks, encryption and nesting before acceptance."""
import io, zipfile
from app.archive_check import inspect


def z(entries, path, ctype=False):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as f:
        if ctype: f.writestr("[Content_Types].xml", "<Types/>")
        for name, data in entries:
            if isinstance(name, zipfile.ZipInfo): f.writestr(name, data)
            else: f.writestr(name, data)
    return str(path)

def zbytes(entries):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as f:
        for n, d in entries: f.writestr(n, d)
    return b.getvalue()


def test_clean_archives_pass(tmp_path):
    assert inspect(z([("a/readme.txt", "hi"), ("b.csv", "1,2")], tmp_path / "ok.zip"), "zip") is None
    assert inspect(z([("word/document.xml", "<w/>")], tmp_path / "ok.docx", ctype=True), "docx") is None
    assert inspect(z([("inner.zip", zbytes([("x.txt", "x")]))], tmp_path / "nest1.zip"), "zip") is None   # one level of nesting is fine

def test_traversal_absolute_and_symlinks(tmp_path):
    assert "unsafe path" in inspect(z([("../../etc/passwd", "x")], tmp_path / "a.zip"), "zip")
    assert "unsafe path" in inspect(z([("/abs.txt", "x")], tmp_path / "b.zip"), "zip")
    assert "unsafe path" in inspect(z([("C:\\win.ini", "x")], tmp_path / "c.zip"), "zip")
    zi = zipfile.ZipInfo("link"); zi.external_attr = (0o120777 << 16)
    assert "symlink" in inspect(z([(zi, "/etc/passwd")], tmp_path / "d.zip"), "zip")

def test_bombs_and_nesting(tmp_path):
    assert "zip bomb" in inspect(z([("zeros.bin", b"\0" * (8 * 1024 ** 2))], tmp_path / "bomb.zip"), "zip")   # ~8 MB → a few KB
    deep = zbytes([("l3.zip", zbytes([("x.txt", "x")]))]); deep = zbytes([("l2.zip", deep)])
    assert "nested too deep" in inspect(z([("l1.zip", deep)], tmp_path / "deep.zip"), "zip")
    assert "can't be checked" in inspect(z([("x.tar.gz", "x")], tmp_path / "opaque.zip"), "zip")

def test_not_office_and_damaged(tmp_path):
    assert "not a valid .docx" in inspect(z([("a.txt", "x")], tmp_path / "fake.docx"), "docx")
    p = tmp_path / "broken.zip"; p.write_bytes(b"PK\x03\x04garbage")
    assert "damaged" in inspect(str(p), "zip")

def test_upload_flow_refuses_and_audits(client, riya, admin, tmp_path):
    data = open(z([("../evil.sh", "rm -rf /")], tmp_path / "e.zip"), "rb").read()
    r = client.post("/uploads", headers=riya, json={"filename": "e.zip", "size": len(data), "mime": ""}); sid = r.json()["uploadId"]
    client.put(f"/uploads/{sid}/chunk?offset=0", headers={**riya, "Content-Type": "application/octet-stream"}, content=data)
    c = client.post(f"/uploads/{sid}/complete", headers=riya)
    assert c.status_code == 422 and "unsafe path" in c.json()["detail"]
    assert client.get(f"/uploads/{sid}", headers=riya).status_code == 404     # session and partial file dropped
    from app.db import SessionLocal
    from app import models as M
    from sqlalchemy import select
    with SessionLocal() as db: assert db.scalar(select(M.Audit).where(M.Audit.action == "upload.archive_refused"))
    ok = open(z([("notes.txt", "fine")], tmp_path / "ok.zip"), "rb").read()
    r = client.post("/uploads", headers=riya, json={"filename": "ok.zip", "size": len(ok), "mime": ""}); sid = r.json()["uploadId"]
    client.put(f"/uploads/{sid}/chunk?offset=0", headers={**riya, "Content-Type": "application/octet-stream"}, content=ok)
    assert client.post(f"/uploads/{sid}/complete", headers=riya).status_code == 200


def test_programs_inside_are_refused(tmp_path):   # R90 (vibeloop8): by extension and by header bytes, also when nested
    assert "program or script inside" in inspect(z([("setup.exe", "x")], tmp_path / "p1.zip"), "zip")
    assert "program or script inside" in inspect(z([("photo.jpg", b"MZ\x90\x00rest")], tmp_path / "p2.zip"), "zip")
    assert "program or script inside" in inspect(z([("notes.txt", b"\x7fELF\x02\x01")], tmp_path / "p3.zip"), "zip")
    assert "program or script inside" in inspect(z([("run", "#!/bin/sh\necho hi")], tmp_path / "p4.zip"), "zip")
    assert "program or script inside" in inspect(z([("inner.zip", zbytes([("a/b.bat", "echo")]))], tmp_path / "p5.zip"), "zip")
    assert "program or script inside" in inspect(z([("macro.vbs", "x"), ("word/document.xml", "<w/>")], tmp_path / "p6.docx", ctype=True), "docx")
    assert inspect(z([("readme.md", "# fine"), ("data.json", "{}")], tmp_path / "ok2.zip"), "zip") is None


def test_unpacked_budget_follows_the_caller(tmp_path):   # R96: a big real archive passes with a bigger budget; ratio still guards bombs
    import os; p = z([("photo.raw", b"RAW0" + os.urandom(1_200_000))], tmp_path / "big.zip")   # incompressible: no ratio refusal
    assert "too large when unpacked" in inspect(p, "zip", max_total=1_000_000)
    assert inspect(p, "zip", max_total=10_000_000) is None
