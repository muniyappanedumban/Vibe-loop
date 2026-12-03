"""Erasing a staff member's account leaves the app screens they made (ui_layouts): they are the app's, not theirs."""
from app import models as M
from app.db import SessionLocal
from app.routes_blueprint import Layout
from app.routes_trust import purge_user


def test_the_apps_screens_stay(client):
    with SessionLocal() as db: y = Layout(screen="erase_probe", platform="glow", version=1, status="published", spec={}, created_by="u1"); db.add(y); db.commit(); yid = y.id
    with SessionLocal() as db: purge_user(db, db.get(M.User, "u1"), "system"); db.commit()
    with SessionLocal() as db:
        y = db.get(Layout, yid); assert y and y.status == "published"
        db.delete(y); db.commit()
