"""Several API hosts and several media servers (27 Dec, vibeloop14): a room lives on ONE media server, whichever host hands out the
token or closes the room. One server configured: nothing changes. The real two-host run is a deploy matter (deploy/production/docker-compose.yml)."""
from app import models as M, routes_live as L
from app.db import SessionLocal
from tests.test_group_call_rooms import FAKE

TWO = {**FAKE, "urls": "wss://a.test, wss://b.test"}


def _pin(room):
    with SessionLocal() as db: r = db.get(M.KV, (L.MEDIA_NS, room)); return (r.value or {}).get("url") if r else None


def test_one_server_is_handed_out_as_before_and_leaves_no_row(client):
    assert L.media_urls(FAKE) == ["wss://sfu.test"] and L.media_urls({**FAKE, "urls": ""}) == ["wss://sfu.test"] and L.media_urls({**FAKE, "urls": ["wss://x.test"]}) == ["wss://x.test"]
    with SessionLocal() as db: assert L.media_url(db, FAKE, "room_one") == "wss://sfu.test"; db.commit()
    assert _pin("room_one") is None


def test_a_room_stays_on_one_media_server_whichever_host_answers(client):
    with SessionLocal() as a, SessionLocal() as b:      # two API hosts
        first = L.media_url(a, TWO, "live_r1"); a.commit()
        assert first in ("wss://a.test", "wss://b.test") and L.media_url(b, TWO, "live_r1") == first and _pin("live_r1") == first
        swapped = {**FAKE, "urls": "wss://b.test, wss://a.test"}      # staff reorder the list: the running room doesn't move
        assert L.media_url(b, swapped, "live_r1") == first
        used = {L.media_url(a, TWO, f"live_x{i}") for i in range(40)}; a.commit()
        assert used == {"wss://a.test", "wss://b.test"}, "rooms spread over both servers"
        others = {**FAKE, "urls": "wss://c.test, wss://d.test"}      # the pinned server is gone from the list: pinned again, to a listed one
        again = L.media_url(a, others, "live_r1"); a.commit(); assert again in ("wss://c.test", "wss://d.test") and _pin("live_r1") == again
        assert L.media_url(a, {**FAKE, "urls": "wss://e.test"}, "live_r1") == "wss://e.test"      # one server again: handed out as is
        L.forget_media(a, "live_r1"); a.commit(); assert _pin("live_r1") is None


def test_a_close_from_any_host_goes_to_the_rooms_own_server_and_drops_the_pin(client, monkeypatch):
    from app import routes_integrations
    real = routes_integrations.get_config
    monkeypatch.setattr(routes_integrations, "get_config", lambda db, n: dict(TWO) if n == "livekit" else real(db, n))
    closed, kicked = [], []
    monkeypatch.setattr(L, "close_room", lambda cfg, room: closed.append((room, cfg["url"])) or True)      # the old two-argument form stays: cfg says which server
    monkeypatch.setattr(L, "remove_participant", lambda cfg, room, ident: kicked.append((room, ident, cfg["url"])) or True)
    with SessionLocal() as a: where = L.media_url(a, TWO, "live_r2"); a.commit()
    with SessionLocal() as b: L.drop_person(b, "live_r2", "u1"); assert kicked == [("live_r2", "u1", where)]
    with SessionLocal() as b: assert L._close(b, "live_r2") is True
    assert closed == [("live_r2", where)] and _pin("live_r2") is None
