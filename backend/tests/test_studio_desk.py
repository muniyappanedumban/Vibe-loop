"""Creator Studio, the staff desk: parts on and off, safe limits, the stop button; staff see numbers, never a film."""
import json
import pytest
from app import models as M, studio_desk as SD, studio_jobs as SJ, studio_render as SR
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_studio_project import engine, make, put, save  # noqa: F401


@pytest.fixture(autouse=True)
def roomy(monkeypatch): monkeypatch.setattr(SD, "free_gb", lambda: 100.0); monkeypatch.setattr(SD, "busy", lambda: 10.0)


def film(client, h, did="proj_desk1", **clip):
    return save(client, h, {"clips": [{"url": put("video", "mp4", "video/mp4", None, 4), "end": 2, **clip}]}, did)


def status(jid):
    with SessionLocal() as db: return db.get(M.KV, (SJ.NS, jid)).value["status"]


def test_only_staff_and_never_a_film(client, riya, admin):
    d = film(client, riya); j = make(client, riya, d).json(); url = d["body"]["clips"][0]["url"]
    for m, p in (("GET", "desk"), ("PUT", "desk"), ("POST", "stop"), ("POST", "measure"), ("GET", "people?q=riya"), ("POST", f"work/{j['id']}/stop")): assert client.request(m, "/admin/studio/" + p, headers=riya, json={} if m != "GET" else None).status_code == 403, p
    r = client.get("/admin/studio/desk", headers=admin); assert r.status_code == 200, r.text
    w = r.json()["work"]; assert [x["what"] for x in w if x["id"] == j["id"]] == ["A film"] and url not in r.text and "Trip" not in r.text and "usr_riya" not in r.text
    p = client.get("/admin/studio/people?q=usr_riya", headers=admin); x = p.json()["items"][0]; assert x["films"] == 1 and x["projects"] >= 1 and x["on"] is True and url not in p.text and "Trip" not in p.text


def test_stop_again_and_the_safe_limits(client, riya, admin, monkeypatch):
    monkeypatch.setattr(SR, "run", lambda job: {"out": "/media/x.mp4", "size": 1})
    j = make(client, riya, film(client, riya)).json()["id"]
    def go():
        with SessionLocal() as db: SJ.run_once(db)
    with SessionLocal() as db: r = db.get(M.KV, (SJ.NS, j)); r.value = {**r.value, "status": "running", "startedAt": M.now_ms()}; db.commit()
    assert client.post("/admin/studio/stop", headers=admin).json() == {"stopped": True, "back": 1}; assert status(j) == "queued"
    go(); assert status(j) == "queued" and client.get("/admin/studio/desk", headers=admin).json()["waits"] == "stopped"
    put_ = lambda **v: client.put("/admin/studio/desk", headers=admin, json=v)      # noqa: E731
    assert put_(stopped=False, cpuMost=50).json()["waits"] is None
    monkeypatch.setattr(SD, "busy", lambda: 80.0); go(); assert status(j) == "queued"
    monkeypatch.setattr(SD, "busy", lambda: 10.0); monkeypatch.setattr(SD, "free_gb", lambda: 1.0); go(); assert status(j) == "queued"
    monkeypatch.setattr(SD, "free_gb", lambda: 100.0); go(); assert status(j) == "done"
    assert put_(atOnce=0).status_code == 422 and client.post(f"/admin/studio/work/{j}/stop", headers=admin).status_code == 409


def test_a_part_is_off_for_one_app_or_everyone(client, riya, admin):
    d = film(client, riya, clean=True)
    def layer(key, parts):
        r = client.put(f"/admin/config/{key}", headers=admin, json={"studioTools": {"project": {"parts": parts}}}); assert r.status_code == 200, r.text
    assert client.get("/studio/limits", headers=riya).json()["parts"]["clean"] is True
    layer("mode:hush", {"clean": False}); assert make(client, riya, d, side="hush").status_code == 403 and make(client, riya, d).status_code == 200
    assert client.put("/admin/config/base", headers=admin, json={"studioTools": {"project": {"parts": {"nothing": True}}}}).status_code == 400


def test_smart_parts_close_their_doors(client, riya, admin, monkeypatch):
    monkeypatch.setitem(BASE["features"], "studioSmart", True)
    assert client.get("/studio/brand", headers=riya).status_code == 200
    assert client.put("/admin/config/mode:glow", headers=admin, json={"studioTools": {"project": {"parts": {"brand": False, "styles": False}}}}).status_code == 200
    assert client.get("/studio/brand", headers=riya).status_code == 403 and client.get("/studio/styles", headers=riya).status_code == 403
    assert json.loads(client.get("/studio/limits", headers=riya).text)["parts"]["shorts"] is True


