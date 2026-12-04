"""C/31: staff see the app's settings for one zone, phone type and version."""

def test_the_preview_takes_a_zone_an_app_and_a_version(client, admin, riya):
    see = lambda q: client.get(f"/admin/config/preview?{q}", headers=admin)  # noqa: E731
    made = {"zone:IN-NORTH": {"features": {"polls": False}}, "device:ios": {"features": {"polls": False}}, "appver:2.0": {"features": {"polls": False}}}
    try:
        base = see("").json(); assert base["features"]["polls"] is True and base["resolvedFor"]["zone"] == "IN-ALL"      # no state given: the All-India catch-all (India-only zones, 28 Nov); IN-SOUTH needs a southern state
        assert see("zone=NOSUCH").status_code == 404 and see("platform=windows").status_code == 422 and client.get("/admin/config/preview?zone=IN-NORTH", headers=riya).status_code == 403
        for k, v in made.items():
            r = client.put(f"/admin/config/{k}", headers=admin, json=v); assert r.status_code == 200, r.text
            on = {"zone:IN-NORTH": "zone=IN-NORTH", "device:ios": "platform=ios", "appver:2.0": "version=2.1.0"}[k]
            assert see(on).json()["features"]["polls"] is False and see("").json()["features"]["polls"] is True, k
        assert see("platform=android").json()["features"]["polls"] is True and see("version=1.9").json()["features"]["polls"] is True
        assert see("zone=IN-NORTH").json()["resolvedFor"]["zone"] == "IN-NORTH" and client.get("/app-config").json()["features"]["polls"] is True
    finally:
        for k in made: client.delete(f"/admin/config/{k}", headers=admin)
