"""Chat engines of the social engines page (26 Dec 2026, all OFF): voice wave, vanishing chat, four in a row, friend flame with a freeze pass, living theme."""
import shutil, subprocess
from datetime import datetime, timedelta, timezone
import pytest
from sqlalchemy import select
from app import engine_chat as EC, models as M
from app.chat_games import four_of
from app.db import SessionLocal
from tests.conftest import login
from tests.test_v4 import upload
from tests.test_v5 import set_features
from tests.test_v6 import recv_until, tok

ff = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
DAY = 86400_000
who = lambda c, x: login(c, f"{x}@demo.vibeloop.app")


def fresh(cid):
    """The seeded chat without its messages, passes and vanishing."""
    with SessionLocal() as db:
        db.query(M.ChatMsg).filter(M.ChatMsg.conv_id == cid).delete(); db.query(M.KV).filter(M.KV.ns == EC.FREEZE).delete()
        c = db.get(M.Conv, cid); c.state = {k: v for k, v in (c.state or {}).items() if k != "_vanish"}; db.commit()


def test_a_wave_is_34_letters():
    import numpy as np
    x = (np.sin(np.arange(8000) / 3) * np.linspace(0, 20000, 8000)).astype(np.int16); w = EC.wave_of(x.tobytes())
    assert len(w) == 34 and w[-1] == "z" and w[0] < w[10] < w[25] and EC.wave_of(b"\0" * 9000) is None and EC.wave_of(b"ab") is None and EC.wave_of(x.tobytes() + b"\1")


@ff
def test_voice_wave(client, admin, riya, tmp_path):
    f = tmp_path / "a.m4a"; subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=440:duration=2", "-af", "afade=in:d=1.5", "-c:a", "aac", str(f)], check=True)
    url = upload(client, riya, "a.m4a", f.read_bytes(), durationSec=2)["url"]
    m = client.post("/conv/cv_u1/messages", headers=riya, json={"kind": "voice", "text": "", "attachment": {"url": url, "durationSec": 2}}); assert m.status_code == 200, m.text
    mid = m.json()["id"]; u1 = who(client, "u1"); get = lambda h: client.get(f"/messages/{mid}/wave", headers=h)
    assert get(u1).status_code == 404      # OFF
    set_features(client, admin, voiceLooks=True); w = get(u1).json()["wave"]
    assert len(w) == 34 and w[0] < w[-3] and get(riya).json()["wave"] == w and get(who(client, "u3")).status_code == 404      # not in the chat
    t = client.post("/conv/cv_u1/messages", headers=riya, json={"kind": "text", "text": "hi"}).json()["id"]
    assert client.get(f"/messages/{t}/wave", headers=riya).status_code == 404


def test_vanishing_chat(client, admin, riya):
    fresh("cv_u1"); u1 = who(client, "u1"); put = lambda h, cid="cv_u1", **b: client.put(f"/conv/{cid}/vanish", headers=h, json=b)
    say = lambda h, t: client.post("/conv/cv_u1/messages", headers=h, json={"kind": "text", "text": t}).json()["id"]
    texts = lambda h: [m["id"] for m in client.get("/conv/cv_u1/messages", headers=h).json()]
    conv = lambda h: next(c for c in client.get("/conv", headers=h).json() if c["id"] == "cv_u1")
    before = say(riya, "stays"); assert put(riya, sec=5).status_code == 404 and put(riya, sec=0).status_code == 200      # OFF: only turning off works
    set_features(client, admin, vanishLook=True)
    assert put(riya, sec=1).status_code == 400 and put(riya, sec=16).status_code == 422 and put(riya, sec=5, how="Fire").status_code == 422
    assert put(riya, "cv_weekend", sec=5).status_code == 409 and put(who(client, "u3"), sec=5).status_code == 404      # a group; a stranger
    assert put(riya, sec=5, how="Melt").json() == {"vanish": {"sec": 5, "how": "Melt", "mine": True}}
    assert conv(u1)["vanish"] == {"sec": 5, "how": "Melt", "mine": False}
    a, b = say(riya, "one"), say(riya, "two"); assert client.post(f"/messages/{a}/vanish", headers=u1).status_code == 409      # not read yet
    with client.websocket_connect(f"/ws?token={tok(riya)}") as ws:
        recv_until(ws, "hello"); assert client.post("/conv/cv_u1/read", headers=u1, json={"upTo": b}).status_code == 200
        e = recv_until(ws, "conv.vanish", 30); assert set(e["goes"]) == {a, b} and e["how"] == "Melt" and 4000 < e["goes"][a] - e["now"] <= 5000
    with SessionLocal() as db: first = db.get(M.ChatMsg, a).expires_at; assert db.get(M.ChatMsg, before).expires_at is None
    client.post("/conv/cv_u1/read", headers=u1, json={"upTo": b})
    with SessionLocal() as db: assert db.get(M.ChatMsg, a).expires_at == first      # reading again doesn't make it longer
    assert client.post(f"/messages/{a}/vanish", headers=u1).status_code == 200 and a not in texts(riya) and b in texts(riya) and before in texts(u1)
    assert client.post(f"/messages/{before}/vanish", headers=riya).status_code == 409
    set_features(client, admin, vanishLook=False); assert put(u1, sec=0).json() == {"vanish": None} and "vanish" not in conv(riya)
    c = say(riya, "three"); client.post("/conv/cv_u1/read", headers=u1, json={"upTo": c})
    with SessionLocal() as db: assert db.get(M.ChatMsg, c).expires_at is None
    m = lambda **k: M.ChatMsg(text=k.pop("text", ""), attachment=k or None)
    assert EC.stay(m(), 4) == 4000 and EC.stay(m(durationSec=12), 4) == 16000 and EC.stay(m(text="x" * 400), 4) == 24000 and EC.stay(m(durationSec=9999), 4) == 604000


