"""Every background job is started by main.start_loops, which the production worker runs (app/worker.py). No database needed."""
import ast
import pathlib
import threading
from app import jobs, main

APP = pathlib.Path(main.__file__).parent
HELPERS = {"app.main.start_loops", "app.safe_arrival._loop", "app.after_restore.when_ready", "app.module_stats.run"}      # they start or run the others (when_ready starts start_loops; module_stats.loop calls run)


def started(monkeypatch):
    seen = {}
    monkeypatch.setattr(jobs, "start", lambda name, fn, stop, *a, **k: seen.setdefault(name, (fn, k)))
    main.start_loops(threading.Event()); return seen


def test_every_loop_in_the_code_is_started(monkeypatch):
    """A loop is a top-level function whose first argument is `stop`."""
    have = {f"{fn.__module__}.{fn.__name__}" for fn, _ in started(monkeypatch).values()}
    want = {f"app.{'.'.join(f.relative_to(APP).with_suffix('').parts)}.{x.name}" for f in APP.rglob("*.py") for x in ast.parse(f.read_text()).body
            if isinstance(x, ast.FunctionDef) and x.args.args and x.args.args[0].arg == "stop"}
    assert len(want) > 20 and not want - have - HELPERS, f"nothing starts: {sorted(want - have - HELPERS)}"


def test_no_module_starts_its_own_thread():
    """Such a job runs once in every process, also where WORKER_MODE=off: people got the same push three times."""
    def own(x):
        if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)): return False
        return isinstance(x, ast.Call) and (getattr(x.func, "attr", "") or getattr(x.func, "id", "")) in ("Thread", "Timer") or any(own(c) for c in ast.iter_child_nodes(x))
    assert [f.name for f in APP.rglob("*.py") if own(ast.parse(f.read_text()))] == []


def test_one_leader_for_what_tells_people(monkeypatch):
    s = started(monkeypatch)
    for n in ("addons-b8", "addons-b15", "schedule", "chatdue", "hiring", "deadletter"): assert s[n][1].get("leader", True), n


def test_a_crashed_loop_without_a_leader_starts_again(monkeypatch):
    n = []; stop = threading.Event(); monkeypatch.setattr(stop, "wait", lambda s=None: False)
    def fn(_st):
        n.append(1)
        if len(n) < 3: raise RuntimeError("x")
    jobs._run("t_again", fn, stop, (), leader=False)
    assert len(n) == 3


def test_one_step_that_fails_does_not_stop_the_next():
    did = []
    from types import SimpleNamespace
    db = SimpleNamespace(rollback=lambda: did.append("rollback"))
    def bad(db): raise RuntimeError("x")
    def good(db): did.append("good")
    jobs.each(db, bad, good)
    assert did == ["rollback", "good"]


def test_a_failing_job_reaches_the_admin(monkeypatch):
    from app import observability as O
    got = []; monkeypatch.setattr(O, "capture", lambda source, message, stack="", **k: got.append((source, message, stack)))
    monkeypatch.setattr(jobs, "_redis", lambda: None); monkeypatch.setattr(jobs, "MODE", "all")
    runs = []; stop = threading.Event()
    monkeypatch.setattr(jobs, "_nap", lambda name, ev, s: False)      # the waiting is cut into pieces of ten seconds (job_control)
    def fn(st):
        for _ in range(2):
            try: raise RuntimeError("no table")
            except Exception: jobs.log.exception("round failed")
            st.wait(60); runs.append(jobs.beats()["t_bad"]["fails"])
        st.wait(60); runs.append(jobs.beats()["t_bad"]["fails"])
    try:
        jobs.start("t_bad", fn, stop, leader=False).join(10)
        assert runs == [1, 2, 0]
        assert len(got) == 1 and got[0][0] == "job" and "t_bad: round failed" in got[0][1] and "no table" in got[0][2]   # once in 10 minutes
    finally:
        for d in (jobs._expected, jobs._beats, jobs._fails, jobs._told): d.pop("t_bad", None)


def test_a_job_that_never_ran_is_reported(monkeypatch):
    monkeypatch.setattr(jobs, "_redis", lambda: None); monkeypatch.setattr(jobs, "MODE", "all")
    monkeypatch.setitem(jobs._expected, "t_never", 0.0)
    assert jobs.beats()["t_never"]["stale"]
    monkeypatch.setattr(jobs, "_elsewhere", {"t_never"}); assert "t_never" not in jobs.beats()
