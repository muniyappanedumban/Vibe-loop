"""R29 (owner, 29 Nov): the platform fee and its switches stay under admin control: never reset to a built-in 8 %, a save that leaves the
fee out keeps it, a new process (re-read of settings) keeps it, and nobody but finance staff can change it."""
from app.db import SessionLocal
from app import models as M


def test_fee_is_kept_and_admin_only(client, admin, riya):
    assert client.put("/admin/money/settings", headers=admin, json={"platformFees": True, "feePercent": 12}).status_code == 200
    assert client.put("/admin/money/settings", headers=admin, json={"tips": True}).status_code == 200        # a save without the fee
    s = client.get("/admin/money/settings", headers=admin).json()
    assert s["feePercent"] == 12 and s["platformFees"] is True
    from app import routes_money as RM
    with SessionLocal() as db: assert RM.settings(db)["feePercent"] == 12                                  # read afresh, as a restart would
    assert client.put("/admin/money/settings", headers=riya, json={"feePercent": 8}).status_code in (401, 403)
    assert client.get("/admin/money/settings", headers=admin).json()["feePercent"] == 12
    assert RM.DEFAULT_SETTINGS["feePercent"] != 8 and RM.DEFAULT_SETTINGS["platformFees"] is False         # no built-in 8 %, fees OFF until approved
