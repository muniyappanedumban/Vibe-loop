"""R125 data minimisation (vibeloop1): Expo's servers are abroad, so a push carries no message text, no name beyond what Glow's line shows, and no
email or phone. Hush shows only 'New message' (or 'Incoming call'); the app fetches the rest by id after it opens."""
import pathlib, re
from app import push as P


def test_only_push_py_talks_to_expo_and_every_send_is_minimised():
    app = pathlib.Path(P.__file__).parent
    talkers = {p.name for p in app.rglob("*.py") if "exp.host" in p.read_text() or "EXPO_URL" in p.read_text()}
    assert "httpx.post" not in (app / "integration_health.py").read_text()      # it only knows the address, to count how the calls of the others went
    assert talkers == {"push.py", "routes_integrations.py", "integration_health.py"}, talkers      # routes_integrations: the admin's reachability check, a fixed fake token and the word "test"
    ri = (app / "routes_integrations.py").read_text(); assert ri.count("httpx.post(EXPO_URL") == 1 and "ExponentPushToken[vibeloop-reachability-check]" in ri
    src = pathlib.Path(P.__file__).read_text()
    assert src.count("httpx.post(EXPO_URL") == 2      # _send (shaped by minimise) and _farewell (fixed words, empty data)
    send = src[src.index("def _send(uid: str"):src.index("def _receipts(")]
    deliver = src[src.index("def _deliver("):src.index("def _send(uid: str")]
    assert send.index("minimise(module, kind, title, body, data") < send.index("_deliver(db,") and "msgs = [" in deliver


def test_hush_carries_no_text_and_no_name():
    t, b, d = P.minimise("chat", "message", "Riya Kapoor", "see you at 7, my number is 9876543210",
                         {"route": "ChatThread", "params": {"id": "cv_1", "text": "secret"}, "preview": "secret", "from": "Riya Kapoor"})
    assert b == "New message" and "7" not in t + b and d == {"route": "ChatThread", "params": {"id": "cv_1"}}      # title: what the person's settings show (hush_gate)
    assert P.minimise("hush", "call", "Riya", "calling", {})[1] == "Missed call"


def test_glow_says_only_what_happened_unless_previews_are_on():
    canary = "CANARY-7d1f question about my exam"
    t, b, d = P.minimise("social", "comment", "Riya commented", canary, {"route": "PostDetail", "params": {"id": "p_1"}})
    assert (t, b) == ("LoopVib", "New comment") and canary not in str((t, b, d))
    t, b, _ = P.minimise("social", "addon", "Riya asked you", canary, {}); assert "CANARY" not in t + b and "Riya" not in t + b


def test_the_setting_is_off_and_owner_level():
    from app.user_app import BY_PATH
    s = BY_PATH["privacy.pushPreview"]; assert s["default"] is False and s["module"] == "global"


def test_glow_keeps_its_line_without_contact_details_when_previews_are_on():
    t, b, d = P.minimise("social", "like", "Riya liked your post", "write me at riya@example.com or +91 98765 43210", {"route": "PostDetail", "params": {"id": "p_1"}, "email": "x@y.z"}, preview=True)
    assert t == "Riya liked your post" and "@" not in b and not re.search(r"\d{6,}", b.replace(" ", "")) and d == {"route": "PostDetail", "params": {"id": "p_1"}}


def test_data_keeps_only_ids():
    _, _, d = P.minimise("social", "x", "t", "b", preview=True, data={"route": "A B <script>", "params": {"id": "ok_1", "userId": "u" * 80, "name": "Riya"}, "kind": "like", "huge": "x" * 500})
    assert d == {"params": {"id": "ok_1"}, "kind": "like"}


def test_a_digest_never_carries_other_peoples_words_and_hush_titles_are_names_only():
    """vibeloop5: a digest's body is other notices' titles; a planner event's title is the person's own words."""
    t, b, _ = P.minimise("social", "digest", "3 updates on Glow", "Riya sent you a kind note: CANARYTEXT", {})
    assert t == "3 updates on Glow" and "CANARY" not in b and "Riya" not in b
    src = pathlib.Path(P.__file__).read_text(); assert 'system = (force and kind != "digest") or kind in SYSTEM_WORDS' in src      # digest_due sends with force
    t, b, _ = P.minimise("chat", "reminder", "CANARY clinic visit", "Starts soon", {}); assert (t, b) == ("LoopVib", "You have a reminder")
    assert "CANARY" not in "".join(P.minimise("chat", "addon", "CANARY note", "x", {})[:2])
    assert P.minimise("chat", "message", "New message from Riya", "x", {})[0] == "New message from Riya"


def test_a_call_says_it_is_a_call_and_names_nobody_when_senders_are_hidden():
    d = {"route": "Call", "params": {"callId": "call_1"}}
    assert P.minimise(None, "call_invite", "Riya is calling", "Incoming voice call", d) == ("Riya is calling", "Incoming call", d)
    assert P.minimise("chat", "call", "Missed voice call from Riya", "", {})[1] == "Missed call"
    ring = {"route": "GroupCall", "params": {"callId": "c1", "convId": "cv", "media": "video", "ring": True}}
    assert P.minimise(None, "group_call", "Riya started a group call", "x", {**ring, "params": {**ring["params"], "title": "Family", "from": {"name": "Riya"}}})[2] == ring
    class U: settings = {"hush": {"notif": {"senders": False}}}
    assert P.hush_gate(None, U, "call_invite", d) == "private" and P.hush_gate(None, U, "ping", {}) == "private" and P.hush_gate(None, U, "reminder", {}) is True
    U.settings = {"hush": {"notif": {"calls": False}}}; assert P.hush_gate(None, U, "group_call", {}) is False
