"""Owner, 29 Nov 2026: a viewer in India with no known state is All India (national content only); a known state keeps its region."""
import pytest
from app import config_resolver as R, models as M
from app.db import SessionLocal

PRESETS = [{"id": "nat", "lens": "chai", "name": "National"}, {"id": "south", "lens": "warm", "name": "South", "zones": ["IN-SOUTH"]}]


def state(s):
    with SessionLocal() as db: db.get(M.User, "usr_riya").state = s; db.commit()


@pytest.mark.parametrize("st,zone,south", [("", "IN-ALL", False), ("TN", "IN-SOUTH", True), ("DL", "IN-NORTH", False)])
def test_region_by_state_only(client, admin, riya, st, zone, south):
    client.put("/admin/rights/settings", json={"enforce": False}, headers=admin)
    assert client.put("/admin/media/presets", json=PRESETS, headers=admin).status_code == 200
    mk = lambda **t: client.post("/admin/promos", headers=admin, json={"title": "T", "placement": ["explore"], "target": t}).json()["id"]
    every, national, reg = mk(**{"global": True}), mk(countries=["IN"]), mk(zones=["IN-SOUTH"])
    state(st)
    cfg = client.get("/app-config", headers=riya).json()
    assert cfg["resolvedFor"]["zone"] == zone and bool(cfg["banner"]) is south
    ids = [p["id"] for p in cfg["media"]["presets"]]; assert "nat" in ids and ("south" in ids) is south
    got = [p["id"] for p in client.get("/promos?placement=explore", headers=riya).json()]
    assert every in got and national in got and (reg in got) is south


OLD = {"IN-SOUTH": {"name": "S", "countries": ["IN"], "states": ["TN"]}, "GLOBAL": {"name": "Rest of world", "countries": ["*"]}}

@pytest.mark.parametrize("saved,none,dl", [(OLD, "GLOBAL", "GLOBAL"), ({"IN-SOUTH": OLD["IN-SOUTH"]}, "IN-ALL", "IN-ALL")])
def test_saved_zones_without_in_all(client, saved, none, dl):
    """Servers with zones saved before IN-ALL existed: never South by accident; they land in the saved catch-all, else IN-ALL by name."""
    from app.routes_promos import zones_for
    assert R.zone_for("IN", saved) == none and R.zone_for("IN", saved, "DL") == dl and R.zone_for("IN", saved, "TN") == "IN-SOUTH"
    with SessionLocal() as db:
        db.merge(M.KV(ns="appcfg", key="zones", value=saved)); db.commit()
        assert "IN-SOUTH" not in zones_for(db, "IN", "") | zones_for(db, "IN", "DL") and "IN-SOUTH" in zones_for(db, "IN", "TN")
