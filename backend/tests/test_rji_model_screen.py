"""R192 owner decision 7 + 12 Dec "admin model free, user side fee": admin picks the free on-device model
and device; the advanced cloud model is optional, OFF, and its fee is the admin-set plan price. No outside spend by default."""
import pytest
from app import models as M
from app.config_resolver import BASE
from app.rji_ai import ENGINES


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    def _on(off=()):
        for k in ("rji", *ENGINES): monkeypatch.setitem(BASE["features"], k, k not in off)
    return _on


def test_admin_model_catalogue_and_device(client, admin, on):
    on()
    c = client.get("/admin/rji/models", headers=admin).json()
    assert c["serverDevice"] == "cpu" and "catalogue" in c and c["devices"] == ["cpu", "gpu", "phone"]
    assert c["serverModel"] in c["catalogue"] and c["catalogue"][c["serverModel"]]["offline"] is True
    c = client.put("/admin/rji/models", headers=admin, json={"serverDevice": "gpu", "hfAccount": "owner-hf"}).json()
    assert c["serverDevice"] == "gpu" and c["hfAccount"] == "owner-hf"
    assert client.put("/admin/rji/models", headers=admin, json={"serverDevice": "quantum"}).status_code == 422


def test_user_model_screen_free_and_fee(client, riya, admin, on, monkeypatch):
    on()
    client.put("/admin/rji/entitlements", headers=admin, json={"externalModels": {"plus": "advanced"}})
    assert client.get("/rji/model", headers=riya).status_code == 404      # owner, 15 Dec: a person never sees a model, only plans
    assert client.get("/rji/model", headers=admin).json()["advanced"]["unlockTier"] is None      # the owner's paid-AI lock is off: the cloud model is in no plan
    monkeypatch.setattr("app.paid_ai.on", lambda db: True)      # the rest describes the screen once the owner has opened the lock
    # admin sets the Plus price (the fee) and grants advanced to Plus
    client.put("/admin/rji/plans", headers=admin, json={"plus": {"month": 14900}})
    client.put("/admin/rji/entitlements", headers=admin, json={"externalModels": {"plus": "advanced"}})
    m = client.get("/rji/model", headers=admin); assert m.status_code == 200, m.text
    m = m.json()
    assert m["free"]["cost"].startswith("Runs on your device") and m["free"]["active"] is True and m["free"]["offline"] is True
    assert m["advanced"]["adminEnabled"] is False                 # externalOn OFF by default = no outside spend
    assert m["advanced"]["unlockTier"] == "plus" and m["advanced"]["feeMonthPaise"] == 14900
    assert m["advanced"]["yourTier"]


def test_user_model_screen_off_when_rji_off(client, riya):
    assert client.get("/rji/model", headers=riya).status_code == 404


def test_phone_model_is_off_until_the_admin_enters_a_file_and_turns_it_on(client, riya, admin, monkeypatch):
    from app import config as cfg
    from app.config_resolver import BASE
    monkeypatch.setattr(cfg, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "rji", True)
    assert client.get("/rji/model/phone", headers=riya).status_code == 404                                    # off by default
    assert client.put("/admin/rji/models", headers=admin, json={"phoneOn": True}).status_code == 409          # no file yet
    assert client.put("/admin/rji/models", headers=admin, json={"phoneModelUrl": "http://x/m.gguf"}).status_code == 422      # https and .gguf only
    assert client.put("/admin/rji/models", headers=admin, json={"phoneModelSha256": "nothex"}).status_code == 422
    r = client.put("/admin/rji/models", headers=admin, json={"phoneOn": True, "phoneModelName": "Qwen 2.5 1.5B", "phoneModelUrl": "https://models.example/qwen.gguf", "phoneModelMb": 1000, "phoneModelSha256": "0" * 64})
    assert r.status_code == 200, r.text
    j = client.get("/rji/model/phone", headers=riya).json()
    assert j["url"].endswith(".gguf") and j["sha256"] == "0" * 64 and j["sizeMb"] == 1000 and j["wifiOnly"] is True and "never leaves the phone" in j["note"]
    client.put("/rji/settings", headers=riya, json={"switches": {"chat": False}})
    assert client.get("/rji/model/phone", headers=riya).status_code == 403                                    # the person's own switch wins
    client.put("/admin/rji/models", headers=admin, json={"phoneOn": False}); client.put("/rji/settings", headers=riya, json={"switches": {"chat": True}})
    assert client.get("/rji/model/phone", headers=riya).status_code == 404


def test_reply_language_is_decided_in_code_and_sent_to_the_model(monkeypatch):
    """13 Dec real-model test: 'match the language' made a 7B model answer English in Hindi. The order is now explicit, from the person's last message."""
    import httpx
    from app import rji_models as R
    assert R.reply_rule("How do I check a scam message?").startswith("Reply in simple English only")
    assert "Hindi, in its own script" in R.reply_rule("कल सुबह 6 बजे का अलार्म")
    assert "Hinglish" in R.reply_rule("Kal payment aayega kya? Mera payout pending hai")
    assert "Tamil" in R.reply_rule("என் ஆர்டர் எங்கே") and "Telugu" in R.reply_rule("నా ఆర్డర్ ఎక్కడ ఉంది?")
    sent = {}
    class Resp:
        status_code = 200
        def json(self): return {"message": {"content": "ok"}}
    monkeypatch.setattr(httpx, "post", lambda url, json, timeout, **kw: (sent.update(json) or Resp()))
    cfg = {**R.DEFAULTS, "serverOn": True, "serverModel": "stub"}
    assert R.server_reply(cfg, [{"from": "user", "text": "hello"}, {"from": "rji", "text": "नमस्ते"}, {"from": "user", "text": "నా ఆర్డర్ ఎక్కడ ఉంది?"}]) == "ok"
    assert sent["messages"][0]["content"].endswith("Reply only in Telugu, in its own script.")          # the person's LAST message decides, not RAJI's
    R.server_reply(cfg, [{"from": "system", "text": "Translate to Hindi."}, {"from": "user", "text": "Good morning"}])
    assert "Reply in simple English" not in sent["messages"][0]["content"] and "Translate to Hindi." in sent["messages"][0]["content"]   # a caller with its own instructions is not overruled
    assert [m["role"] for m in sent["messages"]] == ["system", "user"]


