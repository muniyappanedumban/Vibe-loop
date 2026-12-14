"""L1246 Town file library (features.townFiles, OFF; limits.townFileMaxMb 25): /towns/{tid}/files. OFF: 403. ON: members share their own uploads
(type and size checked as chat attachments), list, open by a signed link, remove their own; owner and admins remove any; bans, blocks, erasure."""
import pytest
from app import models as M, erase_extra as E, export_kv as X
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.town_kit import people, heads, hood, ban, block, upload, OWNER, ADMIN, MEM, MEM2, OUT

PDF = ("file", "application/pdf")


@pytest.fixture()
def on(monkeypatch): monkeypatch.setitem(BASE["features"], "townFiles", True)

@pytest.fixture()
def kit(client):
    ids = people("tfl"); h = heads(client, ids); return ids, h, hood(client, ids, h)


def test_off_by_default_and_refused(client, kit):
    ids, h, tid = kit
    assert BASE["features"]["townFiles"] is False
    doc = upload(ids[MEM], "tfloff", *PDF)
    assert client.get(f"/towns/{tid}/files", headers=h[MEM]).status_code == 403
    assert client.post(f"/towns/{tid}/files", headers=h[MEM], json={"url": doc}).status_code == 403
    assert client.get(f"/towns/{tid}/files/x", headers=h[MEM]).status_code == 403
    assert client.delete(f"/towns/{tid}/files/x", headers=h[MEM]).status_code == 403


def test_share_list_open_remove(client, kit, on):
    ids, h, tid = kit
    doc = upload(ids[MEM], "tfldoc1", *PDF)
    assert client.post(f"/towns/{tid}/files", headers=h[OUT], json={"url": upload(ids[OUT], "tflout", *PDF)}).status_code == 403
    assert client.post(f"/towns/{tid}/files", headers=h[MEM2], json={"url": doc}).status_code == 400            # not their upload
    r = client.post(f"/towns/{tid}/files", headers=h[MEM], json={"url": doc, "name": "Minutes.pdf"}); assert r.status_code == 200
    fid = r.json()["id"]
    lst = client.get(f"/towns/{tid}/files", headers=h[MEM2]).json()
    assert [f["name"] for f in lst["items"]] == ["Minutes.pdf"] and lst["canRemoveAny"] is False
    assert client.get(f"/towns/{tid}/files", headers=h[OUT]).status_code == 403
    o = client.get(f"/towns/{tid}/files/{fid}", headers=h[MEM2]); assert o.status_code == 200 and "sig=" in o.json()["url"]
    assert client.get(f"/towns/{tid}/files/{fid}", headers=h[OUT]).status_code == 403
    assert client.delete(f"/towns/{tid}/files/{fid}", headers=h[MEM2]).status_code == 403
    assert client.delete(f"/towns/{tid}/files/{fid}", headers=h[MEM]).status_code == 200
    fid2 = client.post(f"/towns/{tid}/files", headers=h[MEM], json={"url": upload(ids[MEM], "tfldoc2", *PDF)}).json()["id"]
    assert client.delete(f"/towns/{tid}/files/{fid2}", headers=h[ADMIN]).status_code == 200


def test_type_size_and_moderation(client, kit, on, monkeypatch):
    ids, h, tid = kit
    assert client.post(f"/towns/{tid}/files", headers=h[MEM], json={"url": upload(ids[MEM], "tflexe", "file", "application/x-msdownload")}).status_code == 400
    assert client.post(f"/towns/{tid}/files", headers=h[MEM], json={"url": upload(ids[MEM], "tflhtm", "file", "text/html")}).status_code == 400
    assert client.post(f"/towns/{tid}/files", headers=h[MEM], json={"url": upload(ids[MEM], "tflsealed", "sealed", "application/octet-stream")}).status_code == 400
    from app import town_files
    monkeypatch.setattr(town_files, "max_mb", lambda db, u: 1)
    assert client.post(f"/towns/{tid}/files", headers=h[MEM], json={"url": upload(ids[MEM], "tflbig", *PDF, size=2 * 1024 * 1024)}).status_code == 413
    fid = client.post(f"/towns/{tid}/files", headers=h[MEM], json={"url": upload(ids[MEM], "tflheld", *PDF)}).json()["id"]
    with SessionLocal() as db: db.get(M.MediaFile, "tflheld").scan_status = "blocked"; db.commit()
    assert client.get(f"/towns/{tid}/files", headers=h[MEM2]).json()["items"] == []
    assert client.get(f"/towns/{tid}/files/{fid}", headers=h[MEM2]).status_code == 404


def test_bans_and_blocks(client, kit, on):
    ids, h, tid = kit
    fid = client.post(f"/towns/{tid}/files", headers=h[MEM], json={"url": upload(ids[MEM], "tflblk", *PDF)}).json()["id"]
    block(ids[MEM2], ids[MEM])
    assert client.get(f"/towns/{tid}/files", headers=h[MEM2]).json()["items"] == []
    assert client.get(f"/towns/{tid}/files/{fid}", headers=h[MEM2]).status_code == 404
    assert len(client.get(f"/towns/{tid}/files", headers=h[ADMIN]).json()["items"]) == 1
    ban(tid, ids[MEM], ids[OWNER])
    assert client.get(f"/towns/{tid}/files", headers=h[MEM]).status_code == 403
    assert client.post(f"/towns/{tid}/files", headers=h[MEM], json={"url": upload(ids[MEM], "tflban", *PDF)}).status_code == 403


def test_erasure(client, kit, on):
    ids, h, tid = kit
    assert E.BY_OWNER.get("townfile") == "by" and "townfile" in X.GIVEN
    client.post(f"/towns/{tid}/files", headers=h[MEM], json={"url": upload(ids[MEM], "tfler1", *PDF), "name": "mine.pdf"})
    client.post(f"/towns/{tid}/files", headers=h[MEM2], json={"url": upload(ids[MEM2], "tfler2", *PDF)})
    with SessionLocal() as db:
        assert X.export(db, ids[MEM])[0]["townfile"][0]["name"] == "mine.pdf"
        E.run(db, ids[MEM]); db.commit()
        left = [r.value["by"] for r in db.query(M.KV).filter(M.KV.ns == "townfile") if r.key.startswith(f"{tid}:")]
    assert left == [ids[MEM2]]


def test_public_file_names_are_looked_at_and_more_types_refused(client, kit, on, monkeypatch):
    from app import safety_words, town_files as F
    seen = []; monkeypatch.setattr(safety_words, "look", lambda db, u, app, text, ref: seen.append((app, text, ref)))
    ids, h, tid = kit
    r = client.post(f"/towns/{tid}/files", headers=h[MEM], json={"url": upload(ids[MEM], "tflnamed", *PDF), "name": "named words.pdf"}); assert r.status_code == 200, r.text
    assert seen == [("hush", "named words.pdf", f"hood:{tid}:{r.json()['id']}")]
    for ext in (".hta", ".lnk", ".reg", ".wsf", ".pif", ".cpl", ".msix", ".appx", ".ipa", ".deb", ".pkg", ".xhtml", ".svgz"):
        assert not F.type_ok("application/octet-stream", f"x{ext}")
        assert client.post(f"/towns/{tid}/files", headers=h[MEM], json={"url": upload(ids[MEM], f"tflbad{ext[1:]}", *PDF), "name": f"bad{ext}"}).status_code == 400
