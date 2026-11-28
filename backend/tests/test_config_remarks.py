"""Owner 29 Nov: admin remarks per screen/feature in the config layers, shown by the apps; per country/zone/slab like switches."""

def test_remarks_layered_and_validated(client, admin, riya):
    assert client.get("/app-config").json()["remarks"] == {"screens": {}, "features": {}}
    assert client.put("/admin/config/base", json={"remarks": {"screens": {"Live": "x" * 281}}}, headers=admin).status_code == 400
    assert client.put("/admin/config/base", json={"remarks": {"other": {}}}, headers=admin).status_code == 400
    assert client.put("/admin/config/base", json={"screens": {"Live": False}, "remarks": {"screens": {"Live": "Live returns after the festival"}}}, headers=admin).status_code == 200
    j = client.get("/app-config").json(); assert j["screens"]["Live"] is False and j["remarks"]["screens"]["Live"] == "Live returns after the festival"
    assert client.put("/admin/config/country:IN", json={"remarks": {"features": {"money": "Payments open soon in India"}}}, headers=admin).status_code == 200
    j = client.get("/app-config", headers=riya).json()
    assert j["remarks"]["features"]["money"] == "Payments open soon in India" and j["remarks"]["screens"]["Live"]  # merged across layers
