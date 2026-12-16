"""Highway Dash, Signal Express, Akhada Bout: OFF, admin's minutes a day, 18 and over, and only for staff to change."""
from app import arcade as A, config
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M


def _on(mp, *names):
    mp.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for n in names: mp.setitem(BASE["features"], n, True)

def test_off_open_age_and_time(client, riya, admin, monkeypatch):
    url = "/games/arcade/akhada"; ask = lambda g="akhada": client.get(f"/games/arcade/{g}", headers=riya).json()
    assert ask() == {"open": False, "why": "off", "minutesADay": None} and client.get("/games/arcade/chess", headers=riya).status_code == 404 and client.get(url).status_code == 401
    _on(monkeypatch, "chatGames", "game_akhada", "game_roadrace"); assert ask()["open"] and ask("roadrace")["open"] and not ask("railyard")["open"]
    b = {"minutesADay": 30, "adultsOnly": ["akhada"], "reason": "school nights"}
    assert client.put("/admin/games/arcade", headers=riya, json=b).status_code == 403
    for bad in ({**b, "minutesADay": 4}, {**b, "adultsOnly": ["chess"]}, {**b, "reason": "      "}): assert client.put("/admin/games/arcade", headers=admin, json=bad).status_code == 422
    assert client.put("/admin/games/arcade", headers=admin, json=b).json() == {"minutesADay": 30, "adultsOnly": ["akhada"]} == client.get("/admin/games/arcade", headers=admin).json()
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); was = dict(u.profile or {}); u.profile = {k: v for k, v in was.items() if k not in ("birthDate", "teen")}; db.commit()
    try:
        assert ask() == {"open": False, "why": "age", "minutesADay": 30} and ask("roadrace")["open"]
        reg = {g["id"]: g for g in client.get("/games/registry", headers=riya).json()}; assert reg["akhada"]["open"] is False and reg["roadrace"]["open"] is True and reg["roadrace"]["modes"] == ["solo"] and reg["roadrace"]["built"]
        with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "birthDate": "1990-01-01"}; db.commit()
        assert ask()["open"]
        client.put("/me/games/akhada", headers=riya, json={"on": False}); assert ask()["why"] == "off"; client.put("/me/games/akhada", headers=riya, json={"on": True})
    finally:
        with SessionLocal() as db: db.get(M.User, "usr_riya").profile = was; db.commit()
        client.put("/admin/games/arcade", headers=admin, json={"minutesADay": None, "adultsOnly": [], "reason": "back as it was"})
    assert set(A.GAMES) == {"roadrace", "railyard", "akhada"}
