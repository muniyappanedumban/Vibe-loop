"""Own questions on forms (G5, staff_fields.py, switch staffFormFields OFF): added on the desk, asked at once, no private kind of data, in the download and gone with the person."""
import pytest
from app import models as M, shop_admin as SA, staff_fields as F
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import ok, shop      # noqa: F401  (fixture)

DESK = "/admin/shop/desks/own-questions"

@pytest.fixture
def q(shop, monkeypatch):      # noqa: F811
    x = shop; monkeypatch.setitem(BASE["features"], F.FLAG, True); x.url = f"/forms/store/more?ref={x.sid}"
    def add(code=200, **v): return ok(x.c.post(f"{DESK}/new", headers=x.admin, json={"action": "add", "reason": "we need to know", "values": {"form": "store", "kind": "text", "class": "work", "name": "How many people work there?", "must": False, **v}}), code)
    def ids(): return {r["cells"][0]: r["id"] for r in ok(x.c.get(DESK, headers=x.admin))["rows"]}
    x.add, x.ids = add, ids; return x

def put(x, code=200, h=None, url=None, **v): return ok(x.c.put(url or x.url, headers=h or x.seller, json={"values": v}), code)

def test_off_nothing_is_asked(shop):      # noqa: F811
    x = shop; assert BASE["features"][F.FLAG] is False and x.c.get(f"/forms/store/more?ref={x.sid}", headers=x.seller).status_code == 404
    with SessionLocal() as db: assert F.missing(db, db.get(M.User, "u4"), "store", x.sid) is None

def test_added_asked_and_answered(q):
    x = q; x.add(kind="number", must=True); x.add(name="Do you open on Sunday?", kind="yesno"); x.add(name="Which side of town?", kind="choice", choices="North, South")
    ids = x.ids(); n, y, c = (ids[k] for k in ("How many people work there?", "Do you open on Sunday?", "Which side of town?"))
    got = ok(x.c.get(x.url, headers=x.seller))["questions"]; assert [g["id"] for g in got] == [n, y, c] and got[2]["choices"] == ["North", "South"] and got[0]["must"]
    assert [g["value"] for g in ok(x.c.get("/forms/store/more", headers=x.buyer))["questions"]] == ["", "", ""]      # before the store is kept: the questions only
    with SessionLocal() as db:
        from app.routes_shop_store import BEFORE_OPEN
        s = db.get(F.S.ShopStore, x.sid); why = [w for f in BEFORE_OPEN if (w := f(db, s))]; assert why == ["Please answer: How many people work there?"]
    for bad in ({n: "many"}, {y: "perhaps"}, {c: "East"}, {"q0": "x"}, {n: "1" * 301}): put(x, 422, **bad)
    put(x, **{n: "4", c: "North"}); assert {g["id"]: g["value"] for g in put(x, **{y: "no"})["questions"]} == {n: "4", y: "no", c: "North"}
    with SessionLocal() as db: assert F.missing(db, db.get(M.User, db.get(F.S.ShopStore, x.sid).owner_id), "store", x.sid) is None
    assert ["How many people work there?", "Own question", "4"] in ok(x.c.get(f"/admin/shop/desks/sellers/{x.sid}", headers=x.admin))["facts"]
    ok(x.c.post(f"{DESK}/{n}", headers=x.admin, json={"action": "off", "reason": "not needed now"})); assert n not in {g["id"] for g in ok(x.c.get(x.url, headers=x.seller))["questions"]}

def test_only_the_owner_of_the_store(q):
    x = q; x.add(); i = x.ids()["How many people work there?"]
    assert x.c.get(x.url, headers=x.buyer).status_code == 404; put(x, 404, h=x.buyer, **{i: "4"}); put(x, 404, url="/forms/store/more", **{i: "4"}); assert x.c.get("/forms/other/more", headers=x.seller).status_code == 404

@pytest.mark.parametrize("name", ["Your Aadhaar number", "PAN card number", "Bank account number", "Your religion", "What is your caste?", "OTP you got", "Do you have a disease?"])
def test_no_private_kind_of_data(q, name):
    x = q; assert "can't ask for" in x.add(422, name=name)["detail"]; x.add(422, kind="choice", name="Which one?", choices=f"{name}, Other"); assert len(x.ids()) == 1

def test_no_question_without_a_class(q):
    x = q; x.add(422, **{"class": ""}); x.add(422, **{"class": "secret"}); x.add(422, form="login"); x.add(422, kind="photo"); x.add(422, name="a"); x.add(422, kind="choice", choices="One")
    for n in range(F.MOST): x.add(name=f"Question {n}")
    x.add(409, name="One too many"); x.add(name="On the other form", form="driver")

def test_about_a_person_is_locked_downloaded_and_deleted(q):
    from app import erase_extra, export_kv
    x = q; x.add(name="Who looks after the shop at night?", **{"class": "person"}); i = x.ids()["Who looks after the shop at night?"]; put(x, **{i: "Selvi Amma"})
    with SessionLocal() as db:
        s = db.get(F.S.ShopStore, x.sid); uid = s.owner_id; r = db.get(M.KV, (F.ANS, F._key(uid, "store", x.sid))); assert "Selvi" not in str(r.value) and F.answers(db, uid, "store", x.sid) == {i: "Selvi Amma"}
        me = db.get(M.User, "u5"); me.role = "finance_viewer"; db.flush(); assert F.facts(db, me, uid, "store", x.sid)[0][2] == "Only for staff who may see people"
        me.role = "owner"; assert F.facts(db, me, uid, "store", x.sid)[0][2] == "Selvi Amma"; db.rollback()
        out = str(export_kv.export(db, uid)[0]); assert "Selvi Amma" in out and "Who looks after the shop at night?" in out
        erase_extra.run(db, uid); db.commit(); db.expire_all(); assert db.get(M.KV, (F.ANS, F._key(uid, "store", x.sid))) is None

def test_the_drivers_form(q):
    x = q; x.add(form="driver", name="Which languages do you speak?", must=True)
    with SessionLocal() as db: assert F.missing(db, db.get(M.User, "u1"), "driver") == "Please answer: Which languages do you speak?"
    i = x.ids()["Which languages do you speak?"]; put(x, h=x.buyer, url="/forms/driver/more", **{i: "Tamil and Hindi"})
    with SessionLocal() as db: assert F.missing(db, db.get(M.User, "u1"), "driver") is None

def test_the_desk_is_for_settings_staff_of_all_india(): d = SA.DESKS["own-questions"]; assert d.area == "config" and not d.by_place
