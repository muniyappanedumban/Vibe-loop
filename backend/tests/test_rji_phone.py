"""R192 RAJI phone actions: wake word stripped, spoken request → device intent the person taps; UPI capped, PIN in the UPI app; admin per-action ON/OFF."""
import pytest
from app.config_resolver import BASE
from app.rji_ai import ENGINES
from app.rji_phone import strip_wake, parse, DEFAULTS

@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("rji", *ENGINES): monkeypatch.setitem(BASE["features"], k, True)

def test_wake_and_parse_rules():
    assert strip_wake("Hello RAJI, set alarm 6 am tomorrow") == ("set alarm 6 am tomorrow", True)
    assert strip_wake("RRJJ open maps")[0] == "open maps" and strip_wake("set alarm")[1] is False
    a = parse("put tomorrow 6am alarm", DEFAULTS); assert a["kind"] == "alarm" and (a["hour"], a["minute"], a["tomorrow"]) == (6, 0, True) and "SET_ALARM" in a["android"] and a["ios"] is None and a["fallback"]
    assert parse("kal subah saat baje alarm lagao", DEFAULTS)["hour"] == 7 and parse("alarm 9 pm", DEFAULTS)["hour"] == 21
    assert parse("open maps", DEFAULTS)["android"].startswith("geo:")                                    # LoopVib-only: no third-party messaging apps
    assert parse("open notes", DEFAULTS)["android"] is None                                              # unknown app: no link
    WA = {**DEFAULTS, "actions": {**DEFAULTS["actions"], "upiPay": True}}
    assert parse("gpay kholo", DEFAULTS)["android"].startswith("tez://")
    c = parse("call 98765 43210", DEFAULTS); assert c["kind"] == "call" and c["android"] == "tel:9876543210"
    m = parse("message Amma that I am reaching by 8", DEFAULTS); assert m["kind"] == "message" and m["via"] == "sms" and "reaching" in m["android"]
    assert parse("pay 200 to ravi@okaxis", DEFAULTS) is None and DEFAULTS["actions"]["upiPay"] is False  # money: OFF until the admin opts in
    p = parse("pay 200 to ravi@okaxis by gpay", WA); assert p["kind"] == "upiPay" and p["android"].startswith("tez://upi/pay?pa=ravi@okaxis&") and "am=200.00" in p["android"] and p["pinInApp"]
    assert parse("pay 5000 to ravi@okaxis", WA)["refused"] is True                          # over the admin cap
    assert parse("ravi ko 50 rupaye bhejo", WA)["upiId"] is None                              # a name is not a UPI id: UPI app opens with no payee
    assert parse("what is the weather", DEFAULTS) is None
    assert parse("open maps", {**DEFAULTS, "actions": {**DEFAULTS["actions"], "openApp": False}}) is None

def test_routes_need_switch_and_admin_controls(client, riya, admin, on):
    assert client.post("/rji/phone/intent", headers=riya, json={"text": "open maps"}).status_code == 403          # the person's switch is off by default
    client.put("/rji/settings", headers=riya, json={"switches": {"phone": True}})
    assert client.put("/admin/rji/phone", headers=admin, json={"actions": {"upiPay": True}}).status_code == 200
    r = client.post("/rji/phone/intent", headers=riya, json={"text": "hey rji open maps"}); assert r.status_code == 200, r.text; r = r.json(); assert r["woke"] and r["intent"]["kind"] == "openApp" and r["confirmRequired"]
    c = client.post("/rji/chat", headers=riya, json={"text": "Hello RAJI, pay 100 to ravi@okaxis"}).json()["reply"]
    assert c["intent"] == "phone" and c["actions"][0]["url"].startswith("upi://pay?pa=ravi@okaxis") and "PIN" in c["text"]
    assert client.put("/admin/rji/phone", headers=admin, json={"actions": {"upiPay": False}, "upiMaxRupees": 500}).status_code == 200
    assert client.post("/rji/phone/intent", headers=riya, json={"text": "pay 100 to ravi@okaxis"}).json()["intent"] is None
    for bad in ("javascript alert", "javascript:alert(1)", "data:text/html,x", "file:///etc", "content://sms", "intent:#Intent;end"):
        assert client.put("/admin/rji/phone", headers=admin, json={"apps": {"evil": bad}}).status_code == 422, bad
    assert client.put("/admin/rji/phone", headers=admin, json={"apps": {f"a{i}": "x://y" for i in range(41)}}).status_code == 422
    cap = client.get("/rji/phone/capabilities", headers=riya).json(); assert cap["upiMaxRupees"] == 500 and any("never pays" in x for x in cap["limits"])


