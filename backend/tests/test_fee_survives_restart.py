"""Owner R29: the platform fee is the admin's and never goes back to 8% by itself (restart, deploy, seed, config reload)."""
from app.db import SessionLocal


def test_saved_fee_survives_seed_reload_and_restart(client, admin, riya):
    assert client.put("/admin/money/settings", json={"platformFees": True, "feePercent": 12.5}, headers=admin).status_code == 200
    from app import seed, routes_money as RM, config_resolver as R
    seed.run()                                                     # what a deploy's start-up runs: it must not write defaults over saved values
    for name in ("_cache", "CACHE", "_CACHE"):
        c = getattr(R, name, None)
        if isinstance(c, dict): c.clear()                          # a fresh process: nothing held in memory
    with SessionLocal() as db: s = RM.settings(db)
    assert s["feePercent"] == 12.5 and s["platformFees"] is True
    assert client.get("/app-config", headers=riya).json()["fees"]["platformFee"] == 0.125
    q = client.put("/admin/money/settings", json={"money": True}, headers=admin)   # changing another switch keeps the fee
    assert q.status_code == 200
    with SessionLocal() as db: assert RM.settings(db)["feePercent"] == 12.5


def test_eight_percent_is_only_the_never_set_default():
    from app.routes_money import DEFAULT_SETTINGS
    assert DEFAULT_SETTINGS["feePercent"] == 8.0
