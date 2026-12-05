"""AI-area gap L1560: the admin caps each person's AI use per day (all tools, and each tool); 0 = no cap. Counted at the start of a use."""
import pytest
from fastapi import HTTPException
from app import models as M, ratelimit
from app.db import SessionLocal


def test_caps_per_day_all_tools_and_each(client, riya, monkeypatch):
    from app import ai_stop, user_app
    ratelimit.limiter.reset()
    caps = {"limits.aiPerDay": 3, "limits.aiPerDayEach": 2}
    monkeypatch.setattr(user_app, "setting", lambda db, path, user=None, mode=None: caps.get(path, 0))
    with SessionLocal() as db:
        u = db.get(M.User, client.get("/me", headers=riya).json()["id"])
        ai_stop.spend(db, u, "captions"); ai_stop.spend(db, u, "captions")
        with pytest.raises(HTTPException) as e: ai_stop.spend(db, u, "captions")      # each tool: 2
        assert e.value.status_code == 429 and int(e.value.headers["Retry-After"]) <= 86_400
        ratelimit.limiter.reset(); ai_stop.spend(db, u, "write"); ai_stop.spend(db, u, "voice"); ai_stop.spend(db, u, "saathi")
        with pytest.raises(HTTPException): ai_stop.spend(db, u, "captions")            # all tools together: 3
        caps.update({"limits.aiPerDay": 0, "limits.aiPerDayEach": 0}); ratelimit.limiter.reset()
        for _ in range(20): ai_stop.spend(db, u, "write")                              # 0 = no cap


def test_the_caps_are_admin_settings():
    from app.user_app import SETTINGS
    keys = {s["path"]: s for s in SETTINGS if isinstance(s, dict)}
    assert keys["limits.aiPerDay"]["default"] == 0 and keys["limits.aiPerDayEach"]["default"] == 0 and keys["limits.aiPerDay"]["enforced"]