def test_four_of():
    e = lambda *at: [0 if i in at else None for i in range(42)]
    assert four_of(e(35, 36, 37, 38)) and four_of(e(6, 13, 20, 27)) and four_of(e(35, 29, 23, 17)) and four_of(e(14, 22, 30, 38)) and not four_of(e(4, 5, 6, 7)) and not four_of(e())


def test_four_in_a_row(client, admin, riya, monkeypatch):
    from app import config; from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "chatGames", True)
    start = lambda: client.post("/conv/cv_u1/games", headers=riya, json={"game": "four"})
    assert start().status_code == 403      # OFF
    set_features(client, admin, fourInRow=True); u1 = who(client, "u1"); g = start().json(); gid = g["id"]; assert g["state"]["cells"] == [None] * 42 and g["minPlayers"] == 2
    mv = lambda h, v, x: client.post(f"/games/{gid}/move", headers=h, json={"version": v, "move": x}); assert mv(riya, 0, 3).status_code == 409      # nobody else yet
    v = client.post(f"/games/{gid}/join", headers=u1).json()["version"]; assert mv(u1, v, 3).status_code == 409 and mv(riya, v, 7).status_code == 400 and mv(riya, v, "a").status_code in (400, 422)
    for k in range(6): r = mv((riya, u1)[k % 2], v, 0); assert r.status_code == 200, r.text; v = r.json()["version"]
    assert mv(riya, v, 0).status_code == 409      # full
    for h, x in ((riya, 2), (u1, 6), (riya, 3), (u1, 6), (riya, 4), (u1, 6)): r = mv(h, v, x); assert r.status_code == 200, r.text; v = r.json()["version"]
    r = mv(riya, v, 5).json(); assert r["status"] == "done" and r["state"]["winner"] == "usr_riya" and r["state"]["line"] == [37, 38, 39, 40]
    from app.game_history import OWN; assert "four" in OWN
    h = client.get("/me/games/history", headers=riya)
    if h.status_code == 200: assert "Four in a row" in h.text


def days_of(cid, ago, a="usr_riya", b="u1"):
    noon = datetime.now(timezone.utc).replace(hour=0, minute=0, second=1, microsecond=0)
    with SessionLocal() as db:
        for k in ago:
            t = int((noon - timedelta(days=k)).timestamp() * 1000); db.add_all([M.ChatMsg(conv_id=cid, sender=x, kind="text", text="hey", at=t) for x in (a, b)])
        db.commit()


def test_flame_freeze(client, admin, riya):
    fresh("cv_u1"); days_of("cv_u1", (2, 3, 4)); u1 = who(client, "u1")
    see = lambda h: client.get("/addons/b14/convs/cv_u1/streak?tz=0", headers=h).json(); ice = lambda h: client.post("/conv/cv_u1/flame/freeze?tz=0", headers=h)
    s = see(riya); assert s["current"] == 0 and "freeze" not in s and "endsAt" not in s and ice(riya).status_code == 404      # OFF
    set_features(client, admin, flamePage=True); s = see(riya); yday = (datetime.now(timezone.utc) - timedelta(days=1)).date().isoformat()
    assert s["current"] == 0 and s["freeze"] == {"day": yday, "keeps": 3, "left": 2, "most": 2} and 0 < s["endsAt"] - M.now_ms() <= DAY
    r = ice(u1); assert r.status_code == 200 and r.json()["current"] == 3 and r.json()["frozen"] and r.json()["freeze"]["left"] == 1 and r.json()["freeze"]["day"] is None
    s = see(riya); assert s["current"] == 3 and s["freeze"]["left"] == 2 and next(d for d in s["days"] if d["day"] == yday)["state"] == "frozen"      # their pass, not mine
    assert ice(riya).status_code == 409; days_of("cv_u1", (0,)); s = see(riya); assert s["current"] == 4 and s["best"] >= 4 and not s["frozen"]
    client.put("/admin/config/base", headers=admin, json={**(client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}), "defaults": {"social": {"flamePasses": 0}}})
    fresh("cv_u1"); days_of("cv_u1", (2, 3)); assert ice(riya).status_code == 429 and see(riya)["current"] == 0
    with SessionLocal() as db: x = db.get(M.User, "u1"); x.profile = {**(x.profile or {}), "birthDate": "2012-01-01", "teen": True}; db.commit()
    assert "endsAt" not in see(u1) and "endsAt" in see(riya)      # nobody under 18 is hurried
    assert client.post("/conv/cv_weekend/flame/freeze", headers=riya).status_code == 400


def test_living_theme(client, admin, riya):
    put = lambda v: client.patch("/conv/cv_u1", headers=riya, json={"wallpaper": v}); base = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}
    assert put("sky:Hills").status_code >= 400      # OFF
    set_features(client, admin, skyTheme=True); r = put("sky:Hills"); assert r.status_code == 200, r.text; assert put("sky:Moon").status_code >= 400
    assert next(c for c in client.get("/conv", headers=riya).json() if c["id"] == "cv_u1")["wallpaper"] == "sky:Hills" and "wallpaper" not in {k: v for k, v in next(c for c in client.get("/conv", headers=who(client, "u1")).json() if c["id"] == "cv_u1").items() if v}
