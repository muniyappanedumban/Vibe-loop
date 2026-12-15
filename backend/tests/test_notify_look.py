from types import SimpleNamespace as NS
from app import notify_look as NL


def _fake(monkeypatch, on=True, parts=("source", "actions", "group", "privacy"), kinds=NL.KINDS, priv="full"):
    import app.realtime as R
    monkeypatch.setattr(R, "feature", lambda db, u, k: on)
    monkeypatch.setattr(NL, "_admin", lambda db: (list(parts), list(kinds), priv, "#2541B2"))
    monkeypatch.setattr(NL, "badge", lambda db, uid: 3)


def test_source_labels():
    assert NL.source("message", "chat") == "Hush" and NL.source("call", "chat") == "Hush call" and NL.source("like", "social") == "Glow"
    assert NL.source("x", "rji") == "RAJI" and NL.source("x", "adworks") == "Ads Manager" and NL.source("x", "web") == "website"


def test_off_sends_as_before(monkeypatch):
    _fake(monkeypatch, on=False)
    assert NL.shape(None, NS(id="u", settings={}), "message", "chat", "T", "B", {}) is None
    _fake(monkeypatch)
    assert NL.shape(None, NS(id="u", settings={}), "security", None, "T", "B", {}, force=True) is None


def test_parts_need_admin_and_person(monkeypatch):
    _fake(monkeypatch)
    d = {"params": {"id": "c_abc123"}}
    r = NL.shape(None, NS(id="u", settings={}), "message", "chat", "Riya", "New message", d)
    assert r is not None and len(r) == 4
    t, b, data, extra = r
    assert extra == {} and data["src"] == "Hush" and data["why"].startswith("Hush:messages")
    u = NS(id="u", settings={"notifyLook": {"source": True, "actions": True, "group": True, "badge": True}})
    r = NL.shape(None, u, "message", "chat", "Riya", "New message", d)
    assert r is not None and len(r) == 4
    _t, _b, _d, extra = r
    assert extra == {"subtitle": "Hush", "categoryId": "vl_chat", "threadId": "c_abc123"}      # badge not allowed by the admin


def test_kinds_and_privacy(monkeypatch):
    _fake(monkeypatch, kinds=["calls"])
    assert NL.shape(None, NS(id="u", settings={}), "message", "chat", "T", "B", {}) == ("drop", "admin_kind_off")
    _fake(monkeypatch, priv="name")
    u = NS(id="u", settings={"notifyLook": {"privacy": "full"}})
    assert NL.shape(None, u, "like", "social", "Asha", "liked your post", {})[:2] == ("Asha", "New notification")      # the person can't show more than the admin
    u = NS(id="u", settings={"notifyLook": {"privacy": "hidden", "kindsOff": ["social"]}})
    assert NL.shape(None, u, "like", "social", "Asha", "x", {}) == ("drop", "kind_off")
    assert NL.shape(None, u, "message", "chat", "Riya", "x", {})[:2] == ("LoopVib", "New notification")


def test_bad_tile_falls_back(monkeypatch):
    import app.user_app as UA
    monkeypatch.setattr(UA, "setting", lambda db, k: {"notify.logoTile": "red;x"}.get(k))
    assert NL._admin(None)[3] == "#2541B2"
