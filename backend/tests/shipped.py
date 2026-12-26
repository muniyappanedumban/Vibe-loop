"""A small written list for tests: the real one is written by scripts/shipped_assets.py when the lanes are joined. Files are real pictures of the app."""
import hashlib, json
from app import rights as R

RECIPE = "a" * 64
def line(i="longHair", kind="avatar", **kw):
    f = {"file": "backend/app/assets/live/a/p_meera.webp", "sha256": "1" * 64, "bytes": 5}
    x = {"id": i, "type": kind, "title": "Long black hair and a teal top", "holder": "LoopVib", "source": "own", "licence": "LoopVib's own", "licenceUrl": "", "credit": "", "evidence": "tools/people3d/people/meera.json", "note": "", "files": [f], **kw}
    if kind == "avatar": x = {"age": 24, "says": "Long black hair and a teal top", "recipe": {"file": "tools/people3d/people/meera.json", "sha256": RECIPE}, "checks": [{"key": "even", "ok": True, "says": "Left and right are alike"}, {"key": "eyesShut", "ok": False, "says": "The eyes can shut", "todo": "Lower eyeWide"}], "checked": "2026-12-26", **x}
    x["sha256"] = kw.get("sha256") or hashlib.sha256(json.dumps(x["files"]).encode()).hexdigest(); return x

_n = [0]
def put(monkeypatch, tmp_path, *lines):
    _n[0] += 1; p = tmp_path / f"shipped{_n[0]}.json"; p.write_text(json.dumps({"v": "t", "rule": "No photo of a real person is used or shipped.", "assets": list(lines)})); monkeypatch.setattr(R, "SHIPPED", p); R._kept["at"] = None
