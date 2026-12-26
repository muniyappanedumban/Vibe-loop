"""The 3D workshop (avatarWorkshop, OFF) with a pretend program: nothing is installed, and what comes back is opened and checked by the server."""
import json, os, stat, sys, time
import pytest
from app import models as M, people3d as P, studio_desk as SD, studio_jobs as SJ
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.shipped import RECIPE, line, put
from tests.test_rights import staff
J = "/admin/people3d/jobs"

PROGRAM = '''#!{py}
import json, os, sys, time, subprocess
a = dict(zip(sys.argv[1::2], sys.argv[2::2])); d = a["--out"]; how = open(os.path.join(a["--data"], "how")).read(); w = lambda n, b: open(os.path.join(d, n), "wb").write(b)
json.dump(sorted(os.environ), open(os.path.join(a["--data"], "env"), "w")); json.dump(a, open(os.path.join(a["--data"], "args"), "w")); w("progress.json", b'{{"n": 1, "of": 2}}')
if how == "slow": c = subprocess.Popen(["sleep", "60"]); open(os.path.join(a["--data"], "child"), "w").write(str(c.pid)); time.sleep(60)
if how == "error": print("Error: no such colour"); sys.exit(3)
if how == "silent": sys.exit(0)
from base64 import b64decode
png = b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")
w("meera.png", b"no picture" if how == "broken" else png); files = ["meera.png"]
if "blend" in a["--as"]: w("meera.blend", b"BLENDER-v405" + (b"x" * 11_000_000 if how == "big" else b"")); files.append("meera.blend")
if how == "ghost": files.append("other.png")
if how == "path": files.append("../../secret.png")
json.dump({{"files": files, "checks": [{{"key": "even", "ok": True, "says": "Left and right are alike"}}, {{"key": "frame", "ok": False, "says": "The head is cut off", "todo": "Move the camera back"}}, "rubbish"], "note": "tools"}}, open(os.path.join(d, "result.json"), "w"))
'''

@pytest.fixture
def shop(client, admin, monkeypatch, tmp_path):
    """The program registered, its test passed, the switch on, it is night and there is room."""
    put(monkeypatch, tmp_path, line()); root = tmp_path / "engines"; model = root / "people3d"; model.mkdir(parents=True); b = root / "rji-people3d"; b.write_text(PROGRAM.format(py=sys.executable)); b.chmod(b.stat().st_mode | stat.S_IXUSR)
    (model / "how").write_text("fine"); (model / "list.json").write_text(json.dumps({"kinds": ["png", "blend"], "poses": ["plain", "blink"], "moves": [], "people": [{"id": "meera", "sha256": RECIPE}, {"id": "stranger", "sha256": RECIPE}]}))
    monkeypatch.setenv("RJI_ENGINES_DIR", str(root)); monkeypatch.setattr(SD, "free_gb", lambda: 100.0); real = P.why_waiting; night = {"on": True}
    monkeypatch.setattr(P, "why_waiting", lambda db, test=False: None if (w := real(db, test)) == "night" and night["on"] else w)
    class X: how = staticmethod(lambda h: (model / "how").write_text(h)); data = model; bin = b; dark = night
    X.register = staticmethod(lambda **k: client.put("/admin/rji/studio", headers=admin, json={"people3dEngine": {"bin": str(b), "model": str(model), **k}})); return X

def go(stop=None):
    with SessionLocal() as db: return P.turn(db, stop)
def job(jid):
    with SessionLocal() as db: return db.get(M.KV, (SJ.NS, jid)).value
def change(jid, **v):
    with SessionLocal() as db: r = db.get(M.KV, (SJ.NS, jid)); r.value = {**r.value, **v}; db.commit()
def turned(client, admin, shop):
    assert shop.register().status_code == 200; r = client.post(J, headers=admin, json={"do": "test"}); assert r.status_code == 200, r.text; assert go() == r.json()["id"]; assert client.post(f"{J}/{r.json()['id']}", headers=admin, json={"do": "ok"}).status_code == 200
    r = client.put("/admin/config/base", headers=admin, json={"features": {"avatarWorkshop": True}}); assert r.status_code == 200, r.text
def order(client, admin, **b): return client.post(J, headers=admin, json={"do": "make", "person": "meera", "as": ["png", "blend"], "poses": ["plain", "blink"], **b})


