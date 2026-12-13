"""vibeloop2 MED: invisible tag letters can't hide inside a word; valid drawn-emoji sequences stay."""
from app import moji_text as MT

TAG = lambda s: "".join(chr(0xE0000 + ord(c)) for c in s)
JOY = "\U0001F600"
EMO = JOY + TAG("v42") + chr(0xE007F)


def test_clean_keeps_valid_sequences_only():
    assert MT.clean("b" + TAG("x") + "ad") == "bad"
    assert MT.clean("hi " + EMO + "!") == "hi " + EMO + "!"
    assert MT.clean("x" + TAG("v42") + chr(0xE007F)) == "x"                 # no emoji before it: not a drawn emoji
    assert MT.clean(JOY + TAG("v0") + chr(0xE007F)) == JOY                    # 0 is no drawn emoji
    assert MT.clean(JOY + TAG("v1001") + chr(0xE007F)) == JOY
    ICON = JOY + TAG("i3") + chr(0xE007F); assert MT.clean(ICON) == ICON and MT.clean(JOY + TAG("x3") + chr(0xE007F)) == JOY      # our icons; no other letter
    assert MT.clean("plain") == "plain" and MT.plain(EMO) == JOY
    assert MT.deep({"a": ["b" + TAG("z") + "ad", 3]}) == {"a": ["bad", 3]}


def test_a_word_filter_sees_the_hidden_word(client, riya):
    """Through the API: a body with a tag letter inside a word reaches the route already cleaned."""
    import json
    body = json.dumps({"text": "b" + TAG("q") + "ad " + EMO, "audience": "public", "kind": "thought"}, ensure_ascii=False).encode()
    r = client.post("/posts", content=body, headers={**riya, "Content-Type": "application/json"}); assert r.status_code == 200, r.text
    assert r.json()["text"] == "bad " + EMO
    esc = json.dumps({"text": "b" + TAG("q") + "ad", "audience": "public", "kind": "thought"}).encode()     # the same as \\u escapes
    assert client.post("/posts", content=esc, headers={**riya, "Content-Type": "application/json"}).json()["text"] == "bad"


def _through(path, body, ct="application/json"):
    import asyncio
    got = {}
    async def app(scope, receive, send):
        m = await receive(); got["body"] = m["body"]; got["len"] = dict(scope["headers"]).get(b"content-length")
    async def receive(): return {"type": "http.request", "body": body, "more_body": False}
    scope = {"type": "http", "method": "POST", "path": path, "headers": [(b"content-type", ct.encode()), (b"content-length", str(len(body)).encode())]}
    asyncio.run(MT.TagClean(app)(scope, receive, None)); return got


def test_signed_bodies_and_uploads_are_never_changed():
    """vibeloop2: a webhook's signature is over the exact bytes; forms and uploads are left alone; a changed body gets its new length."""
    raw = ('{"note": "b' + TAG("q") + 'ad"}').encode()
    for path in ("/webhooks/razorpay", "/webhooks/cashfree-payouts", "/partner-api/compare/feed", "/measure/conversions"):
        assert _through(path, raw)["body"] == raw, path
    assert _through("/chats/c1/messages", raw, "multipart/form-data; boundary=x")["body"] == raw
    g = _through("/chats/c1/messages", raw); assert g["body"] == b'{"note": "bad"}' and g["len"] == str(len(g["body"])).encode()
    g = _through("/chats/c1/messages", raw, "application/json; charset=utf-8"); assert g["body"] == b'{"note": "bad"}'
