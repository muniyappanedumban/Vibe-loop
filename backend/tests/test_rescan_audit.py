"""Staff media rescan writes an audit entry like every other moderation action."""
from sqlalchemy import select
from app import models as M
from app.db import SessionLocal
from tests.test_v4 import upload, PNG

def test_rescan_is_audited(client, admin, riya):
    mid = upload(client, riya, "a.png", PNG)["url"].split("/")[-1].split(".")[0]
    assert client.post(f"/admin/media/{mid}/rescan", headers=admin).status_code == 200
    with SessionLocal() as db:
        assert db.scalars(select(M.Audit).where(M.Audit.action == "media.rescan", M.Audit.detail.like(f"{mid}%"))).first()
