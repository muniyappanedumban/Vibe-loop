"""scripts/wake_files.py: the list the admin saves for "Hello RAJI", and whether the model knows the words."""
import hashlib, importlib.util, pathlib
import pytest
spec = importlib.util.spec_from_file_location("wake_files", pathlib.Path(__file__).resolve().parents[2] / "scripts/wake_files.py"); W = importlib.util.module_from_spec(spec); spec.loader.exec_module(W)

def test_list_is_what_the_server_takes_and_words_are_looked_up(tmp_path):
    from app.rji_voice import WakeModelIn
    (tmp_path / "graph").mkdir(); (tmp_path / "graph/Gr.fst").write_bytes(b"x\x05\x00\x00\x00hello\x09\x00\x00\x00"); (tmp_path / "am.mdl").write_bytes(b"m"); (tmp_path / "README").write_text("r")
    m = W.manifest(tmp_path, "https://x.test/wake/", "v1"); assert WakeModelIn(**m).files[0].sha256 == hashlib.sha256(b"m").hexdigest() and [f["url"] for f in m["files"]] == ["https://x.test/wake/am.mdl", "https://x.test/wake/graph/Gr.fst"]
    assert W.known(tmp_path) == {"hello": True, "hey": False, "raji": False}
    with pytest.raises(SystemExit): W.manifest(tmp_path, "http://x.test", "v1")
