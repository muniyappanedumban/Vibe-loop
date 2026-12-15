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
    u = NS(id="u", settings={"notifyLook": {"privacy": "hidden"}})
    assert NL.shape(None, u, "message", "chat", "Riya", "x", {})[:2] == ("LoopVib", "New notification")


def test_bad_tile_falls_back(monkeypatch):
    import app.user_app as UA
    monkeypatch.setattr(UA, "setting", lambda db, k: {"notify.logoTile": "red;x"}.get(k))
    assert NL._admin(None)[3] == "#2541B2"


def test_the_list_says_why_only_while_raji_and_the_look_are_on(client, riya, monkeypatch):
    from app import models as M
    from app.config_resolver import BASE
    from app.db import SessionLocal
    with SessionLocal() as db:
        uid = client.get("/me", headers=riya).json()["id"]
        for k in ("follow", "security"): db.add(M.Notice(id=f"n_why_{k}", user_id=uid, kind=k, title="t", body="b", at=M.now_ms(), read=False))
        db.commit()
    rows = lambda: {n["id"]: n.get("why") for n in client.get("/notices", headers=riya).json()["items"]}
    assert rows()["n_why_follow"] is None
    for k in ("notifyLook", "raji01", "rji"): monkeypatch.setitem(BASE["features"], k, True)
    got = rows(); assert got["n_why_follow"] == "Glow:social:follow" and got["n_why_security"] == "Glow:security:security"
    assert {n["id"]: n.get("why") for n in client.get("/bootstrap", headers=riya).json()["notices"]}["n_why_follow"] == "Glow:social:follow"
    ask = lambda w: client.post("/raji/ask", headers=riya, json={"text": "Why did I get that notification?", "notifyWhy": w}).json()["say"]
    assert "turn off Glow activity" in ask(got["n_why_follow"]) and "cannot be turned off" in ask(got["n_why_security"])
