"""Platform audit 12 Dec (vibeloop7): every limit the server reads through routes_channels._limit has a default in BASE["limits"],
so Admin > Limits shows it and an admin can change it (before: channelsPerUser / channelNotifyMax were read but had no control)."""
import os, re
from app.config_resolver import BASE
import app.routes_channels  # noqa: F401  (registers its limits)

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")


def test_every_limit_read_via_limit_helpers_has_an_admin_control():
    keys = set()
    for f in os.listdir(APP):
        if f.endswith(".py"):
            keys |= set(re.findall(r'_limit\(db, *\w+, *"([a-zA-Z]+)"', open(os.path.join(APP, f), errors="ignore").read()))
    assert keys, "the check found no readers"
    assert sorted(k for k in keys if k not in BASE["limits"]) == []


def test_every_answer_says_the_config_version_and_a_change_shows_up(client, monkeypatch):
    from app import config_version_header as H
    from app.db import SessionLocal
    from app.routes_config import bump
    monkeypatch.setattr(H, "VERSION_TTL", 0.0)
    v1 = int(client.get("/health").headers["X-Config-Version"])
    with SessionLocal() as db: bump(db); db.commit()
    assert int(client.get("/health").headers["X-Config-Version"]) == v1 + 1
    assert int(client.get("/app-config").json()["version"]) == v1 + 1      # what the app compares it with