def test_off_and_not_installed_by_default(client, admin, riya):
    assert BASE["features"]["avatarWorkshop"] is False; d = client.get("/admin/people3d", headers=admin).json(); assert (d["on"], d["installed"], d["ready"], d["kinds"], d["jobs"]) == (False, False, False, [], []) and d["waits"] in ("off", "stopped")
    for m, u in (("GET", "/admin/people3d"), ("POST", J), ("GET", J + "/sj_x/file/a.png"), ("POST", J + "/sj_x")): assert client.request(m, u, headers=riya, json={"do": "test"} if m == "POST" else None).status_code == 403, u
    assert client.post(J, headers=admin, json={"do": "test"}).status_code == 409 and go() is None
    for layer in ("base", "plan:plus", "mode:glow"): r = client.put(f"/admin/config/{layer}", headers=admin, json={"features": {"avatarWorkshop": True}}); assert r.status_code == 409 and "not installed" in r.json()["detail"]
    assert client.put("/admin/config/base", headers=admin, json={"features": {"avatarWorkshop": False}}).status_code == 200

def test_the_test_picture_opens_the_switch_and_another_place_closes_it(client, admin, shop):
    assert shop.register(bin="/bin/ls").status_code == 422 and shop.register().status_code == 200
    r = client.put("/admin/config/base", headers=admin, json={"features": {"avatarWorkshop": True}}); assert r.status_code == 409 and "test picture" in r.json()["detail"]
    turned(client, admin, shop); d = client.get("/admin/people3d", headers=admin).json(); assert d["on"] and d["ready"] and d["test"]["ok"] and d["today"] == 0 and d["jobs"][0]["checks"][0] == {"key": "even", "ok": True, "says": "Left and right are alike"}
    a = json.loads((shop.data / "args").read_text()); assert a["--side"] == "256" and a["--samples"] == "16"
    client.put("/admin/studio/desk", headers=admin, json={"people3dDevice": "gpu"}); assert client.get("/admin/people3d", headers=admin).json()["ready"] is False and order(client, admin).status_code == 409
    client.put("/admin/studio/desk", headers=admin, json={"people3dDevice": "cpu"}); shop.register(); assert client.get("/admin/people3d", headers=admin).json()["test"] is None

def test_a_job_is_made_checked_and_waits_for_a_persons_eye(client, admin, riya, shop, monkeypatch):
    monkeypatch.setenv("MY_SECRET_KEY", "x"); turned(client, admin, shop); r = order(client, admin); jid = r.json()["id"]; assert r.status_code == 200 and go() == jid; j = job(jid)
    assert j["status"] == "done" and j["look"] == "checking" and [f["name"] for f in j["files"]] == ["meera.png", "meera.blend"] and {x["key"]: x["ok"] for x in j["checks"]} == {"even": True, "frame": False, "source": True} and sorted(os.listdir(P.folder(jid))) == ["meera.blend", "meera.png"]
    assert not {"MY_SECRET_KEY", "DATABASE_URL", "RJI_ENGINES_DIR"} & set(json.loads((shop.data / "env").read_text()))
    f = client.get(f"{J}/{jid}/file/meera.png", headers=admin); assert f.status_code == 200 and "attachment" in f.headers["content-disposition"] and "no-store" in f.headers["cache-control"]
    assert [client.get(f"{J}/{jid}/file/{n}", headers=admin).status_code for n in ("log.txt", "..%2F..%2Fx.png", "other.png")] == [404] * 3 and client.get(f"{J}/{jid}/file/meera.png", headers=riya).status_code == 403
    say = lambda **b: client.post(f"{J}/{jid}", headers=admin, json=b).status_code      # noqa: E731
    assert say(do="mend") == 400 and say(do="mend", why="The eyes look tired") == 200 and job(jid)["look"] == "mend" and say(do="ok") == 200
    assert all(x["id"] != jid for x in client.get("/studio/jobs", headers=admin).json()["items"])
    with SessionLocal() as db: assert not db.query(M.MediaFile).filter(M.MediaFile.name.like("meera%")).count() and not db.query(M.Notice).filter(M.Notice.title.like("%Studio job%")).count()
    assert say(do="drop") == 200 and not os.path.exists(P.folder(jid)) and client.get(f"{J}/{jid}/file/meera.png", headers=admin).status_code == 404

@pytest.mark.parametrize("bad,code", [({"person": "stranger"}, 404), ({"person": "nobody"}, 404), ({"person": "../x"}, 422), ({"person": ""}, 404), ({"photo": "/media/a.jpg"}, 422), ({"as": ["glb"]}, 409), ({"as": ["exe"]}, 422), ({"as": []}, 422), ({"poses": ["fly"]}, 400), ({"move": "dance"}, 400)])
def test_only_our_own_people_and_what_the_program_knows(client, admin, shop, bad, code): turned(client, admin, shop); assert order(client, admin, **bad).status_code == code

