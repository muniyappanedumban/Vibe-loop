"""One list of the automatic jobs (jobsDesk, OFF): hold back, wake early, never what protects people, the law or money."""
import threading, time
import pytest
from app import job_control as JC, jobs
from tests.test_trust_safety import cfg

WHY = {"reason": "a test of the list"}

@pytest.fixture(autouse=True)
def clean(monkeypatch):
    monkeypatch.setattr(JC, "_seen", {"at": -1e9, "off": set(), "now": {}}); monkeypatch.setattr(jobs, "_expected", {"hiring": 0.0, "purge": 0.0, "subs": 0.0}); monkeypatch.setattr(jobs, "_beats", {}); monkeypatch.setattr(jobs, "_redis", lambda: None)

def row(d, n): return next(x for x in d["items"] if x["id"] == n)


def test_staff_hold_back_and_wake_only_what_is_safe(client, admin, riya):
    assert client.get("/admin/auto-jobs", headers=riya).status_code in (401, 403)
    assert client.put("/admin/auto-jobs/hiring", headers=admin, json={"on": False, **WHY}).status_code == 409      # switch off
    assert client.get("/admin/auto-jobs", headers=admin).json()["on"] is False
    cfg(client, admin, {"features": {"jobsDesk": True}})
    assert client.put("/admin/auto-jobs/nothing", headers=admin, json={"on": False, **WHY}).status_code == 404
    assert client.put("/admin/auto-jobs/hiring", headers=admin, json={"on": False}).status_code == 422              # a reason is needed
    assert client.put("/admin/auto-jobs/purge", headers=admin, json={"on": False, **WHY}).status_code == 409
    assert client.post("/admin/auto-jobs/subs/run", headers=admin, json=WHY).status_code == 409                    # takes money
    d = client.put("/admin/auto-jobs/hiring", headers=admin, json={"on": False, **WHY}).json(); assert row(d, "hiring")["on"] is False and row(d, "purge")["kept"] and JC.held("hiring")
    assert client.post("/admin/auto-jobs/hiring/run", headers=admin, json=WHY).status_code == 409
    cfg(client, admin, {"features": {"jobsDesk": False}}); JC.state(fresh=True); assert not JC.held("hiring")      # the list off: nothing is held
    cfg(client, admin, {"features": {"jobsDesk": True}}); client.put("/admin/auto-jobs/hiring", headers=admin, json={"on": True, **WHY}); assert not JC.held("hiring")
    t = int(time.time() * 1000) - 5; assert client.post("/admin/auto-jobs/hiring/run", headers=admin, json=WHY).status_code == 200 and JC.woken("hiring", t)
    assert client.post("/admin/auto-jobs/hiring/run", headers=admin, json=WHY).status_code == 429
    assert not JC.woken("hiring", int(time.time() * 1000) + 5_000)                                                   # one request, one run
    assert client.put("/admin/auto-jobs/hiring", headers=admin, json={"on": False, **WHY}).status_code == 200


def test_the_waiting_ends_early_and_a_held_job_rests(monkeypatch):
    st = threading.Event(); monkeypatch.setattr(JC, "woken", lambda n, s: True); monkeypatch.setattr(JC, "held", lambda n: False)
    a = time.monotonic(); assert jobs._nap("hiring", st, 600) is False and time.monotonic() - a < 1
    monkeypatch.setattr(JC, "held", lambda n: True); threading.Timer(0.2, st.set).start(); assert jobs._nap("hiring", st, 600) is True      # rests until the program stops
    assert jobs._beats["hiring"]["interval"] == 60 and not jobs.beats()["hiring"]["stale"]                           # held is not late


def test_every_job_has_a_name_and_a_lost_database_changes_nothing(monkeypatch):
    import re; from pathlib import Path
    text = Path(JC.__file__).with_name("main.py").read_text(); names = set(re.findall(r"""jobs\.start\(\s*["']([\w-]+)""", text)); assert names - set(JC.NAMES) == set(), names - set(JC.NAMES)
    JC._seen.update(at=-1e9, off={"hiring"})
    def gone(): raise RuntimeError("gone")
    monkeypatch.setattr("app.db.SessionLocal", gone); assert JC.held("hiring")
