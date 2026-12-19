"""Owner 20 Dec: live train status and fares (travelPnr) and booking (travelBooking), both OFF; keys typed in Plugs, never shown back.
No key = "Live status is not connected yet", never an error; booking stays closed until the key AND the owner's switch-on."""
import httpx
from app import travel_status as TS
from app.config_resolver import BASE
from tests.test_travel import on  # noqa: F401


class _R:
    status_code = 200
    def json(self): return {"pnr": "1234567890", "status": "CNF"}


def test_status_fares_booking(client, riya, admin, on, monkeypatch):
    [monkeypatch.setitem(BASE["features"], k, False) for k in ("travelPnr", "glow.travelPnr")]          # the fixture opens every travel part
    assert client.get("/travel/pnr/1234567890", headers=riya).status_code == 404                                  # OFF
    [monkeypatch.setitem(BASE["features"], k, True) for k in ("travelPnr", "glow.travelPnr")]
    assert client.get("/travel/pnr/1234567890", headers=riya).json() == {"live": False, "says": TS.NOT_YET}         # no key yet
    assert client.get("/travel/pnr/12", headers=riya).status_code == 400
    r = client.put("/admin/integrations", headers=admin, json={"trains": {"apiKey": "sk_test_SECRET99", "apiUrl": "https://rail.example/pnr/{pnr}",
                                                                                  "faresUrl": "https://rail.example/fares?f={from}&t={to}&d={date}", "enabled": True}})
    assert r.status_code == 200, r.text
    assert "sk_test_SECRET99" not in client.get("/admin/integrations", headers=admin).text                           # never shown back
    seen = []; monkeypatch.setattr(httpx, "get", lambda url, headers, timeout: seen.append((url, headers)) or _R())
    assert client.get("/travel/pnr/1234567890", headers=riya).json()["data"]["status"] == "CNF"
    assert seen[-1] == ("https://rail.example/pnr/1234567890", {"Authorization": "sk_test_SECRET99"})
    assert client.get("/travel/fares?frm=Salem&to=Chennai&date=2026-12-24", headers=riya).json()["live"] is True and "f=Salem&t=Chennai" in seen[-1][0]
    monkeypatch.setattr(httpx, "get", lambda *a, **k: (_ for _ in ()).throw(httpx.ConnectError("down")))
    assert client.get("/travel/pnr/1234567890", headers=riya).json()["says"] == TS.NOT_YET                          # provider down: no error
    assert client.get("/travel/booking", headers=riya).json() == {"open": False, "says": TS.BOOK_LATER}             # switch OFF
    [monkeypatch.setitem(BASE["features"], k, True) for k in ("travelBooking", "glow.travelBooking")]
    assert client.get("/travel/booking", headers=riya).json()["open"] is False                                       # no key yet
    client.put("/admin/integrations", headers=admin, json={"travelBooking": {"apiKey": "bk_x_SECRET", "url": "https://book.example", "enabled": True}})
    assert client.get("/travel/booking", headers=riya).json() == {"open": True}


def test_shipped_off():
    assert BASE["features"]["travelPnr"] is False and BASE["features"]["travelBooking"] is False
