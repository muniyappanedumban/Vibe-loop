"""OneTap orders. The connection used here lives in this file only: the app has none."""
import pytest
from datetime import date
from sqlalchemy import func, select, text
from app import models as M, onetap_connect as K, routes_onetap_orders as R
from app.db import SessionLocal
from app.models_onetap import OneTapEvent, OneTapOrder as O

KEYS = "k" * 20
BODY = {"key": KEYS, "items": [{"id": "x", "n": 1}], "agreedTotal": 13000, "currency": "INR"}


class Fake:
    connected = True
    def __init__(self): self.calls, self.asked, self.fail, self.answer = [], [], None, K.Answer("R1", "placed", 13000, "INR", "Sample idli set")
    def place(self, **k):
        self.calls.append(k)
        with SessionLocal() as s: assert s.scalar(select(func.count()).select_from(O).where(O.client_key == k["key"])) == 1, "the row is there for everybody before the other server hears of it"
        if self.fail: raise self.fail
        return self.answer
    def ask(self, key): self.asked.append(key); return self.answer


@pytest.fixture()
def world(client, riya, monkeypatch):
    f = Fake(); monkeypatch.setattr(R.K, "connector", lambda app: f if app == "food" else K.NotConnected(app))
    h = riya; uid = client.get("/me", headers=h).json()["id"]
    with SessionLocal() as s:
        u = s.get(M.User, uid); u.profile = {**(u.profile or {}), "birthDate": "1990-01-01", "teen": False}
        s.commit()
    monkeypatch.setattr(R, "on", lambda db, u, app: R.is_known_adult(u) and getattr(f, "on", True))
    return client, h, uid, f


def test_not_connected_refuses_before_anything_is_written(world):
    c, h, uid, f = world; r = c.post("/onetap/ride/orders", headers=h, json=BODY)
    assert r.status_code == 503 and "isn't connected yet" in r.json()["detail"]
    with SessionLocal() as s: assert s.scalar(select(func.count()).select_from(O)) == 0


def test_the_app_ships_without_a_connection():
    for a in K.APPS:
        c = K.connector(a); assert c.connected is False
        for m in ("catalog", "quote", "place", "ask", "event"):
            with pytest.raises(K.NotConnectedError): getattr(c, m)()


def test_placed_once_for_the_same_key(world):
    c, h, uid, f = world; a = c.post("/onetap/food/orders", headers=h, json=BODY).json(); b = c.post("/onetap/food/orders", headers=h, json=BODY).json()
    assert len(f.calls) == 1 and a["id"] == b["id"] and a["state"] == "placed" and a["total"] == 13000 and a["text"] == "Sample idli set"


def test_same_key_other_contents_is_refused(world):
    c, h, uid, f = world; c.post("/onetap/food/orders", headers=h, json=BODY); r = c.post("/onetap/food/orders", headers=h, json={**BODY, "agreedTotal": 1})
    assert r.status_code == 409 and len(f.calls) == 1


def test_a_lost_answer_is_unknown_and_never_placed_again(world):
    c, h, uid, f = world; f.fail = TimeoutError(); a = c.post("/onetap/food/orders", headers=h, json=BODY); assert a.status_code == 200 and a.json()["state"] == "unknown" and a.json()["total"] is None
    f.fail = None; b = c.post("/onetap/food/orders", headers=h, json=BODY).json(); assert b["state"] == "unknown" and len(f.calls) == 1
    d = c.post(f"/onetap/orders/{b['id']}/ask", headers=h).json(); assert d["state"] == "placed" and f.asked == [KEYS] and len(f.calls) == 1


def test_asked_and_not_known_there_stays_unknown(world):
    c, h, uid, f = world; f.fail = TimeoutError(); i = c.post("/onetap/food/orders", headers=h, json=BODY).json()["id"]; f.answer = None
    assert c.post(f"/onetap/orders/{i}/ask", headers=h).json()["state"] == "unknown" and len(f.calls) == 1


@pytest.mark.parametrize("e,total", [(K.Refused("Closed now"), None), (K.Changed(15000, "INR"), 15000)])
def test_refused_or_changed(world, e, total):
    c, h, uid, f = world; f.fail = e; r = c.post("/onetap/food/orders", headers=h, json=BODY); assert r.status_code == 409 and r.json()["detail"].get("total") == total
    with SessionLocal() as s: o = s.scalar(select(O)); assert o.state == "refused" and o.total_minor is None


def test_the_total_is_the_other_apps(world):
    c, h, uid, f = world; f.answer = K.Answer("R1", "placed", 14500, "INR", "t"); assert c.post("/onetap/food/orders", headers=h, json=BODY).json()["total"] == 14500


def test_encrypted_at_rest(world):
    c, h, uid, f = world; c.post("/onetap/food/orders", headers=h, json=BODY)
    with SessionLocal() as s: raw = s.scalar(text("select text_enc from onetap_orders")); assert raw and "idli" not in raw


def test_not_for_minors_unknown_age_or_when_off(world):
    c, h, uid, f = world
    for prof in ({"birthDate": None}, {"birthDate": f"{date.today().year - 16}-01-01"}, {"birthDate": "1990-01-01", "teen": True}):
        with SessionLocal() as s: u = s.get(M.User, uid); u.profile = {**(u.profile or {}), "teen": False, **prof}; s.commit()
        assert c.post("/onetap/food/orders", headers=h, json=BODY).status_code == 404
    assert f.calls == []