def test_voice_sos_opens_the_dialler_first_and_the_admin_controls_it(client, riya, admin, on):
    a = parse("bachao", DEFAULTS); assert a["kind"] == "sos" and a["android"] == "tel:112" and a["ios"] == "tel:112" and "you press call" in a["say"]
    assert parse("call the police", DEFAULTS)["kind"] == "sos" and parse("emergency! open maps", DEFAULTS)["kind"] == "sos"      # before any other intent
    assert parse("help me write a post", DEFAULTS) is None and parse("call ravi", DEFAULTS)["kind"] == "call"                     # plain "help" is not an emergency
    assert parse("sos", {**DEFAULTS, "actions": {**DEFAULTS["actions"], "sos": False}}) is None
    assert client.put("/admin/rji/phone", headers=admin, json={"emergencyNumber": "abc"}).status_code == 422
    r = client.put("/admin/rji/phone", headers=admin, json={"emergencyNumber": "100"}); assert r.status_code == 200, r.text
    assert parse("sos", client.get("/admin/rji/phone", headers=admin).json())["android"] == "tel:100"


def test_patterns_stay_fast_on_hostile_input():
    """CodeQL py/polynomial-redos (PR #554): spaces and near-matches by the thousand must not slow a request down."""
    import time
    from app.rji_chat import REMEMBER, REMIND, _flat, take_me
    bad = ["call " + " " * 20000 + "x", "message a" + " ." * 10000 + "!", "pay 1" + "," * 20000 + " to", "a " * 15000 + "ko 5 bhejo x", "open " + "a " * 20000 + "!", "9" + " " * 30000 + "x alarm"]
    t0 = time.perf_counter()
    for s in bad:
        parse(s, DEFAULTS); take_me(s); REMEMBER.match(_flat("remember" + s)); REMIND.match(_flat("remind me " + s + " at" + " " * 9000))
    assert time.perf_counter() - t0 < 1.0


def test_pay_in_own_language_only_when_switched_on():
    from app.rji_phone import DEFAULTS, parse
    cfg = {**DEFAULTS, "actions": {**DEFAULTS["actions"], "upiPay": True}}
    assert parse("amma@okaxis ku 200 anuppu", cfg) is None                       # rajiPayLang OFF: not understood
    a = parse("amma@okaxis ku 200 anuppu", cfg, langs=True)
    assert a["kind"] == "upiPay" and a["rupees"] == 200 and a["upiId"] == "amma@okaxis" and a["pinInApp"] and "PIN" in a["say"] and "அனுப்ப" in a["say"]
    assert "am=200.00" in a["android"] and "tn=RAJI" in a["android"] and "AI" not in a["android"]
    b = parse("ravi@ybl ki 50 pampu", cfg, langs=True); assert b["rupees"] == 50 and "పంప" in b["say"]
    assert parse("ravi@ybl 99999 pathao", cfg, langs=True)["refused"]           # admin's upper limit still holds


def test_call_voice_server_is_typed_in_admin_and_read_by_the_status(client, riya, admin, on, monkeypatch):
    """Owner 28 Dec: the call voice server is an admin setting; until it is set RAJI in calls says waiting, whatever the switches say."""
    from app import rji_phone
    monkeypatch.delenv("RJI_CALL_BRIDGE_URL", raising=False); monkeypatch.setitem(BASE["features"], "rjiCallVoice", True); monkeypatch.setitem(BASE["features"], "calls", True)
    g = client.get("/admin/rji/phone", headers=admin).json(); assert g["callBridge"]["set"] is False and "waits" in g["callBridge"] and g["callBridge"]["waits"]
    assert client.put("/admin/rji/phone", headers=admin, json={"callBridgeUrl": "http://bridge.example.org/"}).status_code == 422
    assert client.put("/admin/rji/phone", headers=admin, json={"callBridgeUrl": "https://169.254.169.254/latest"}).status_code == 422
    assert client.put("/admin/rji/phone", headers=riya, json={"callBridgeUrl": "https://bridge.example.org/"}).status_code in (401, 403)
    r = client.put("/admin/rji/phone", headers=admin, json={"callBridgeUrl": "https://bridge.example.org/"}); assert r.status_code == 200 and r.json()["callBridge"] == {"set": True, "from": "admin", "waits": None}
    from app.db import SessionLocal
    with SessionLocal() as db: assert rji_phone.bridge_url(db) == "https://bridge.example.org/"
    c = client.get("/rji/phone/capabilities", headers=riya)
    if c.status_code == 200 and "callVoice" in c.json(): assert c.json()["callVoice"]["bridge"] is True and c.json()["callVoice"]["ready"] is False      # the person has not said yes
    r = client.put("/admin/rji/phone", headers=admin, json={"callBridgeUrl": ""}); assert r.json()["callBridge"]["set"] is False
