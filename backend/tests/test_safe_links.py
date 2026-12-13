"""Links staff put into banners, announcements and promotions (app/safe_links.py)."""
import pytest
from app import safe_links as S

@pytest.mark.parametrize("link", [None, "", "vibeloop://open/Settings", "loopvib://open/Settings", "vibeloop://open/Pro?tab=a", "https://example.org/x", "https://www.example.org:443/"])
def test_allowed(link): assert S.problem(link, ["bad.in"]) is None

@pytest.mark.parametrize("link", ["vibeloop://open/DeleteAccount", "loopvib://open/DeleteAccount", "vibeloop://open/Payout?x=1", "http://example.org", "javascript:alert(1)", "https://1.2.3.4/x", "https://[::1]/", "https://127.1/", "https://0x7f.0.0.1/", "https://0x7f000001/", "https://2130706433/", "vibeloop://open/DeviceApprovals", "vibeloop://open/ChangePassword", "https://u:p@example.org",
                                  "https://example.org:8443/", "https://localhost/", "https://xn--dndo-0ra.store/", "https://exаmple.org/", "https://a.bad.in/x", "https://bad.in./x", "https://example.org\\@evil.org/", "https://[x/", "/x"])
def test_refused(link): assert S.problem(link, ["bad.in"])

def test_a_banner(client, admin):
    put = lambda l: client.put("/admin/config/zone:IN-SOUTH", headers=admin, json={"banner": {"id": "x", "text": "Hi", "link": l}})  # noqa: E731
    assert [put(l).status_code for l in ("vibeloop://open/DeleteAccount", "https://1.2.3.4", 5)] == [400] * 3 and put("vibeloop://open/Settings").status_code == 200

def test_the_staff_blocklist_counts(client):
    from fastapi import HTTPException
    from app import models as M
    from app.db import SessionLocal
    with SessionLocal() as db:
        db.merge(M.KV(ns="safety", key="links", value={"blockedDomains": ["bad.in"], "version": 1})); db.flush(); S.need(db, None, "https://example.org")
        with pytest.raises(HTTPException) as e: S.need(db, "https://example.org", "https://x.bad.in")
        assert e.value.status_code == 400

def test_every_screen_the_app_calls_sensitive_is_decided_here():
    import pathlib, re
    ts = (pathlib.Path(__file__).resolve().parents[2] / "mobile/src/lib/quietRules.ts").read_text()
    names = set(re.findall(r"'(\w+)'", re.sub(r"//.*", "", ts.split("SENSITIVE")[1].split("]);")[0])))
    assert len(names) > 30 and names <= S.NEVER | S.OPEN and not S.NEVER & S.OPEN, names - S.NEVER - S.OPEN

def test_an_older_bad_banner_stops_no_other_change(client, admin):
    from app import models as M, config_resolver as R
    from app.db import SessionLocal
    old = {"id": "x", "text": "Hi", "link": "https://1.2.3.4"}
    with SessionLocal() as db: db.merge(M.KV(ns="config", key="zone:IN-SOUTH", value={"banner": old})); db.commit(); ls = R.layers(db)
    assert R.validate_layer("zone:IN-SOUTH", {"banner": {**old, "text": "New"}}, ls) is None
    assert "IP address" in R.validate_layer("zone:IN-SOUTH", {"banner": {**old, "link": "https://1.2.3.5"}}, ls)
