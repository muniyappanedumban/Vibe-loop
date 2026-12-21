"""§12 website switches: each website is hidden until an admin switches it on AND sets its address (owner 28 Nov)."""
from app.db import SessionLocal
from app import models as M

WHY = {"reason": "launch staging web app"}
APP = "https://admin-staging.vibeloop.dendoadd.in/app/"


def gate(client, prop, host): return client.get(f"/web-properties/gate?prop={prop}", headers={"X-Forwarded-Host": host}).status_code


def test_everything_off_by_default(client, admin):
    rows = {r["key"]: r for r in client.get("/admin/web-properties", headers=admin).json()}
    assert set(rows) == {"webapp", "landing", "adsPortal"} and not any(r["enabled"] or r["url"] for r in rows.values())
    assert client.get("/web-properties").json() == []
    for p in rows: assert gate(client, p, "admin-staging.vibeloop.dendoadd.in") == 404


def test_needs_address_then_on_then_shown(client, admin):
    assert client.put("/admin/web-properties/webapp", headers=admin, json={"enabled": True, **WHY}).status_code == 409   # no address yet
    r = client.put("/admin/web-properties/webapp", headers=admin, json={"url": APP, **WHY}); assert r.status_code == 200
    assert r.json()["enabled"] is False and gate(client, "webapp", "admin-staging.vibeloop.dendoadd.in") == 404       # address alone ≠ public
    assert client.put("/admin/web-properties/webapp", headers=admin, json={"enabled": True, **WHY}).json()["enabled"] is True
    assert gate(client, "webapp", "admin-staging.vibeloop.dendoadd.in") == 204
    assert gate(client, "webapp", "evil.example") == 404                       # only on its own domain
    assert gate(client, "adsPortal", "admin-staging.vibeloop.dendoadd.in") == 404   # other sites stay off
    assert client.get("/web-properties").json() == [{"key": "webapp", "label": "User web app", "url": APP}]
    client.put("/admin/web-properties/webapp", headers=admin, json={"enabled": False, **WHY})
    assert gate(client, "webapp", "admin-staging.vibeloop.dendoadd.in") == 404 and client.get("/web-properties").json() == []
    db = SessionLocal(); acts = [x.detail for x in db.query(M.Audit).filter(M.Audit.action == "web.property").all()]; db.close()
    assert len(acts) == 3 and any("ON" in d for d in acts)


def test_address_validation_and_no_duplicates(client, admin):
    for bad in ("http://x.example/", "https://localhost/", "https://x.example:8443/", "https://u:p@x.example/", "https://x.example/?a=1",
                "https://x.example/#f", "javascript:alert(1)", "https://x.example/<script>", "https://x.example/a b", "x.example"):
        assert client.put("/admin/web-properties/landing", headers=admin, json={"url": bad, **WHY}).status_code == 422, bad
    assert client.put("/admin/web-properties/landing", headers=admin, json={"url": "HTTPS://WWW-Staging.vibeloop.dendoadd.in", **WHY}).json()["url"] == "https://www-staging.vibeloop.dendoadd.in/"
    assert client.put("/admin/web-properties/adsPortal", headers=admin, json={"url": "https://www-staging.vibeloop.dendoadd.in/", **WHY}).status_code == 409
    assert client.put("/admin/web-properties/adsPortal", headers=admin, json={"url": "https://admin-staging.vibeloop.dendoadd.in/ads", **WHY}).status_code == 200


def test_reason_staff_and_unknown(client, admin, riya):
    assert client.put("/admin/web-properties/webapp", headers=admin, json={"url": APP}).status_code == 422
    assert client.put("/admin/web-properties/webapp", headers=admin, json={"url": APP, "extra": 1, **WHY}).status_code == 422
    assert client.put("/admin/web-properties/webapp", headers=admin, json={"enabled": "yes", "url": APP, **WHY}).status_code == 422
    assert client.put("/admin/web-properties/nope", headers=admin, json=WHY).status_code == 404
    assert client.get("/admin/web-properties", headers=riya).status_code == 403
    assert client.put("/admin/web-properties/webapp", headers=riya, json={"url": APP, **WHY}).status_code == 403


def test_a_site_answers_on_its_second_address_only_when_the_deploy_names_it(client, admin, monkeypatch):
    """LoopVib rename: HOST_ALIASES pairs the old and new address of one site. The switch still decides whether it shows at all."""
    from app.host_aliases import pairs
    from app.watch import hosts
    old, new = "admin-staging.vibeloop.dendoadd.in", "admin-staging.loopvib.dendoadd.in"
    client.put("/admin/web-properties/webapp", headers=admin, json={**WHY, "url": f"https://{old}/app/", "enabled": True})
    monkeypatch.delenv("HOST_ALIASES", raising=False); assert gate(client, "webapp", new) == 404
    monkeypatch.setenv("HOST_ALIASES", f"api.old=,{old}={new},=x"); assert pairs() == [(old, new)]
    assert gate(client, "webapp", old) == gate(client, "webapp", new) == 204
    assert gate(client, "webapp", "evil.example") == gate(client, "webapp", "") == 404
    assert f"{new}:443" in hosts()                                             # its certificate is watched too
    client.put("/admin/web-properties/webapp", headers=admin, json={**WHY, "url": f"https://{new}/app/", "enabled": True})
    assert gate(client, "webapp", old) == 204                                  # saved as the new address: the old one still answers
    client.put("/admin/web-properties/webapp", headers=admin, json={**WHY, "url": f"https://{new}/app/", "enabled": False})
    assert gate(client, "webapp", old) == gate(client, "webapp", new) == 404


def test_the_ads_manager_answers_on_its_own_domain_when_paired_with_the_admin_host(client, admin, monkeypatch):
    """LoopVib domains (21 Dec): the admin host has two new names, admin.loopvib.in and loopvib.shop (Ads Manager). Both pair with the old one."""
    old, adm, ads = "admin.vibeloop.dendoadd.in", "admin.loopvib.in", "loopvib.shop"
    client.put("/admin/web-properties/adsPortal", headers=admin, json={**WHY, "url": f"https://{old}/ads/", "enabled": True})
    monkeypatch.setenv("HOST_ALIASES", f"api.old=api.loopvib.com,{old}={adm},{old}={ads},www.old=")
    assert gate(client, "adsPortal", old) == gate(client, "adsPortal", adm) == gate(client, "adsPortal", ads) == 204
    assert gate(client, "adsPortal", "www.loopvib.shop") == gate(client, "adsPortal", "evil.example") == 404