@pytest.mark.parametrize("how,word", [("broken", "broken png"), ("ghost", "not there"), ("path", "not there"), ("silent", "without saying"), ("error", "with an error"), ("big", "10 MB")])
def test_what_comes_back_wrong_fails_once_in_plain_words(client, admin, shop, how, word):
    turned(client, admin, shop); client.put("/admin/studio/desk", headers=admin, json={"people3dMostMb": 10}); shop.how(how); jid = order(client, admin).json()["id"]; go(); j = job(jid)
    assert j["status"] == "failed" and word in j["error"] and not os.path.exists(P.folder(jid)) and go() is None and (how != "error" or j["log"] == "Error: no such colour")

def _gone(pid):
    for _ in range(50):
        try: os.kill(pid, 0); time.sleep(.1)
        except ProcessLookupError: return True
    return False

@pytest.mark.parametrize("why", ["time", "stop", "off", "server", "emergency"])
def test_the_limit_stop_the_switch_and_a_closing_server_end_everything_it_started(client, admin, shop, why, monkeypatch):
    import threading
    turned(client, admin, shop); shop.how("slow"); jid = order(client, admin).json()["id"]; stop = threading.Event(); real = P._alive
    def alive(j, n):
        real(j, n)
        if not (shop.data / "child").exists(): return
        if why == "stop": assert client.post(f"/admin/studio/work/{jid}/stop", headers=admin).status_code == 200
        if why == "off": assert client.put("/admin/config/base", headers=admin, json={"features": {"avatarWorkshop": False}}).status_code == 200
        if why == "server": stop.set()
        if why == "emergency":
            with SessionLocal() as db: db.merge(M.KV(ns="kill", key="ai_generation", value={"on": True})); db.commit()
    monkeypatch.setattr(P, "_alive", alive)
    if why == "time": monkeypatch.setattr(SD, "rules", lambda db, r=SD.rules: {**r(db), "people3dMaxMin": .07})
    t = time.monotonic(); go(stop); assert time.monotonic() - t < 25 and _gone(int((shop.data / "child").read_text())); j = job(jid)
    assert j["status"] == {"time": "failed", "stop": "cancelled"}.get(why, "queued") and int(j["tries"]) == 0
    if why == "off": assert go() is None and job(jid)["status"] == "queued"      # what waits doesn't start while it is off
    if why == "emergency":
        assert go() is None and client.get("/admin/people3d", headers=admin).json()["waits"] == "stopped" and order(client, admin).status_code == 503 and client.post(J, headers=admin, json={"do": "test"}).status_code == 503
        with SessionLocal() as db: db.merge(M.KV(ns="kill", key="ai_generation", value={"on": False})); db.commit()
        shop.how("fine"); assert go() == jid and job(jid)["status"] == "done"      # nothing was lost

def test_nights_days_and_a_full_day(client, admin, shop):
    turned(client, admin, shop); shop.dark["on"] = False; import datetime as dt; hour = dt.datetime.now(P.IST).hour; jid = order(client, admin).json()["id"]
    if not 1 <= hour < 5: assert go() is None and client.get("/admin/people3d", headers=admin).json()["waits"] == "night"
    client.put("/admin/studio/desk", headers=admin, json={"people3dNight": False, "people3dPerDay": 1}); assert go() == jid and order(client, admin).status_code == 429
    change(jid, status="failed"); assert client.post(f"/admin/studio/work/{jid}/again", headers=admin).status_code == 429      # Try again asks the same questions
    client.put("/admin/studio/desk", headers=admin, json={"people3dPerDay": 5}); assert client.post(f"/admin/studio/work/{jid}/again", headers=admin).status_code == 200 and job(jid)["status"] == "queued"

def test_little_memory_little_room_and_the_stop_button(client, admin, shop, monkeypatch):
    from app import rji_gateway as G
    turned(client, admin, shop); jid = order(client, admin).json()["id"]; w = lambda: client.get("/admin/people3d", headers=admin).json()["waits"]      # noqa: E731
    monkeypatch.setattr(G, "free_ram_mb", lambda: 1900); assert go() is None and w() == "memory"; monkeypatch.setattr(G, "free_ram_mb", lambda: None)
    monkeypatch.setattr(SD, "free_gb", lambda: 1.0); assert go() is None and w() == "space"; monkeypatch.setattr(SD, "free_gb", lambda: 100.0)
    change(jid, status="running", startedAt=M.now_ms(), seen=M.now_ms()); client.post("/admin/studio/stop", headers=admin); assert job(jid)["status"] == "queued" and w() == "stopped" and go() is None

