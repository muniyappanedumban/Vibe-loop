"""Film songs: nothing without a licence paper, two dates and a second person; state and platform limits; off by itself on the end date."""
from app import config, models as M
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_rights import CC0, _sound, staff

DAY = 86_400_000
def body(**k): now = M.now_ms(); return {"company": "Example Music", "paper": "Contract 12/2026", "startsAt": now - DAY, "expiresAt": now + 30 * DAY, "soundIds": ["snd_film1"], "mayTrim": True, "reason": "first licence", **k}
def seen(client, h, **hd): return "snd_film1" in [s["id"] for s in client.get("/sounds", headers={**h, **hd}).json()["items"]]
def on(m): m.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); m.setitem(BASE["features"], "filmSongs", True); cache.clear()
def state(uid, st):
    db = SessionLocal(); db.get(M.User, uid).state = st; db.commit(); db.close()

def test_a_licence_is_needed_and_two_people(client, admin, riya, monkeypatch):
    assert BASE["features"]["filmSongs"] is False
    _sound("snd_film1"); rev = staff(client, "u5", "rights_reviewer"); P = "/admin/film-songs"
    assert client.get(P, headers=riya).status_code == 403
    for bad in ({"paper": ""}, {"company": ""}): assert client.post(P + "/batches", headers=admin, json=body(**bad)).status_code == 422
    assert client.post(P + "/batches", headers=admin, json=body(expiresAt=M.now_ms() - 1)).status_code == 400
    assert client.post(P + "/batches", headers=admin, json={k: v for k, v in body().items() if k != "expiresAt"}).status_code == 422
    b = client.post(P + "/batches", headers=admin, json=body()).json(); assert b["state"] == "waiting" and [s["id"] for s in b["songs"]] == ["snd_film1"]
    assert client.post(P + "/batches", headers=admin, json=body()).status_code == 409
    assert client.post(f"{P}/batches/{b['id']}/approve", headers=admin, json={"reason": "mine is fine"}).status_code == 403
    on(monkeypatch); assert not seen(client, riya)
    assert client.post(f"{P}/batches/{b['id']}/approve", headers=rev, json={"reason": "paper checked"}).json()["state"] == "live"
    assert seen(client, riya)
    monkeypatch.setitem(BASE["features"], "filmSongs", False); cache.clear(); assert not seen(client, riya)      # the switch
    assert client.get("/sounds/snd_film1", headers=riya).status_code == 404
    monkeypatch.setitem(BASE["features"], "filmSongs", True); cache.clear()
    assert client.post(f"{P}/batches/{b['id']}/stop", headers=rev, json={"reason": "company asked"}).json()["state"] == "stopped"; assert not seen(client, riya)
    a = client.post("/admin/rights/assets", json={**CC0, "refId": "snd_film1"}, headers=admin).json(); client.post(f"/admin/rights/assets/{a['id']}/approve", headers=rev)
    assert not seen(client, riya)      # another record never opens a film song

def test_it_ends_by_itself_and_keeps_to_states_and_platforms(client, admin, riya, monkeypatch):
    on(monkeypatch); _sound("snd_film1"); rev = staff(client, "u5", "rights_reviewer"); P = "/admin/film-songs/batches"
    b = client.post(P, headers=admin, json=body(states=["tn"], platforms=["android"])).json(); client.post(f"{P}/{b['id']}/approve", headers=rev, json={"reason": "paper checked"})
    app = {"X-Platform": "android"}
    state("usr_riya", "TN"); assert seen(client, riya, **app); assert not seen(client, riya, **{"X-Platform": "web"}); assert not seen(client, riya)
    state("usr_riya", "KL"); assert not seen(client, riya, **app)
    state("usr_riya", ""); assert not seen(client, riya, **app)
    state("usr_riya", "TN"); real = M.now_ms; monkeypatch.setattr(M, "now_ms", lambda: real() + 31 * DAY)
    from app import film_songs as FS
    from app.feature_registry import CLIENT
    tok = CLIENT.set({"platform": "android"}); db = SessionLocal()
    try: assert FS.allowed(db, db.get(M.User, "usr_riya")) == set() and FS.blocked(db, None) == {"snd_film1"}
    finally: db.close(); CLIENT.reset(tok)
