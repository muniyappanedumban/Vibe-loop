from app import safe_links as S

def test_rules():
    ok = ["vibeloop://open/Settings", "vibeloop://open/Pro?tab=a", "https://dendo.store/x", "https://www.vibeloop.app/", None, ""]
    assert all(S.check(l) is None for l in ok)
    bad = ["vibeloop://open/DeleteAccount", "vibeloop://open/Payout", "http://dendo.store", "javascript:alert(1)", "https://1.2.3.4/x",
           "https://u:p@dendo.store", "https://dendo.store:8443/", "https://localhost/"]
    assert all(S.check(l) for l in bad), [l for l in bad if not S.check(l)]
    assert S.check("https://shop.dendo.store/a", ["dendo.store"]) is None
    assert S.check("https://evil.com/a", ["dendo.store"])
    assert S.check("https://xn--dndo-0ra.store/") and S.check("https://a.bad.in/x", blocked=["bad.in"])
    assert S.domains_from(" dendo.store, .Vibeloop.app ,") == ["dendo.store", "vibeloop.app"]

def test_banner_link_validated(client, admin):
    put = lambda b: client.put("/admin/config/zone:IN-SOUTH", headers=admin, json={"banner": b})
    assert put({"id": "x", "text": "Hi", "link": "vibeloop://open/DeleteAccount"}).status_code == 400
    assert put({"id": "x", "text": "Hi", "link": "https://1.2.3.4"}).status_code == 400
    assert put({"id": "x", "text": "Hi", "link": "vibeloop://open/Settings"}).status_code == 200
