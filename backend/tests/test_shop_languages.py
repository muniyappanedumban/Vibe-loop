"""Languages by place: the chosen language first, then city, state and zone, then English; a must-see film only in words a person has checked."""
import pytest
from sqlalchemy import delete
from app import models as M, shop_guides as G, shop_languages as L
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_guides import NEW, act, only
from tests.test_v6 import u  # noqa: F401
URL = "/admin/shop/desks/languages"; R = "checked for the test"

@pytest.fixture(autouse=True)
def clean(client):
    def wipe():
        with SessionLocal() as db: db.execute(delete(M.KV).where((M.KV.ns == G.SEEN) | (M.KV.ns == "places") | ((M.KV.ns == "shop") & (M.KV.key == "guides")))); db.commit()
    wipe(); yield; wipe()

def post(client, h, rid, action, **v): return client.post(f"{URL}/{rid}", headers=h, json={"action": action, "reason": R, "values": v})
def best(state="TN", lang=None, district=None):
    with SessionLocal() as db:
        x = M.User(id="t_lang", handle="t_lang", name="T", state=state, settings={"lang": lang} if lang else {}, profile={"district": district} if district else {}); return L.order(db, x)

def test_the_order_of_languages(client, admin):
    on = lambda **v: client.put(URL, headers=admin, json={"values": v, "reason": R}).status_code      # noqa: E731
    assert best() == ["en"] and on(en=False) == 400 and on(ta=True, hi=True, te=True) == 200 and best() == ["ta", "en"] and best(lang="te") == ["te", "ta", "en"] and best(lang="en") == ["en"] and best(state="") == ["en"]
    client.get("/geo/states"); assert post(client, admin, "new", "add", place="TN:nowhere", l1="te").status_code == 422 and post(client, admin, "new", "add", place="zone:IN-SOUTH", l1="hi").status_code == 200 and best() == ["ta", "hi", "en"]
    assert post(client, admin, "TN", "change", l1="xx").status_code == 422 and post(client, admin, "TN", "change", l1="te", l2="ta").status_code == 200 and best() == ["te", "ta", "hi", "en"]
    assert post(client, admin, "TN", "off").status_code == 200 and best() == ["hi", "en"] and post(client, admin, "TN", "back").status_code == 200 and best() == ["ta", "hi", "en"]
    assert [r["cells"][0] for r in client.get(f"{URL}?tab=zone", headers=admin).json()["rows"]][0] == "Add one" and len(client.get(URL, headers=admin).json()["rows"]) == 36

def test_a_must_see_film_waits_for_a_person(client, admin, riya, monkeypatch):
    for k in ("shop", "shopGuides"): monkeypatch.setitem(BASE["features"], k, True)
    monkeypatch.setattr(L, "order", lambda db, u: ["ta", "en"])
    assert act(client, admin, "new", "add", **NEW).status_code == 200; i = only(client, admin); act(client, admin, i, "on"); get = lambda: client.get("/shop/guides?side=store&kind=food", headers=riya).json()["guides"][0]      # noqa: E731
    assert act(client, admin, i, "say", lang="ta", title="உணவை சரியாக", ask="", answers="").status_code == 422 and act(client, admin, i, "say", lang="ta", title="உணவை சரியாக", ask="சீட்டு எங்கே?", answers="வெளியே | உள்ளே").status_code == 200
    assert get()["lang"] == "en" and act(client, admin, i, "checked", lang="ta").status_code == 200 and (get()["lang"], get()["title"], get()["answers"]) == ("ta", "உணவை சரியாக", ["வெளியே", "உள்ளே"])
    assert client.post(f"/shop/guides/{i}/seen", headers=riya, json={"answer": 0}).status_code == 200; row = client.get(f"/admin/shop/desks/guides/{i}", headers=admin).json()["table"]["rows"][0]; assert row[0] == "Tamil" and row[5] == 1
    assert act(client, admin, i, "change", **{**NEW, "title": "Pack it well"}).status_code == 200 and get()["lang"] == "en"      # new English words: read again
