"""R187: in CI a skip for a missing FFmpeg turns into a failure (conftest._ffmpeg_skip_is_a_failure); everywhere else it stays a skip."""
import types
from tests.conftest import _ffmpeg_skip_is_a_failure


def rep(skipped=True, why="ffmpeg not installed"):
    return types.SimpleNamespace(skipped=skipped, longrepr=("tests/x.py", 3, f"Skipped: {why}"))


def test_in_ci_without_ffmpeg_an_ffmpeg_skip_fails(monkeypatch):
    monkeypatch.setenv("CI", "true"); monkeypatch.setattr("shutil.which", lambda n: None)
    assert _ffmpeg_skip_is_a_failure(rep()) and _ffmpeg_skip_is_a_failure(rep(why="no ffmpeg here"))
    assert not _ffmpeg_skip_is_a_failure(rep(why="fonts not installed"))          # other skips stay skips
    assert not _ffmpeg_skip_is_a_failure(rep(skipped=False))


def test_outside_ci_or_with_ffmpeg_nothing_changes(monkeypatch):
    monkeypatch.delenv("CI", raising=False); monkeypatch.setattr("shutil.which", lambda n: None)
    assert not _ffmpeg_skip_is_a_failure(rep())
    monkeypatch.setenv("CI", "true"); monkeypatch.setattr("shutil.which", lambda n: "/usr/bin/" + n)
    assert not _ffmpeg_skip_is_a_failure(rep())
