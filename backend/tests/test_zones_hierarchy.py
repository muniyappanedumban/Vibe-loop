"""EM-11: zone hierarchy (PIN > district > state > country), config resolves per zone, manual home region validated."""
from app.db import SessionLocal
from app import models as M
from app import config_resolver as R


ZONES = {"IN": {"name": "India", "countries": ["IN"], "level": "region"},
         "TN": {"name": "Tamil Nadu", "states": ["TN"], "parent": "IN", "level": "zone"},
         "CBE": {"name": "Coimbatore", "districts": ["TN:coimbatore"], "parent": "TN", "level": "city"},
         "RSP": {"name": "RS Puram", "pins": ["641002"], "parent": "CBE", "level": "local_area"},
         "GLOBAL": {"name": "World", "countries": ["*"]}}


def test_most_specific_wins_and_validation(client, admin):
    assert client.put("/admin/zones", headers=admin, json={"A": {"countries": [], "parent": "A"}}).status_code == 400
    assert client.put("/admin/zones", headers=admin, json={"A": {"countries": [], "level": "planet"}}).status_code == 400
    assert client.put("/admin/zones", headers=admin, json={"A": {"countries": [], "parent": "B"}, "B": {"countries": [], "parent": "A"}}).status_code == 400
    assert client.put("/admin/zones", headers=admin, json=ZONES).status_code == 200
    assert R.zone_for("IN", ZONES, "TN", "TN:coimbatore", "641002") == "RSP"
    assert R.zone_for("IN", ZONES, "TN", "coimbatore", "641099") == "CBE"
    assert R.zone_for("IN", ZONES, "TN") == "TN"
    assert R.zone_for("IN", ZONES, "KA") == "IN" and R.zone_for("US", ZONES) == "GLOBAL"
    assert [z["key"] for z in client.get("/geo/zones-of?state=TN&pin=641002").json()] == ["RSP", "CBE", "TN", "IN"]


def test_config_layer_per_zone_and_my_region(client, admin, riya):
    client.put("/admin/zones", headers=admin, json=ZONES)
    with SessionLocal() as db:
        db.merge(M.KV(ns="config", key="zone:TN", value={"banner": {"text": "Vanakkam Tamil Nadu"}})); db.commit()
    assert client.put("/me/region", headers=riya, json={"state": "XX"}).status_code == 400
    r = client.put("/me/region", headers=riya, json={"state": "TN"}).json()
    assert r["state"] == "TN" and r["manual"] and r["zones"][0]["key"] == "TN"
    # another state chosen in the profile: the old state's district doesn't stay
    d = client.get("/geo/states/TN/districts").json()[0]["id"]
    assert client.put("/me/region", headers=riya, json={"state": "TN", "district": d}).json()["district"] == d
    assert client.patch("/me/profile", headers=riya, json={"state": "TN"}).status_code == 200 and client.get("/me/region", headers=riya).json()["district"] == d
    assert client.patch("/me/profile", headers=riya, json={"state": "KA"}).status_code == 200 and client.get("/me/region", headers=riya).json()["district"] is None
    client.put("/me/region", headers=riya, json={"state": "TN"})
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya")
        db.info["cfg_dirty"] = True  # bypass the cache in this check
        assert R.resolve(db, u)["resolvedFor"]["zone"] == "TN"
        assert (R.resolve(db, u).get("banner") or {}).get("text") == "Vanakkam Tamil Nadu"


def test_the_order_is_saved_and_an_earlier_list_comes_back(client, admin, riya):
    two = {"A": {"countries": [], "states": ["TN"]}, "B": {"countries": [], "states": ["TN"]}}; turned = {"B": two["B"], "A": two["A"]}
    put = lambda z, **k: client.put("/admin/zones", headers=admin, json=z, params=k).status_code == 200  # noqa: E731
    hist = lambda: client.get("/admin/zones/history", headers=admin).json(); tag = hist()["tag"]  # noqa: E731
    assert put(two) and put(turned) and list(client.get("/admin/zones", headers=admin).json()) == ["B", "A"]
    with SessionLocal() as db: assert R.zone_for("IN", R.zones(db), "TN") == "B"
    h = hist()["items"]; assert list(h[0]["zones"]) == ["A", "B"] and h[0]["by"] and len(h) == 2
    assert put(turned) and len(hist()["items"]) == 2      # nothing changed: nothing kept
    assert client.get("/admin/zones/history", headers=riya).status_code == 403
    assert not put(two, was=tag) and put(two, was=hist()["tag"])      # changed since the page was loaded
