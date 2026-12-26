"""Days banks and offices are closed: only official lists, only after somebody compared them (state_holidays.py)."""
import datetime as dt
from app import festival_looks as F, state_holidays as H
from app.geo_india import STATES
from tests.test_festival_looks import _at, _clean, _on, _state as _was      # noqa: F401

def _state(st):
    from app.cache import cache
    _was(st); cache.clear()      # the account is read again


def test_the_lists_are_official_and_whole():
    l = H.lists(); assert set(l["by"]) == set(l["sources"]) and set(l["by"]) <= {s[0] for s in STATES} and l["open"] and l["rbi"].startswith("https://www.rbi.org.in/")
    for s, src in l["sources"].items(): host = src["url"].split("/")[2]; assert src["url"].startswith("https://") and host.endswith(".gov.in") and len(src["name"]) > 20, s
    for s, rows in l["by"].items():
        assert len(rows) >= 15 and all(dt.date.fromisoformat(r["date"]).year == 2027 and r["name"] and (r["bank"] or r["office"]) for r in rows) and {"2027-01-26", "2027-08-15"} & {r["date"] for r in rows}, s
        assert len({(r["date"], r["name"], r.get("part")) for r in rows}) == len(rows), s

def test_nobody_sees_a_list_before_somebody_compared_it(client, riya, admin, monkeypatch):
    assert client.get("/admin/festivals/holidays", headers=riya).status_code == 403 and client.post("/admin/festivals/holidays", headers=riya, json={"state": "TN"}).status_code == 403
    _on(monkeypatch); _state("TN"); _at(monkeypatch, "2027-01-10T09:00:00"); mine = lambda: client.get("/me/festivals", headers=riya).json()["closed"]; say = lambda s, ok=True: client.post("/admin/festivals/holidays", headers=admin, json={"state": s, "ok": ok})      # noqa: E731
    a = client.get("/admin/festivals/holidays", headers=admin).json(); assert mine() is None and "Kerala" in a["none"] and "Tamil Nadu" not in a["none"] and all(not x["by"] for x in a["lists"])
    assert say("KL").status_code == 422; r = say("TN").json(); assert next(x for x in r["lists"] if x["state"] == "TN")["by"]
    c = mine(); assert c["state"] == "TN" and c["banks"] and "Gazette" in c["source"] and c["url"].startswith("https://") and all(x["date"] >= "2027-01-10" for x in c["rows"]) and len(c["rows"]) == H.NEXT
    _state("KL"); assert mine() is None; _state("TN"); assert mine(); _at(monkeypatch, "2028-01-02T09:00:00"); assert mine() is None; _at(monkeypatch, "2027-01-10T09:00:00")      # another state, and a list that is over
    monkeypatch.setitem(H.lists()["by"], "TN", H.lists()["by"]["TN"][1:]); assert mine() is None; monkeypatch.undo()      # the list was changed: it is compared again
    _on(monkeypatch); _at(monkeypatch, "2027-01-10T09:00:00"); assert mine(); say("TN", False); assert mine() is None
    say("MZ"); _state("MZ"); assert mine()["banks"] is False

def test_the_last_step_back_takes_it_too(client, admin, monkeypatch):
    client.post("/admin/festivals/holidays", headers=admin, json={"state": "GA"}); p = client.get("/admin/festivals", headers=admin).json()["past"][0]; client.post(f"/admin/festivals/back/{p['v']}", headers=admin)
    assert not next(x for x in client.get("/admin/festivals/holidays", headers=admin).json()["lists"] if x["state"] == "GA")["by"]
