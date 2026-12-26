"""Five feelings (features.fiveFeels, ON since 27 Dec): a like with a feeling. One row, one number; off, a new one is refused and a given one can still be taken back."""
from app.config_resolver import BASE
from app.user_app import FEELS
from tests.test_engines26_b3 import pick

def test_a_feeling_is_one_like_and_the_switch_decides(client, riya, monkeypatch):
    pid = next(p["id"] for p in client.get("/bootstrap", headers=riya).json()["social"]["posts"] if not p["mine"])
    tap = lambda key, on: client.post(f"/posts/{pid}/react", headers=riya, json={"key": key, "on": on})
    monkeypatch.setitem(BASE["features"], "fiveFeels", False)
    tap("heart", False); before = sum(tap("heart", True).json()["reactions"].values())
    assert tap("f_calm", True).status_code == 403 and tap("f_angry", True).status_code == 400
    monkeypatch.setitem(BASE["features"], "fiveFeels", True)
    for k in FEELS:
        r = tap(k, True); assert r.status_code == 200, r.text
        got = r.json()["reactions"]; assert got[k] >= 1 and sum(got.values()) == before and [x for x in FEELS if x in got] == [k]
    assert client.get("/bootstrap", headers=riya).json()["social"]["myReacts"][pid] == FEELS[-1]
    pick(monkeypatch, "defaults.engines.feelKinds", ["calm"])
    assert tap("f_iconic", True).status_code == 403 and tap("f_calm", True).status_code == 200
    monkeypatch.setitem(BASE["features"], "fiveFeels", False)
    assert tap("f_unreal", True).status_code == 403 and tap("f_calm", True).status_code == 200      # the same one again changes nothing
    r = tap("f_calm", False); assert r.status_code == 200 and "f_calm" not in r.json()["reactions"] and sum(r.json()["reactions"].values()) == before - 1