def test_replies_are_checked_in_code_retried_once_then_dropped(monkeypatch):
    """13 Dec Gemma tests: invented or wrong app sections, another script's letters, Hinglish answered in English, Tanglish misread."""
    import httpx
    from app import rji_models as R
    te = R.reply_plan("నా ఆర్డర్ ఎక్కడ ఉంది?"); kn = R.reply_plan("ನನ್ನ ಆರ್ಡರ್ ಎಲ್ಲಿದೆ?"); en = R.reply_plan("where is my money"); hl = R.reply_plan("Kal payment aayega kya? Mera payout pending hai")
    assert R.reply_faults("క్షమించండి, LoopVib యాప్‌లో చూడండి. 2 నిమిషాలు.", te) == []            # own script, the brand name, digits and joiners are fine
    assert R.reply_faults("ನಿಮ್ಮ ಆર્ડರ್ ನೋಡಿ", kn) == ["script"]                                   # Gujarati letters inside Kannada
    assert R.reply_faults("మీ ఆర్డర్ల విభాగంలో చూడండి", te) == ["place"] and R.reply_faults("ಆರ್ಡರ್ ಟ್ಯಾಬ್ ನೋಡಿ", kn) == ["place"]   # a section named in the language's own letters
    assert R.reply_faults("ನಿಮ್ಮ разрешение ನೋಡಿ", kn) == ["script"]
    bn = R.reply_plan("আমার অর্ডার কোথায়?"); assert R.reply_faults("আপনার অর্ডার অ্যাপে দেখুন। আমি এটি দেখতে পারি না।", bn) == [] and R.reply_faults("ಕ್ಷಮಿಸಿ, ಆ್ಯಪ್‌ನಲ್ಲಿ ನೋಡಿ।", kn) == []   # the danda belongs to every Indian script
    assert R.reply_faults("আপনার order অ্যাপে আছে।", bn) == [] and R.reply_faults("আপনার Orders এ দেখুন", bn) == ["place"] and R.reply_faults("আপনার order history দেখুন", bn) == ["place"]   # one everyday word passes; a name or a phrase does not                              # any other writing system
    assert R.reply_faults("ನೀವು Account Activity ವಿಭಾಗದಲ್ಲಿ ನೋಡಬಹುದು", kn) == ["place"]            # an English name inside an Indian-language reply
    assert R.reply_faults("Check the 'Payments' part", en) == ["place"] and R.reply_faults("Go to the Payout Details section", en) == ["place"]
    assert R.reply_faults("I can't see your payments. Please look in the app.", en) == []          # an apostrophe is not a quotation mark
    assert R.reply_faults("Let's check your payout in the app.", hl) == ["lang"] and R.reply_faults("Main aapka payout nahi dekh sakta, app mein dekhiye.", hl) == []
    calls = []; answers = []
    class Resp:
        status_code = 200
        def __init__(self, t): self.t = t
        def json(self): return {"message": {"content": self.t}}
    def post(url, json, timeout, **kw): calls.append(json); return Resp(answers.pop(0))
    monkeypatch.setattr(httpx, "post", post)
    cfg = {**R.DEFAULTS, "serverOn": True, "serverModel": "big", "modelByLang": {"hi-Latn": "small", "ta": "gone"}, "disabledModels": ["gone"]}
    answers[:] = ["Look in the Orders section.", "Please look in the app."]
    assert R.server_reply(cfg, [{"from": "user", "text": "Where is my order?"}]) == "Please look in the app."
    assert len(calls) == 2 and "broke a rule" in calls[1]["messages"][0]["content"] and "Never name an app screen" in calls[0]["messages"][0]["content"]
    answers[:] = ["See the Orders tab.", "See the Payments page."]; assert R.server_reply(cfg, [{"from": "user", "text": "Where is my order?"}]) is None       # twice wrong: no reply, never a wrong one
    answers[:] = ["Kal tak aa jayega, app mein dekh lijiye."]; calls.clear()
    assert R.server_reply(cfg, [{"from": "user", "text": "Kal payment aayega kya? Mera payout pending hai"}]) and calls[0]["model"] == "small"      # per-language model
    answers[:] = ["ஆப்பில் பாருங்கள்."]; calls.clear()
    assert R.server_reply(cfg, [{"from": "user", "text": "என் ஆர்டர் எங்கே இருக்கிறது?"}]) and calls[0]["model"] == "big"                         # a disabled model is never used
    calls.clear(); assert R.server_reply(cfg, [{"from": "user", "text": "naalaikku kadai thirakkuma? oru vari la sollu"}]) == R.CANT_READ and calls == []   # no model call, no guess
