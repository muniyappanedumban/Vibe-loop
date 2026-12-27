"""The Studio video engine under staff control: the path in use, whether it answers, staff set it (studio_engine.py)."""
import os, stat, tempfile
import pytest
from app import models as M, studio_ffmpeg as SF, studio_jobs as SJ
from app.db import SessionLocal
from tests.test_studio_project import FF, real


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    monkeypatch.delenv("STUDIO_FFMPEG", raising=False); monkeypatch.setitem(SF.SET, "path", None); monkeypatch.setitem(SJ.ENGINE, "fn", SJ._stub); monkeypatch.setitem(SJ.ENGINE, "name", "stub")
    with SessionLocal() as db:
        if r := db.get(M.KV, ("studio_engine", "path")): db.delete(r); db.commit()
    yield


def test_staff_only_and_the_honest_state_without_an_engine(client, riya, admin):
    assert client.get("/admin/studio/engine", headers=riya).status_code == 403
    assert client.put("/admin/studio/engine", headers=riya, json={"path": "/usr/bin/ffmpeg"}).status_code == 403
    e = client.get("/admin/studio/engine", headers=admin).json()
    assert e["inUse"] is None and e["answers"] is False and e["why"] == "no engine path" and e["default"] == "/usr/bin/ffmpeg" and e["set"] == "" and e["env"] == ""
    h = client.get("/admin/studio/health", headers=admin).json(); assert h["engine"] == "stub" and h["answers"] is False and h["path"] is None


def test_a_path_that_does_not_answer_is_not_taken(client, admin):
    assert "whole path" in client.put("/admin/studio/engine", headers=admin, json={"path": "ffmpeg"}).json()["detail"]
    r = client.put("/admin/studio/engine", headers=admin, json={"path": "/nowhere/at/all/ffmpeg"}); assert r.status_code == 422 and "no file" in r.json()["detail"]
    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, "ffmpeg"); open(f, "w").write("#!/bin/sh\necho not me\n"); os.chmod(f, os.stat(f).st_mode | stat.S_IXUSR)
        r = client.put("/admin/studio/engine", headers=admin, json={"path": f}); assert r.status_code == 422 and "not as FFmpeg" in r.json()["detail"]
    assert SF.SET["path"] is None and SJ.ENGINE["name"] == "stub"
    with SessionLocal() as db: assert db.get(M.KV, ("studio_engine", "path")) is None


@real
def test_staff_set_the_engine_and_every_worker_takes_it(client, admin, monkeypatch):
    r = client.put("/admin/studio/engine", headers=admin, json={"path": FF}); assert r.status_code == 200, r.text; e = r.json()
    assert e["set"] == FF and e["inUse"] == FF and e["answers"] is True and "ffmpeg" in e["version"].lower() and e["why"] is None
    assert SF.binary() == FF and SJ.ENGINE["name"] == "ffmpeg"
    h = client.get("/admin/studio/health", headers=admin).json(); assert h["engine"] == "ffmpeg" and h["answers"] is True and h["path"] == FF
    with SessionLocal() as db: assert db.query(M.Audit).filter_by(action="studio.engine").count() == 1
    monkeypatch.setitem(SF.SET, "path", None); monkeypatch.setitem(SJ.ENGINE, "name", "stub")      # another worker that has not seen it yet
    with SessionLocal() as db: SF.sync(db)
    assert SF.SET["path"] == FF and SJ.ENGINE["name"] == "ffmpeg"
    e = client.put("/admin/studio/engine", headers=admin, json={"path": ""}).json(); assert e["set"] == "" and e["inUse"] is None and e["answers"] is False
    assert SJ.ENGINE["name"] == "stub"
    monkeypatch.setenv("STUDIO_FFMPEG", FF); assert SF.binary() == FF      # the server's own setting still counts when staff set nothing