def test_a_person_hides_a_part_for_themselves_only(client, riya, admin):
    got = lambda: client.get("/studio/limits", headers=riya).json()["parts"]      # noqa: E731
    assert client.put("/studio/mine", headers=riya, json={"off": ["clean"]}).status_code == 200 and got()["clean"] is False and got()["brand"] is True
    assert client.put("/studio/mine", headers=riya, json={"off": ["rooms"]}).status_code == 422
    assert client.put("/admin/config/base", headers=admin, json={"studioTools": {"project": {"parts": {"brand": False}}}}).status_code == 200
    assert "brand" not in [x["key"] for x in client.get("/studio/mine", headers=riya).json()["items"]] and client.put("/studio/mine", headers=riya, json={"off": []}).status_code == 200 and got()["brand"] is False and got()["clean"] is True


def test_a_copy_for_ads_in_another_shape(client, riya, monkeypatch):
    d = film(client, riya); j = make(client, riya, d, shape="16:9", forAds=True).json()["id"]
    with SessionLocal() as db: v = db.get(M.KV, (SJ.NS, j)).value; assert v["forAds"] is False and v["params"]["shape"] == "16:9" and db.get(M.KV, ("studiodoc", j)).value["doc"]["shape"] == "16:9"      # ads are OFF
    client.post(f"/studio/jobs/{j}/cancel", headers=riya); monkeypatch.setitem(BASE["features"], "adworks.studioCreatives", True)
    from app.cache import cache
    cache.clear(); j = make(client, riya, d, forAds=True).json()["id"]
    with SessionLocal() as db: assert db.get(M.KV, (SJ.NS, j)).value["forAds"] is True


def test_the_workshop_values_have_limits_and_the_time_is_counted(client, admin):
    from app.studio_desk import LIMITS, RULES, took
    p = lambda **v: client.put("/admin/studio/desk", headers=admin, json=v)      # noqa: E731
    for k, (lo, hi) in LIMITS.items(): assert lo <= RULES[k] <= hi and p(**{k: lo}).json()["rules"][k] == lo and p(**{k: hi}).status_code == 200 and p(**{k: lo - 1}).status_code == 422 and p(**{k: hi + 1}).status_code == 422 and p(**{k: True}).status_code == 422
    assert p(people3dDevice="tpu").status_code == 422 and p(people3dNight=False).json()["rules"]["people3dNight"] is False
    now = M.now_ms(); add = lambda i, **v: M.KV(ns=SJ.NS, key=i, value={"id": i, "owner": "usr_riya", "at": now, "startedAt": now, "doneAt": now + 120_000, "status": "done", "type": "project", **v})      # noqa: E731
    with SessionLocal() as db:
        db.add_all([add("sj_t1"), add("sj_t2", status="failed"), add("sj_t3", type="people3d"), add("sj_t4", status="queued"), add("sj_t5", at=now - 10 ** 9)]); db.commit()
        assert took(db, now - 1000, now + 1000) == [{"what": "A film", "n": 2, "min": 4.0, "failed": 1}, {"what": "3D person", "n": 1, "min": 2.0, "failed": 0}]

def test_time_is_what_the_work_took_not_what_it_waited(client, monkeypatch):
    import time
    def one(j):
        time.sleep(.4)
        if j["id"] == "sj_3": raise SJ.CantMake("no")
        return {"out": "/media/x.mp4", "size": 1}
    monkeypatch.setitem(SJ.ENGINE, "fn", one); monkeypatch.setitem(SJ.ENGINE, "name", "t"); monkeypatch.setattr(SD, "waits", lambda db: None)
    with SessionLocal() as db:
        db.add_all([M.KV(ns=SJ.NS, key=f"sj_{i}", value={"id": f"sj_{i}", "owner": "usr_riya", "type": "export", "status": "queued", "at": M.now_ms(), "tries": 0, "params": {}}) for i in range(4)]); db.commit(); SJ.run_once(db)
        s = [db.get(M.KV, (SJ.NS, f"sj_{i}")).value["workSec"] for i in range(4)]; assert all(.4 <= x < 1.5 for x in s), s; x, = SD.took(db, 0, M.now_ms() + 1); assert (x["n"], x["failed"]) == (4, 1) and abs(x["min"] - sum(s) / 60) < .06
