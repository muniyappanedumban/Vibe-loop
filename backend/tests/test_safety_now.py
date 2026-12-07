"""R132 screen 59: fixed rules, read-only, OFF by default, and it only claims checks that are running."""
from app import models as M, safety_now as S
from app.db import SessionLocal


def test_off_by_default_staff_only_and_read_only(client, admin, riya):
    assert client.get("/admin/safety/now", headers=admin).status_code == 404
    assert client.put("/admin/config/base", headers=admin, json={"features": {"safetyRules": True}}).status_code == 200
    r = client.get("/admin/safety/now", headers=admin); assert r.status_code == 200, r.text
    assert [x["key"] for x in r.json()["rules"]] == ["adult", "child", "terror", "goods", "gambling", "hate"]
    assert client.get("/admin/safety/now", headers=riya).status_code == 403 and client.get("/admin/safety/now").status_code in (401, 403)
    assert client.put("/admin/safety/now", headers=admin, json={}).status_code == 405


def test_no_scanner_means_no_claim_of_an_automatic_check(client, admin, monkeypatch):
    from app import routes_integrations as I, routes_trust as T
    on = {"safety.scanUploads": False, "safety.hashBlocklist": True}; monkeypatch.setattr(T, "ua", lambda db, p, user=None: on[p])
    scan = {}; monkeypatch.setattr(I, "get_config", lambda db, n: scan or None)
    with SessionLocal() as db:
        s = S.status(db); assert not s["scanner"] and not any(r["automatic"] for r in s["rules"]); assert any("not checked before" in g for g in s["gaps"])
        assert all("People can report it" in r["now"] and not any("scanner" in n for n in r["now"]) for r in s["rules"])
        on["safety.scanUploads"] = True; s = S.status(db); assert s["uploadsHeld"] and not s["scanner"]; assert any("No scanner" in g for g in s["gaps"])
        scan["enabled"] = True; s = S.status(db); assert s["scanner"] and all(r["automatic"] for r in s["rules"])
        assert any("alerts staff" in n for n in s["rules"][1]["now"]) and not any("alerts staff" in n for n in s["rules"][0]["now"])
        db.add(M.BlockedHash(sha256="a" * 64, label="t", added_by="t")); db.flush(); assert S.status(db)["knownFiles"] >= 1; db.rollback()
