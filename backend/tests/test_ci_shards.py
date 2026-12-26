"""CI test split (scripts/ci_shards.py): every file runs exactly once, no shard is far heavier than the rest, and the workflow uses one number."""
import importlib.util, json, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("ci_shards", ROOT / "scripts" / "ci_shards.py"); S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
CI = (ROOT.parent / ".github" / "workflows" / "ci.yml").read_text()


def test_every_file_is_in_exactly_one_shard_and_the_work_is_even():
    n = int(re.search(r"ci_shards\.py \"\$SHARD\" (\d+)", CI)[1]); plan = S.plan(n); known = json.loads(S.TIMES.read_text())
    assert sorted(f for p in plan for f in p) == S.files()
    load = [sum(S.seconds(f, known) for f in p) for p in plan]
    assert max(load) <= 1.15 * sum(load) / n, load
    assert json.loads("[" + re.search(r"matrix: \{ shard: \[([^\]]+)\]", CI)[1] + "]") == list(range(1, n + 1))      # the matrix starts every one of them
    assert f"Backend tests (${{{{ matrix.shard }}}}/{n})" in CI


def test_recorded_times_are_read_from_junit(tmp_path, monkeypatch):
    t = tmp_path / "t.json"; t.write_text('{"tests/gone.py": 5, "tests/test_ci_shards.py": 99}'); monkeypatch.setattr(S, "TIMES", t)
    (tmp_path / "a.xml").write_text('<testsuites><testsuite><testcase classname="tests.test_ci_shards" name="a" time="1.5"/><testcase classname="tests.test_ci_shards.TestX" name="b" time="2"/></testsuite></testsuites>')
    assert S.record(str(tmp_path)) == 1 and json.loads(t.read_text()) == {"tests/test_ci_shards.py": 3.5}


def test_of_several_runs_the_middle_time_counts(tmp_path, monkeypatch):
    """One run came to a slow machine: its times do not decide."""
    t = tmp_path / "t.json"; monkeypatch.setattr(S, "TIMES", t)
    for run, sec in (("101", 10), ("102", 11), ("103", 30)):
        (tmp_path / "all" / run / "backend-times-1").mkdir(parents=True)
        (tmp_path / "all" / run / "backend-times-1" / "times-1.xml").write_text(f'<testsuites><testsuite><testcase classname="tests.test_ci_shards" name="a" time="{sec}"/><testcase classname="tests.test_ci_shards" name="b" time="1"/></testsuite></testsuites>')
    assert S.record(str(tmp_path / "all")) == 1 and json.loads(t.read_text()) == {"tests/test_ci_shards.py": 12.0}


def test_recorded_times_are_read_from_the_log_too(tmp_path, monkeypatch, capsys):
    """CI writes one line in each shard's log, so the split can be made even again without downloading anything."""
    import io, sys
    (tmp_path / "a.xml").write_text('<testsuites><testsuite><testcase classname="tests.test_ci_shards" name="a" time="1.5"/><testcase classname="tests.gone" name="b" time="2"/></testsuite></testsuites>')
    line = "CI_TIMES " + json.dumps(S.times(tmp_path / "a.xml", set(S.files()), {})); t = tmp_path / "t.json"; monkeypatch.setattr(S, "TIMES", t)
    monkeypatch.setattr(sys, "stdin", io.StringIO(f"Backend tests (3/16)\t2026-12-26T04:00:00Z {line}\nshard 4: CI_TIMES {{\"tests/test_ci_sh\n"))
    assert S.record("-") == 1 and json.loads(t.read_text()) == {"tests/test_ci_shards.py": 1.5}
    assert "ci_shards.py --print" in CI
