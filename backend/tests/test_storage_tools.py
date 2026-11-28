from app import models as M
from app.db import SessionLocal

def test_storage_tools(client, riya, admin):
    db = SessionLocal()
    try:
        for i, (size, h) in enumerate([(30 << 20, "a" * 64), (30 << 20, "a" * 64), (1 << 20, "b" * 64)]):
            db.add(M.MediaFile(id=f"mf_t{i}", owner_id="usr_riya", mime="video/mp4", size=size, kind="video", sha256=h, name=f"v{i}.mp4"))
        c = M.Conv(id="cv_sttest", group=False, members=["usr_riya", "u1"]); db.add(c); db.commit()
    finally: db.close()
    s = client.get("/me/storage/status", headers=riya).json(); assert s["byKind"]["video"]["count"] >= 3
    assert len(client.get("/me/storage/large?minMb=10", headers=riya).json()["items"]) >= 2
    d = client.get("/me/storage/duplicates", headers=riya).json(); assert d["wastedBytes"] >= 30 << 20
    assert client.put("/me/storage/prefs", json={"warnBytes": 50 << 20}, headers=riya).status_code == 200
    assert client.get("/me/storage/status", headers=riya).json()["warning"] is True
    client.put("/me/storage/prefs", json={"override": {"scope": "contact", "id": "u1", "videos": False}}, headers=riya)
    e = client.get("/me/storage/autodownload?convId=cv_sttest", headers=riya).json()
    assert e["autoDownload"]["videos"] == {"wifi": False, "cellular": False} and e["source"] == "contact"
    client.put("/me/storage/prefs", json={"override": {"scope": "chat", "id": "cv_sttest", "videos": True}}, headers=riya)
    assert client.get("/me/storage/autodownload?convId=cv_sttest", headers=riya).json()["autoDownload"]["videos"]["cellular"] is True
    client.put("/admin/catalog10k/switch", json={"changes": [{"key": "M023.A06", "app": "global", "on": False}]}, headers=admin)
    assert client.get("/me/storage/duplicates", headers=riya).status_code == 403
