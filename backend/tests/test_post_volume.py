"""How loud a posted video is (features.postVolume, OFF): no sound leaves the sound out of the file, louder never crackles, off = as filmed."""
import pytest
from types import SimpleNamespace as NS
from app import models as M, realtime, render as R
from app.config_resolver import BASE
from app.db import SessionLocal
from app.main import VideoEdit

def test_starts_off(): assert BASE["features"]["postVolume"] is False

def test_the_command():
    cmd = lambda v: " ".join(R.build_cmd("in.mp4", "out.mp4", {} if v is None else {"volume": v}, True))
    assert cmd(None) == cmd(100) and "volume=" not in cmd(100) and "-c:a aac" in cmd(100)
    assert "-an" in cmd(0).split() and "aac" not in cmd(0)
    assert "volume=0.5" in cmd(50) and "alimiter" not in cmd(50) and "volume=2,alimiter" in cmd(200)
    assert "volume=" not in " ".join(R.build_cmd("in.mp4", "out.mp4", {"volume": "9; rm"}, True))

def test_only_these_steps():
    assert VideoEdit(trimEnd=5).volume == 100 and VideoEdit(trimEnd=5, volume=0).volume == 0
    for bad in (-1, 30, 900):
        with pytest.raises(ValueError): VideoEdit(trimEnd=5, volume=bad)

def test_the_switch_decides(client, monkeypatch):
    with SessionLocal() as db:
        u = db.query(M.User).first(); p = NS(author_id=u.id, edit={"trimEnd": 5, "volume": 0})
        assert "volume" not in R._edit_of(db, p)
        monkeypatch.setitem(BASE["features"], "postVolume", True); real = realtime.feature
        monkeypatch.setattr(realtime, "feature", lambda d, w, k, *a: True if k == "postVolume" else real(d, w, k, *a))
        assert R._edit_of(db, p)["volume"] == 0
