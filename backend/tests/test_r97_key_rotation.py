"""R97: master-key rotation. With the old key as MASTER_KEY_PREVIOUS, old values still decrypt; the owner's re-encrypt job moves every
stored value (columns and values inside JSON) to the new key, after which the old key can be removed."""
from cryptography.fernet import Fernet
from app import crypto_store as C, models as M
from app.db import SessionLocal


def test_rotation_keeps_old_values_readable_and_reencrypts(client, admin, riya, monkeypatch):
    old, new = Fernet.generate_key().decode(), Fernet.generate_key().decode()
    monkeypatch.setenv("MASTER_KEY", old); monkeypatch.delenv("MASTER_KEY_PREVIOUS", raising=False); C.reset()
    a, b = C.encrypt("PAN ABCDE1234F"), C.encrypt("bank 1234567890")
    with SessionLocal() as db:
        db.merge(M.KV(ns="r97test", key="k1", value={"x": a, "deep": [{"y": b}], "plain": "hello"})); db.commit()
    monkeypatch.setenv("MASTER_KEY", new); C.reset()
    assert C.decrypt(a) is None                                                   # without the old key it can't be read
    monkeypatch.setenv("MASTER_KEY_PREVIOUS", old); C.reset()
    assert C.decrypt(a) == "PAN ABCDE1234F"                                        # during rotation: still readable
    assert client.post("/admin/security/reencrypt?wait=true", headers=riya).status_code == 403
    r = client.post("/admin/security/reencrypt?wait=true", headers=admin).json()
    assert r["rotated"] >= 2          # values written under some other key (the test seed) are counted as unreadable and left untouched, never destroyed
    monkeypatch.delenv("MASTER_KEY_PREVIOUS"); C.reset()                           # old key removed
    with SessionLocal() as db:
        v = db.get(M.KV, ("r97test", "k1")).value
    assert C.decrypt(v["x"]) == "PAN ABCDE1234F" and C.decrypt(v["deep"][0]["y"]) == "bank 1234567890" and v["plain"] == "hello"
    assert client.post("/admin/security/reencrypt?wait=true", headers=admin).json()["rotated"] >= 0   # idempotent, nothing breaks
    C.reset()


def test_money_tables_are_never_rewritten():
    from app.key_rotation import SKIP
    assert {"journal_entries", "journal_lines", "ledger_entries"} <= SKIP


def test_progress_is_owner_only(client, admin, riya):
    assert client.get("/admin/security/reencrypt", headers=riya).status_code == 403
    assert "state" in client.get("/admin/security/reencrypt", headers=admin).json()


def test_progress_is_shared_and_a_dead_run_can_be_started_again(client, admin, monkeypatch):
    import app.key_rotation as K
    ran = []; monkeypatch.setattr(K, "_run", lambda who: ran.append(who) or {"state": "done"})
    K._save({"state": "running", "rotated": 7})                                   # as another server process would
    assert client.get("/admin/security/reencrypt", headers=admin).json()["rotated"] == 7
    assert client.post("/admin/security/reencrypt?wait=true", headers=admin).json()["running"] is True and not ran
    with SessionLocal() as db: db.get(M.KV, K.STATE).value = {"state": "running", "at": M.now_ms() - K.STALE_MS - 1}; db.commit()
    assert client.get("/admin/security/reencrypt", headers=admin).json()["state"] == "stopped"
    assert client.post("/admin/security/reencrypt?wait=true", headers=admin).json()["state"] == "done" and len(ran) == 1
    with SessionLocal() as db: db.delete(db.get(M.KV, K.STATE)); db.commit()
