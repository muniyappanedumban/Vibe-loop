"""CodeQL path-injection: media names never leave their folder."""
import os
from app.storage import inside


def test_inside_keeps_names_in_the_folder(tmp_path):
    d = str(tmp_path)
    assert inside(d, "abc.mp4") == os.path.join(os.path.realpath(d), "abc.mp4")
    for bad in ("..", "../x", "/etc/passwd", "a/../../x", ""):
        assert inside(d, bad) is None
    os.symlink("/etc", os.path.join(d, "out"))
    assert inside(d, "out/passwd") is None


def test_render_path_of_refuses_escape():
    from app.render import path_of
    assert path_of("/media/..") is None
    assert path_of("") is None
