"""RAJI on a call (owner 15 Dec): both say yes on that call, adults only, a sign for both, words wiped, all OFF by default."""
import pytest
from app import models as M
from app.db import SessionLocal
from app.config_resolver import BASE
from app.rji_ai import ENGINES
from app.rji_call import draw
from tests.test_v6 import u


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    def _on(*keys):
        for k in ("rji", *ENGINES, "calls", *keys): monkeypatch.setitem(BASE["features"], k, True)
    return _on

@pytest.fixture()
def call(client, dated):
    with SessionLocal() as db:
        c = M.Call(caller_id="u1", callee_id="u2", media="audio", status="answered", answered_at=M.now_ms()); db.add(c); db.commit(); cid = c.id
    yield cid
    with SessionLocal() as db: db.query(M.KV).filter(M.KV.ns == "rji_call", M.KV.key == cid).delete(); db.query(M.Call).filter(M.Call.id == cid).delete(); db.commit()

def test_off_by_default(client, call):
    a = u(client, "u1"); assert client.get(f"/rji/call/{call}", headers=a).status_code == 404

def test_both_say_yes_then_words_and_summary_then_wiped(client, call, on, admin):
    on("rjiOnCall", "rjiCallSummary"); a, b = u(client, "u1"), u(client, "u2")
    assert client.get(f"/rji/call/{call}", headers=u(client, "u3")).status_code == 404                 # not on the call
    r0 = client.post(f"/rji/call/{call}/ask", headers=a, json={"parts": ["summary", "translate"]}); assert r0.status_code == 200, r0.text; s = r0.json()
    assert s["on"] is False and s["parts"] == ["summary"] and s["sign"] is None                        # translate switch is off: not offered
    assert client.post(f"/rji/call/{call}/answer", headers=a, json={"yes": True}).status_code == 409    # the asker can't answer himself
    assert client.post(f"/rji/call/{call}/words", headers=a, json={"text": "hello"}).status_code == 409 # not on until both said yes
    s = client.post(f"/rji/call/{call}/answer", headers=b, json={"yes": True}).json()
    assert s["on"] is True and "Both of you said yes" in s["sign"] and set(s["yes"]) == {"u1", "u2"}
    client.post(f"/rji/call/{call}/words", headers=a, json={"text": "The venue for Saturday is the hall near the station. I will send the booking by tomorrow."})
    client.post(f"/rji/call/{call}/words", headers=b, json={"text": "Sounds good, the budget stays at twenty thousand rupees for everything."})
    assert client.get(f"/rji/call/{call}", headers=b).json()["words"] == 2
    r = client.post(f"/rji/call/{call}/summary", headers=b).json()
    assert any("booking" in t["text"] for t in r["todos"]) and r["todos"][0]["who"] == "u1" and any("budget" in p for p in r["points"])
    st = client.get(f"/rji/call/{call}", headers=a).json(); assert st["words"] == 0 and st["on"] is False       # wiped
    assert client.get("/admin/rji/call", headers=admin).json()["switches"]["rjiOnCall"] is True

def test_no_means_no_and_stop_and_call_end(client, call, on):
    on("rjiOnCall", "rjiCallSummary"); a, b = u(client, "u1"), u(client, "u2")
    client.post(f"/rji/call/{call}/ask", headers=a, json={"parts": ["summary"]})
    s = client.post(f"/rji/call/{call}/answer", headers=b, json={"yes": False}).json(); assert s["on"] is False and s["yes"] == []
    client.post(f"/rji/call/{call}/ask", headers=a, json={"parts": ["summary"]}); client.post(f"/rji/call/{call}/answer", headers=b, json={"yes": True})
    assert client.post(f"/rji/call/{call}/stop", headers=b).json()["on"] is False                       # either one stops it for both
    client.post(f"/rji/call/{call}/ask", headers=a, json={"parts": ["summary"]}); client.post(f"/rji/call/{call}/answer", headers=b, json={"yes": True})
    client.post(f"/rji/call/{call}/words", headers=a, json={"text": "Something said on the call that is long enough."})
    with SessionLocal() as db:
        from app.rji_call import call_ended
        db.get(M.Call, call).status = "ended"; call_ended(db, call); db.commit()
        v = db.get(M.KV, ("rji_call", call)).value; assert v["on"] is False and v["words"] == []

