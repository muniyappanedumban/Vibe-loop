"""Keys of the backups: the owner's dated word, never a key (backupKeyCheck, OFF)."""
import json
from app import models as M, second_copy as C
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_admin_roles import as_role
U = "/admin/vitals/backup-keys"

def test_off_then_only_the_owner_and_never_a_key(client, admin, riya, monkeypatch):
    assert client.get(U, headers=admin).status_code == 404 and client.put(U, json={"key": "data", "kept": True}, headers=admin).status_code == 404
    monkeypatch.setitem(BASE["features"], "backupKeyCheck", True)
    assert client.get(U, headers=riya).status_code == 403
    d = client.get(U, headers=admin).json(); assert [x["key"] for x in d["items"]] == ["data", "server", "copy"]
    assert client.put(U, json={"key": "other", "kept": True}, headers=admin).status_code == 422
    r = client.put(U, json={"key": "data", "kept": True}, headers=admin); assert r.status_code == 200, r.text
    assert client.put(U, json={"key": "server", "kept": True}, headers=as_role(client, "ops_admin")).status_code == 403
    x = r.json()["items"][0]; assert x["at"] and x["by"] and x["due"] is False
    with SessionLocal() as db:
        k = db.get(M.KV, ("ops", "keysKept")); k.value = {"seen": {"data": {"at": M.now_ms() - 181 * 86_400_000, "by": "o"}}}; db.commit(); assert C.kept(db)["items"][0]["due"]
    assert client.put(U, json={"key": "data", "kept": False}, headers=admin).json()["items"][0]["at"] is None
    assert set(json.loads(client.get(U, headers=admin).text)) == {"items", "againDays"}
