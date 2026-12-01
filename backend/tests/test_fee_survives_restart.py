"""Owner R29 (and row 681, closed as covered here): the platform fee AND the three staging switches the owner meant
(publishing, payouts, AI generation — vibeloop1's question in session 2630c61d, 29 Nov) are the admin's, and never go back by
themselves on a restart, deploy, seed or config reload. The owner's answer: "admin control based"."""
from app.db import SessionLocal


def test_saved_fee_survives_seed_reload_and_restart(client, admin, riya):
    assert client.put("/admin/money/settings", json={"platformFees": True, "feePercent": 12.5}, headers=admin).status_code == 200
    from app import seed, routes_money as RM, config_resolver as R
    seed.run()                                                     # what a deploy's start-up runs: it must not write defaults over saved values
    R.invalidate()                                                 # a fresh process: nothing held in the config cache
    with SessionLocal() as db: s = RM.settings(db)
    assert s["feePercent"] == 12.5 and s["platformFees"] is True
    assert client.get("/app-config", headers=riya).json()["fees"]["platformFee"] == 0.125
    q = client.put("/admin/money/settings", json={"money": True}, headers=admin)   # changing another switch keeps the fee
    assert q.status_code == 200
    with SessionLocal() as db: assert RM.settings(db)["feePercent"] == 12.5


def test_eight_percent_is_only_the_never_set_default():
    from app.routes_money import DEFAULT_SETTINGS
    assert DEFAULT_SETTINGS["feePercent"] == 8.0



SWITCHES = ("publishing", "payouts", "ai_generation")


def test_the_three_switches_stay_as_the_admin_set_them(client, admin):
    from app import seed, models as M, config_resolver as R
    for k in SWITCHES:
        assert client.put(f"/admin/kv/kill/{k}", json={"on": True}, headers=admin).status_code == 200
    seed.run(); R.invalidate()
    with SessionLocal() as db: assert all((db.get(M.KV, ("kill", k)).value or {}).get("on") is True for k in SWITCHES)
    for k in SWITCHES:
        client.put(f"/admin/kv/kill/{k}", json={"on": False}, headers=admin)
    seed.run(); R.invalidate()
    with SessionLocal() as db: assert all((db.get(M.KV, ("kill", k)).value or {}).get("on") is False for k in SWITCHES)
