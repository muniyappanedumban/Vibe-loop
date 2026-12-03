"""The services list answers a blocked person as the booking does: not at all."""
import pytest
from app import models as M
from app.db import SessionLocal
from conftest import login
pytestmark = pytest.mark.usefixtures("dated")


def test_a_blocked_person_gets_no_services(client, riya):
    u3 = login(client, "u3@demo.vibeloop.app")
    with SessionLocal() as db: db.merge(M.KV(ns="pro_verify", key="usr_riya", value={"status": "verified"})); h = db.get(M.User, "usr_riya").handle; db.commit()
    url = f"/users/{h}/services"; assert client.get(url, headers=u3).status_code == 200
    with SessionLocal() as db: db.add(M.Edge(user_id="usr_riya", kind="block", target="u3")); db.commit()
    try: assert client.get(url, headers=u3).status_code == 404 and client.get(url, headers=riya).status_code == 200
    finally:
        with SessionLocal() as db: db.delete(db.get(M.Edge, ("usr_riya", "block", "u3"))); db.commit()