def test_after_a_switch_off_own_orders_stay_readable_and_can_be_asked(world):
    c, h, uid, f = world; i = c.post("/onetap/food/orders", headers=h, json=BODY).json()["id"]; f.on = False
    assert c.post("/onetap/food/orders", headers=h, json={**BODY, "key": "z" * 20}).status_code == 404 and c.get("/onetap/orders", headers=h).json()["count"] == 1 and c.post(f"/onetap/orders/{i}/ask", headers=h).status_code == 200


def test_somebody_elses_is_not_there(world):
    c, h, uid, f = world; i = c.post("/onetap/food/orders", headers=h, json=BODY).json()["id"]
    with SessionLocal() as s: o = s.get(O, i); o.user_id = s.scalar(select(M.User.id).where(M.User.id != uid)); s.commit()
    assert c.post(f"/onetap/orders/{i}/ask", headers=h).status_code == 404 and c.delete(f"/onetap/orders/{i}", headers=h).status_code == 404 and c.get("/onetap/orders", headers=h).json()["items"] == []


@pytest.mark.parametrize("old,new,ok", [("unknown", "placed", 1), ("placed", "accepted", 1), ("accepted", "placed", 0), ("done", "cancelled", 0), ("cancelled", "placed", 0), ("refused", "placed", 0), ("placed", "odd", 0), ("odd", "placed", 0), ("placed", "placed", 0), ("unknown", "cancelled", 1)])
def test_states_go_forward(old, new, ok): assert R.may_move(old, new) is bool(ok)


def test_events_once_and_only_about_known_orders(world):
    c, h, uid, f = world; c.post("/onetap/food/orders", headers=h, json=BODY); a = K.Answer("R1", "on_the_way", 13000, "INR", "t")
    with SessionLocal() as s: assert [R.incoming(s, "food", "e1", "R1", a), R.incoming(s, "food", "e1", "R1", a), R.incoming(s, "food", "e2", "R9", a), R.incoming(s, "ride", "e1", "R1", a)] == ["taken", "again", "unknown order", "unknown order"]
    assert c.get("/onetap/orders", headers=h).json()["items"][0]["state"] == "on_the_way"


def test_old_events_go(world):
    with SessionLocal() as s:
        s.add_all([OneTapEvent(app="food", event_id="a", at=M.now_ms() - 91 * R.DAY), OneTapEvent(app="food", event_id="b", at=M.now_ms())]); s.commit(); assert R.purge(s) == 1
        assert s.scalars(select(OneTapEvent.event_id)).all() == ["b"]


def test_taken_away_by_the_person_only_when_finished(world):
    c, h, uid, f = world; i = c.post("/onetap/food/orders", headers=h, json=BODY).json()["id"]; assert c.delete(f"/onetap/orders/{i}", headers=h).status_code == 409
    with SessionLocal() as s: R.take(s, i, K.Answer("R1", "done", 13000, "INR", "t")); s.commit()
    assert c.delete(f"/onetap/orders/{i}", headers=h).status_code == 200
    with SessionLocal() as s: o = s.get(O, i); assert (o.user_id, o.text_enc, o.state) == (None, None, "done")


def test_an_answer_after_the_person_is_gone_keeps_no_text(world):
    c, h, uid, f = world; f.fail = TimeoutError(); i = c.post("/onetap/food/orders", headers=h, json=BODY).json()["id"]
    with SessionLocal() as s: u = s.get(M.User, uid); u.settings = {**(u.settings or {}), "deletedAt": 1}; s.commit()
    with SessionLocal() as s: o = R.take(s, i, f.answer); s.commit(); assert o.state == "placed" and o.text_enc is None
    with SessionLocal() as s: s.execute(text("delete from onetap_orders")); s.commit(); assert R.take(s, i, f.answer) is None


def test_the_loop_is_started_and_goes_on_after_an_error(monkeypatch):
    import inspect, app.main as A
    assert 'jobs.start("onetap", onetap_loop, stop)' in inspect.getsource(A)
    n = []; monkeypatch.setattr(R, "purge", lambda db: (n.append(1), 1 / 0)); ticks = iter([False, False, True]); R.onetap_loop(type("S", (), {"wait": lambda self, t: next(ticks)})()); assert len(n) == 2


def test_orders_whose_time_is_over_lose_person_and_text(world):
    c, h, uid, f = world; i = c.post("/onetap/food/orders", headers=h, json=BODY).json()["id"]
    with SessionLocal() as s: s.get(O, i).purge_at = M.now_ms() - 1; s.commit(); R.purge(s)
    with SessionLocal() as s: o = s.get(O, i); assert (o.user_id, o.text_enc, o.purge_at) == (None, None, None)


def test_partner_gets_a_pseudonym_not_our_id_and_finished_orders_get_a_purge_date(world):
    """vibeloop5 LOW: a per-partner pseudonym goes to the partner. vibeloop2 LOW-5: a finished order gets purge_at."""
    c, h, uid, f = world
    f.answer = K.Answer("R1", "done", 13000, "INR", "t")
    i = c.post("/onetap/food/orders", headers=h, json=BODY).json()["id"]
    sent = f.calls[-1]["user"]
    assert sent != uid and sent == R.partner_ref("food", uid) and R.partner_ref("ride", uid) != sent
    with SessionLocal() as s: assert s.get(O, i).purge_at is not None
