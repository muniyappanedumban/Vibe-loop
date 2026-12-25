"""Faults found by calling every address with test data on 26 Dec: each answered 500, lost a log line or offered a switch that does not exist."""
import logging
from concurrent.futures import ThreadPoolExecutor

from app import models as M
from app.db import SessionLocal


def test_two_tickets_added_at_the_same_moment_both_stay():
    from app import trip_tickets as TT
    s = SessionLocal(); s.query(M.KV).filter(M.KV.ns == TT.NS, M.KV.key == "u_race").delete(); s.commit(); s.close()
    def add(n):
        db = SessionLocal()
        try: v = TT._load(db, "u_race", change=True); v["tickets"].append({"id": f"t{n}"}); TT._save(db, "u_race", v)
        finally: db.close()
    with ThreadPoolExecutor(6) as p: list(p.map(add, range(12)))
    s = SessionLocal(); got = {t["id"] for t in TT._load(s, "u_race")["tickets"]}; s.query(M.KV).filter(M.KV.ns == TT.NS, M.KV.key == "u_race").delete(); s.commit(); s.close()
    assert got == {f"t{n}" for n in range(12)}


def test_a_draft_with_a_wrong_state_says_so(client, admin):
    c = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base", {})
    assert client.put("/admin/config/base", json={**c, "features": {**c.get("features", {}), "rji": True, "rjiAdmin": True}}, headers=admin).status_code == 200
    r = client.post("/admin/rji/desk/promotion-draft", headers=admin, json={"idea": "Fresh tea offer this week", "brandId": "none", "states": ["tea shop"]})
    assert r.status_code == 422 and "states" in r.text


def test_the_access_log_keeps_its_line_when_a_part_is_hidden():
    from uvicorn.logging import AccessFormatter
    from app.logsafe import RedactFilter
    r = logging.LogRecord("uvicorn.access", 20, "x", 1, '%s - "%s %s HTTP/%s" %d', ("1.2.3.4:5", "GET", "/travel/near?lat=12.1&lng=78.1", "1.1", 200), None)
    assert RedactFilter().filter(r)
    line = AccessFormatter('%(client_addr)s "%(request_line)s" %(status_code)s', use_colors=False).format(r)
    assert "12.1" not in line and "/travel/near?lat=[REDACTED]" in line and "200" in line


def test_the_income_desk_only_offers_switches_that_exist(client, admin):
    from app.config_resolver import BASE
    r = client.get("/admin/income/rules", headers=admin); assert r.status_code == 200, r.text
    assert r.json()["sources"] and all(s["switch"] in BASE["features"] for s in r.json()["sources"])


def test_links_open_in_the_app_from_the_play_store(client, monkeypatch):
    from app.public_site import PLAY_SIGNED
    monkeypatch.setenv("ANDROID_SHA256", "AA:BB")
    got = {x["target"]["package_name"]: x["target"]["sha256_cert_fingerprints"] for x in client.get("/_site/.well-known/assetlinks.json").json()}
    assert got["app.vibeloop.mobile"] == ["AA:BB", PLAY_SIGNED["app.vibeloop.mobile"]] and got["app.loopvib.mobile"] == ["AA:BB"]
    monkeypatch.setenv("ANDROID_SHA256", PLAY_SIGNED["app.vibeloop.mobile"])
    assert client.get("/_site/.well-known/assetlinks.json").json()[1]["target"]["sha256_cert_fingerprints"] == [PLAY_SIGNED["app.vibeloop.mobile"]]
