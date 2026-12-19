"""19 Dec: the five Hush x RAJI commerce switches exist, default OFF, sit under rji, and OFF refuses on the server."""
import pytest
from fastapi import HTTPException
from app import main  # noqa: F401  loads every module
from app.config_resolver import BASE
from app.feature_registry import META
from app.raji_commerce_switches import KEYS, raji_need
from app import feature_center as FC
from app.db import SessionLocal
from app import models as M


def test_registered_off_under_rji():
    for k in KEYS:
        assert BASE["features"][k] is False and META[k][0] == "rji" and "rji" in META[k][3]
    assert META["rajiUpiOpen"][2] == "money"


def test_off_refuses_on_server(client, admin):
    with SessionLocal() as db:
        u = db.query(M.User).filter(M.User.role != "owner").first()
        if u is None: pytest.skip("no ordinary person in this database")
        for k in KEYS:
            with pytest.raises(HTTPException) as e: raji_need(db, u, k)
            assert e.value.status_code == 404
