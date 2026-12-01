"""Curated #078: storage breakdown shows only your own files, grouped by chat, biggest first."""
from app.db import SessionLocal
from app import models as M
from tests.test_v6 import u


def test_storage_breakdown(client, riya):
    me = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db:
        for name, size in (("big.mp4", 9_000_000), ("small.jpg", 120_000)):
            db.add(M.ChatMsg(conv_id="cv_u1", sender=me, kind="file", text=name, attachment={"url": "/media/x.bin", "name": name, "size": size, "kind": "file"}))
        db.add(M.ChatMsg(conv_id="cv_u1", sender="u1", kind="file", text="theirs", attachment={"name": "theirs.pdf", "size": 50_000_000, "kind": "file"}))
        db.commit()
    d = client.get("/me/storage", headers=riya).json()
    assert [f["name"] for f in d["largest"][:2]] == ["big.mp4", "small.jpg"] and "theirs.pdf" not in [f["name"] for f in d["largest"]]
    row = next(r for r in d["byChat"] if r["convId"] == "cv_u1"); assert row["files"] >= 2 and row["bytes"] >= 9_120_000
    assert "theirs.pdf" not in str(client.get("/me/storage", headers=u(client, "u2")).json())
