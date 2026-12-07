"""Uploads: the storage limit counts for small ones too, and the type is asked of the whole start."""
import os
from app import models as M, routes_uploads as UP
from app.db import SessionLocal

PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 60

def put(client, h, sid, at, data): return client.put(f"/uploads/{sid}/chunk?offset={at}", headers={**h, "Content-Type": "application/octet-stream"}, content=data)

def test_small_uploads_count_against_the_storage(client, riya):
    up = lambda: client.post("/media", headers=riya, files={"file": ("a.png", PNG, "image/png")})  # noqa: E731
    assert up().status_code == 200
    with SessionLocal() as db: db.add(M.MediaFile(id="fullone", owner_id="usr_riya", mime="video/mp4", size=20 * 10**9, kind="video")); db.commit()
    r = up(); assert r.status_code == 413 and "storage left" in r.json()["detail"]

def test_one_byte_first_doesnt_hide_a_program(client, riya):
    body = b"MZ" + b"a" * 50; sid = client.post("/uploads", headers=riya, json={"filename": "notes.txt", "size": len(body)}).json()["uploadId"]
    assert put(client, riya, sid, 0, body[:1]).status_code == 200 and put(client, riya, sid, 1, body[1:]).status_code == 200
    assert client.post(f"/uploads/{sid}/complete", headers=riya).status_code == 415
    assert not os.path.exists(UP.part_path(sid)) and client.get(f"/uploads/{sid}", headers=riya).status_code == 404

def test_hindi_text_is_text_wherever_it_is_cut():
    for n in range(8): assert UP.family(("a" * n + "नमस्ते " * 1000).encode()) == "text", n
    assert UP.family(b"\xff\xfe\x41" * 10) is None