def test_a_server_that_died_twice_is_not_tried_for_ever(client, admin, shop):
    turned(client, admin, shop); shop.how("silent"); jid = order(client, admin).json()["id"]; now = M.now_ms()
    change(jid, status="running", startedAt=now, seen=now); assert go() is None and job(jid)["status"] == "running"      # alive elsewhere: left alone
    with SessionLocal() as db: r = db.get(M.KV, (SJ.NS, jid)); r.value = {**r.value, "seen": now - 200_000}; db.commit(); P.lost(db); assert db.get(M.KV, (SJ.NS, jid)).value["status"] == "queued"
    change(jid, status="running", startedAt=now, seen=now - 200_000)
    assert go() is None and job(jid)["status"] == "failed" and "smaller" in job(jid)["error"]

def test_films_and_3d_work_leave_each_other_alone(client, admin, shop, monkeypatch):
    turned(client, admin, shop); jid = order(client, admin).json()["id"]; seen = []; monkeypatch.setitem(SJ.ENGINE, "fn", lambda j: seen.append(j["id"]) or {"out": "/media/x.mp4", "size": 1}); monkeypatch.setitem(SJ.ENGINE, "name", "test"); monkeypatch.setattr(SD, "busy", lambda: 1.0)
    change(jid, status="running", startedAt=1, seen=M.now_ms()); client.put("/admin/studio/desk", headers=admin, json={"atOnce": 1})
    with SessionLocal() as db: db.add(M.KV(ns=SJ.NS, key="sj_film", value={"id": "sj_film", "owner": "usr_riya", "type": "export", "status": "queued", "at": M.now_ms(), "tries": 0, "params": {}})); db.commit(); assert SJ.run_once(db) == 1
    assert seen == ["sj_film"] and job(jid)["status"] == "running"

def test_old_work_and_the_work_of_an_erased_account_go(client, admin, shop):
    turned(client, admin, shop); a, b = (order(client, admin).json()["id"] for _ in "ab"); go(); go()
    with SessionLocal() as db: P.sweep(db)
    assert os.path.isdir(P.folder(a)) and os.path.isdir(P.folder(b)); change(a, at=M.now_ms() - 91 * 86_400_000)
    with SessionLocal() as db: P.sweep(db)
    assert not os.path.exists(P.folder(a)) and os.path.isdir(P.folder(b))
    with SessionLocal() as db: SJ.erase(db, job(b)["owner"]); db.commit(); P.sweep(db)
    assert not os.path.exists(P.folder(b))

def test_staff_who_may_only_read(client, admin, shop):
    turned(client, admin, shop); c = staff(client, "u6", "auditor"); assert client.get("/admin/people3d", headers=c).status_code == 200 and client.post(J, headers=c, json={"do": "test"}).status_code == 403


# ---------- 26 Dec, an independent review ----------
def test_a_waiting_test_picture_says_its_own_reason(client, admin, shop, monkeypatch):
    from app import rji_gateway as G
    shop.register(); monkeypatch.setattr(G, "free_ram_mb", lambda: 1500); assert client.post(J, headers=admin, json={"do": "test"}).json()["status"] == "queued" and go() is None
    d = client.get("/admin/people3d", headers=admin).json(); assert d["waits"] == "off" and d["testWaits"] == "memory"

def test_only_a_persons_good_on_the_test_picture_opens_the_switch(client, admin, shop):
    turn = lambda: client.put("/admin/config/base", headers=admin, json={"features": {"avatarWorkshop": True}}).status_code      # noqa: E731
    shop.register(); a = client.post(J, headers=admin, json={"do": "test"}).json()["id"]; go(); say = lambda i, **b: client.post(f"{J}/{i}", headers=admin, json=b)      # noqa: E731
    assert turn() == 409 and say(a, do="mend", why="all black").status_code == 200 and turn() == 409
    b = client.post(J, headers=admin, json={"do": "test"}).json()["id"]; go(); say(a, do="ok"); assert turn() == 409      # an older picture says nothing about the newest test
    say(b, do="ok"); assert turn() == 200

def test_ordered_work_does_not_run_with_a_program_nobody_tested(client, admin, shop):
    turned(client, admin, shop); jid = order(client, admin).json()["id"]; shop.register(); assert go() is None and job(jid)["status"] == "queued" and client.get("/admin/people3d", headers=admin).json()["waits"] == "test"

