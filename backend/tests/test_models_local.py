"""The model folder list: staff only; six rows, each with a switch, a licence and what waits; nothing ready without its file; selfieCutout is OFF."""
import re
from app.config_resolver import BASE
from app.feature_registry import META


def test_local_models_list(client, riya, admin, monkeypatch, tmp_path):
    assert BASE["features"]["selfieCutout"] is False and META["selfieCutout"][0] == "glow"
    assert client.get("/admin/models/local", headers=riya).status_code in (401, 403)
    from app import models_local as ML
    monkeypatch.setattr(ML, "DIR", str(tmp_path)); monkeypatch.delenv("WHISPER_MODEL", raising=False); monkeypatch.delenv("OLLAMA_URL", raising=False)
    r = client.get("/admin/models/local", headers=admin); assert r.status_code == 200
    d = r.json(); ids = [x["id"] for x in d["items"]]
    assert ids == ["qwen-phone", "qwen-server", "whisper-small", "selfie-segmenter", "ffmpeg-lgpl", "raji-wake-words"]
    for x in d["items"]:
        assert x["switches"] and x["licence"] and isinstance(x["waits"], list) and x["ready"] == (x["present"] and not x["waits"])
        assert x["program"] and not re.search(r"(?i)qwen|whisper|ollama|vosk|ffmpeg|mediapipe|tflite", x["name"])      # owner 28 Dec: plain label on the screen; the program's own name sits beside it
    q = next(x for x in d["items"] if x["id"] == "qwen-phone"); assert q["present"] is False and q["ready"] is False and any(".gguf" in w for w in q["waits"])
    (tmp_path / "selfie_segmenter").mkdir(); (tmp_path / "selfie_segmenter" / "selfie_segmenter.tflite").write_bytes(b"x" * 10)
    s = next(x for x in client.get("/admin/models/local", headers=admin).json()["items"] if x["id"] == "selfie-segmenter")
    assert s["present"] is True and s["ready"] is False and s["on"] is False       # the file is there; the reader of it is not
    assert "local" in client.get("/admin/rji/models", headers=admin).json()