def test_adults_only(client, call, on):
    on("rjiOnCall"); a = u(client, "u1")
    with SessionLocal() as db: x = db.get(M.User, "u2"); keep = dict(x.profile or {}); x.profile = {**keep, "teen": True}; db.commit()
    try: assert client.post(f"/rji/call/{call}/ask", headers=a, json={"parts": []}).status_code == 403
    finally:
        with SessionLocal() as db: db.get(M.User, "u2").profile = keep; db.commit()

def test_draw_rules():
    p, t = draw([{"who": "x", "text": "Please call me after the meeting today. The report has three parts and two charts."}])
    assert t == [{"who": "x", "text": "Please call me after the meeting today."}] and p == ["The report has three parts and two charts."]

def test_captions_without_raji_both_say_yes_and_nothing_is_stored(client, call, on, monkeypatch):
    a, b = u(client, "u1"), u(client, "u2"); p = f"/rji/call/{call}"; monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "calls", True); sent = []
    monkeypatch.setattr("app.realtime.publish", lambda ids, e, *x, **k: sent.append((set(ids), e)))
    assert client.post(p + "/ask", headers=a, json={"parts": ["captions"]}).status_code == 404      # OFF
    monkeypatch.setitem(BASE["features"], "callCaptions", True); monkeypatch.setitem(BASE["features"], "rjiCallSummary", True)
    assert client.post(p + "/ask", headers=a, json={"parts": ["summary"]}).status_code == 404      # RAJI's parts need RAJI
    s = client.post(p + "/ask", headers=a, json={"parts": ["captions", "summary"], "canHear": False}); assert s.status_code == 200, s.text; s = s.json(); assert s["parts"] == ["captions"] and s["on"] is False and s["noWords"] == []
    assert client.post(p + "/words", headers=a, json={"text": "too early"}).status_code == 409
    s = client.post(p + "/answer", headers=b, json={"yes": True}).json(); assert s["on"] and s["noWords"] == ["u1"] and "RAJI" not in s["sign"] and "Nothing is kept" in s["sign"]
    assert client.post(p + "/words", headers=b, json={"text": "See you at six", "lang": "en"}).status_code == 200
    assert client.get("/rji/settings", headers=a).status_code == 404 and client.post(p + "/summary", headers=a).status_code == 409      # the rest of RAJI stays closed
    ids, e = sent[-1]; assert ids == {"u1", "u2"} and e["text"] == "See you at six" and "translated" not in e
    with SessionLocal() as db: v = db.get(M.KV, ("rji_call", call)).value; assert v["words"] == [] and "See you" not in str(v)
    assert client.post(p + "/stop", headers=a).json()["on"] is False and client.post(p + "/words", headers=b, json={"text": "after"}).status_code == 409

def test_captions_a_no_holds_for_that_call(client, call, monkeypatch):
    a, b = u(client, "u1"), u(client, "u2"); p = f"/rji/call/{call}"
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0)
    for k in ("calls", "callCaptions"): monkeypatch.setitem(BASE["features"], k, True)
    r = client.post(p + "/ask", headers=a, json={"parts": ["captions"]}); assert r.status_code == 200, r.text; assert client.post(p + "/answer", headers=b, json={"yes": False}).json()["on"] is False
    assert client.post(p + "/ask", headers=a, json={"parts": ["captions"]}).status_code == 409
    assert client.post(p + "/ask", headers=b, json={"parts": ["captions"]}).status_code == 200      # who said no may change their mind