def test_a_day_counts_what_was_thrown_away_and_tried_again(client, admin, shop):
    turned(client, admin, shop); client.put("/admin/studio/desk", headers=admin, json={"people3dPerDay": 1}); jid = order(client, admin).json()["id"]; go(); assert job(jid)["status"] == "done"
    client.post(f"{J}/{jid}", headers=admin, json={"do": "drop"}); assert order(client, admin).status_code == 429
    client.put("/admin/studio/desk", headers=admin, json={"people3dPerDay": 3}); shop.how("error"); jid = order(client, admin).json()["id"]; k = 0
    for _ in range(4): go(); k += client.post(f"/admin/studio/work/{jid}/again", headers=admin).status_code == 200
    assert k == 1 and client.get("/admin/people3d", headers=admin).json()["today"] == 3

def test_a_new_leader_never_starts_a_second_drawing(client, admin, shop):
    turned(client, admin, shop); a, b = (order(client, admin).json()["id"] for _ in "ab"); change(a, status="running", startedAt=M.now_ms(), seen=M.now_ms()); assert go() is None and job(b)["status"] == "queued"
    change(a, status="done"); assert go() == b

def test_two_servers_at_the_same_moment_start_one(client, admin, shop):
    import threading
    turned(client, admin, shop); shop.how("slow"); ids = [order(client, admin).json()["id"] for _ in "ab"]; stop = threading.Event(); ts = [threading.Thread(target=go, args=(stop,)) for _ in "ab"]; [t.start() for t in ts]
    try:
        for _ in range(60):
            if (shop.data / "child").exists(): break
            time.sleep(.2)
        time.sleep(1); assert sorted(job(i)["status"] for i in ids) == ["queued", "running"]
    finally: stop.set(); [t.join() for t in ts]

def test_waiting_drawings_are_no_alarm(client, admin, shop):
    from app import watch
    turned(client, admin, shop); jid = order(client, admin).json()["id"]; change(jid, at=M.now_ms() - 3 * 3600_000)
    with SessionLocal() as db:
        assert "studio jobs" not in str(watch._waiting(db)); db.add(M.KV(ns=SJ.NS, key="sj_f", value={"id": "sj_f", "type": "export", "status": "queued", "at": M.now_ms() - 3 * 3600_000})); db.commit(); assert "1 studio jobs" in str(watch._waiting(db))

def test_all_drawings_together_have_a_limit(client, admin, shop):
    turned(client, admin, shop); jid = order(client, admin).json()["id"]; client.put("/admin/studio/desk", headers=admin, json={"people3dTotalGb": 3, "people3dMostMb": 2000}); d = P.folder("sj_old"); os.makedirs(d)
    with open(os.path.join(d, "x.blend"), "wb") as f: f.truncate(1200 * 1024 ** 2)      # an empty stretch: takes no room on this disk
    assert go() is None and client.get("/admin/people3d", headers=admin).json()["waits"] == "full"; os.remove(os.path.join(d, "x.blend")); assert go() == jid

def test_a_file_that_goes_while_it_is_weighed(tmp_path, monkeypatch):
    (tmp_path / "a").write_bytes(b"12345"); monkeypatch.setattr(P.os, "walk", lambda d: [(str(tmp_path), [], ["gone", "a"])]); assert P._weigh(str(tmp_path)) == 5

def test_the_price_of_an_hour_is_the_owners_own_or_not_known(client, admin, shop):
    from app.db import SessionLocal; from app import models as M
    see = lambda h=admin: {k: v for k, v in client.get("/admin/people3d", headers=h).json().items() if k in ("money", "hourPaise")}      # noqa: E731
    with SessionLocal() as db: r = db.get(M.KV, ("settings", "mediaCostRates")); was = r and dict(r.value or {}); db.merge(M.KV(ns="settings", key="mediaCostRates", value={**(was or {}), "workPerHour": 0})); db.commit()
    try:
        assert see() == {"money": True, "hourPaise": None}
        with SessionLocal() as db: db.merge(M.KV(ns="settings", key="mediaCostRates", value={**(was or {}), "workPerHour": 4000})); db.commit()
        assert see()["hourPaise"] == 4000
        from app.perms import role_perms; seen = set()
        for role in ("config_manager", "auditor"):
            with SessionLocal() as db: may = "finance.read" in role_perms(db, role)
            c = staff(client, "u6", role); assert see(c) == ({"money": True, "hourPaise": 4000} if may else {"money": False, "hourPaise": None}), role; seen.add(may)
        assert False in seen
    finally:
        with SessionLocal() as db:
            if was is None: db.delete(db.get(M.KV, ("settings", "mediaCostRates")))
            else: db.merge(M.KV(ns="settings", key="mediaCostRates", value=was))
            db.commit()
