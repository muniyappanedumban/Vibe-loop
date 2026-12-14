"""Owner, 29 Nov: personalised ads are the admin's choice. While the admin has them off, people aren't shown a switch that does nothing."""


def test_no_personalised_ads_switch_while_the_admin_has_it_off(client, admin, riya):
    get = lambda: client.get("/me/ad-preferences", headers=riya).json()
    client.put("/admin/ads/policy", json={"personalization": False}, headers=admin); r = get(); assert r["offered"] is False and r["personalized"] is False and "turn them on" not in r["explain"]
    assert client.put("/admin/ads/policy", json={"personalization": True}, headers=admin).status_code == 200; assert get()["offered"] is True
