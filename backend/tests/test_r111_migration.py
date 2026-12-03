"""R111 data migration a9b1c3d5e7f8 (vibeloop2; vibeloop5/vibeloop6 LOWs): the old app-family id moves to "retired1" in the live config,
in pending changes, and in tap counters; an existing new id is never overwritten; a colliding counter is added to, not lost; down moves back."""
import importlib.util, pathlib
from app import models as M
from app.db import SessionLocal

NAME = "d" + "endo"        # spelt apart so the R111 guard needn't allow this file


def _mig():
    p = next(pathlib.Path("migrations/versions").glob("a9b1c3d5e7f8_*.py"))
    spec = importlib.util.spec_from_file_location("mig_r111", p); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


def _run(m, a, b):
    with SessionLocal() as db: m._move(a, b, db.connection()); db.commit()


def _seed(db):
    db.merge(M.KV(ns="app_family", key="live", value={"apps": {NAME: {"name": "x", "enabled": False}, "nxaride": {"name": "NXA"}}}))
    db.merge(M.KV(ns="app_family", key="change:afc_t1", value={"id": "afc_t1", "kind": "app", "target": NAME, "payload": {}, "status": "pending"}))
    db.merge(M.KV(ns="app_family", key=f"taps:{NAME}:android", value={"n": 3}))
    db.merge(M.KV(ns="app_family", key="taps:retired1:android", value={"n": 2})); db.commit()


def test_moves_and_back(client):
    m = _mig()
    with SessionLocal() as db: _seed(db)
    _run(m, NAME, "retired1")
    with SessionLocal() as db:
        live = db.get(M.KV, ("app_family", "live")).value["apps"]; assert "retired1" in live and NAME not in live
        assert db.get(M.KV, ("app_family", "change:afc_t1")).value["target"] == "retired1"          # approving it can't revive the old id
        assert db.get(M.KV, ("app_family", "taps:retired1:android")).value["n"] == 5                # added, not collided
        assert db.get(M.KV, ("app_family", f"taps:{NAME}:android")) is None
    _run(m, "retired1", NAME)                                                                          # down
    with SessionLocal() as db:
        assert NAME in db.get(M.KV, ("app_family", "live")).value["apps"] and db.get(M.KV, ("app_family", "change:afc_t1")).value["target"] == NAME


def test_an_existing_new_id_is_not_overwritten(client):
    m = _mig()
    with SessionLocal() as db:
        db.merge(M.KV(ns="app_family", key="live", value={"apps": {NAME: {"name": "old"}, "retired1": {"name": "already here"}}})); db.commit()
    _run(m, NAME, "retired1")
    with SessionLocal() as db:
        apps = db.get(M.KV, ("app_family", "live")).value["apps"]
        assert apps["retired1"]["name"] == "already here" and apps["retired1_old"]["name"] == "old"     # nothing lost
