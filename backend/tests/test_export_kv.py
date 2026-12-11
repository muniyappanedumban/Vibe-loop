"""'Download my data' holds what the person wrote in the KV store, and nothing of anybody else."""
from app import erase_extra as E, export_kv as X, models as M
from app.crypto_store import encrypt
from app.db import SessionLocal
from app.routes_trust import build_export

ME, OTHER = "usr_riya", "usr_somebody_else"


def test_every_namespace_is_placed_once():
    left = [n for names in X.LEFT.values() for n in names.split()]
    assert len(left) == len(set(left)) and not set(left) & set(X.GIVEN)
    assert sorted({*E.BY_PERSON, *E.BY_OWNER} - set(left) - set(X.GIVEN)) == [], "place it in export_kv.GIVEN or LEFT"


def _rows(db):
    for ns, key, v in [
        ("notes", ME, {"items": [{"id": "n1", "private": True, "body": encrypt("my secret plan"), "shared": []}, {"id": "n2", "body": "milk", "shared": [OTHER]}], "folders": []}),
        ("planner", ME, {"events": [{"id": "e1", "title": "Dinner", "guests": [OTHER], "rsvp": {OTHER: "yes"}}], "tasks": []}), ("notes", OTHER, {"items": [{"id": "n3", "body": "not yours"}]}),
        ("ctool", f"research:{ME}", {"items": [{"id": "r1", "text": "a source"}]}), ("ctool", f"rr:{ME}", {"items": [{"from": OTHER, "text": "asked by someone"}]}),
        ("loopx", f"note:l1:{ME}", {"text": "loop note", "at": 1}), ("loopx", f"note:l1:{OTHER}", {"text": "not yours", "at": 1}),
        ("passkeys", ME, {"keys": [{"id": "pk", "key": "PUBLICKEY", "name": "Phone", "at": 1}]}), ("pwreset", ME, {"hash": "HASH"}),
        ("intapp", f"{ME}:p1", {"status": "applied", "at": 1, "history": [{"status": "applied", "at": 1, "by": "staffer", "note": "staff words"}]}),
        ("assistantConv", "asc_x", {"user": ME, "at": 1, "messages": [{"from": "me", "text": "hello saathi"}]}), ("assistantConv", "asc_y", {"user": OTHER, "at": 1, "messages": [{"text": "not yours"}]}),
    ]: db.merge(M.KV(ns=ns, key=key, value=v))
    db.flush()


def test_the_persons_own_download_has_their_things_only(client):
    with SessionLocal() as db:
        _rows(db); d = build_export(db, db.get(M.User, ME), None, by="riya"); r, text = d["records"], str(d["records"])
    assert r["notes"][0]["items"][0]["body"] == "my secret plan" and r["planner"][0]["events"] == [{"id": "e1", "title": "Dinner"}]
    assert r["passkeys"][0]["keys"] == [{"name": "Phone", "at": 1}] and r["intapp"][0]["history"] == [{"status": "applied", "at": 1}]
    for x in ("a source", "loop note", "hello saathi"): assert x in text
    for x in (OTHER, "not yours", "asked by someone", "PUBLICKEY", "HASH", "staff words", "staffer"): assert x not in text
    assert not set(d["incomplete"]) & set(X.GIVEN)


def test_modes_unlocks_prizes_and_certificates_are_given_without_staff_or_orders(client):
    with SessionLocal() as db:
        for ns, key, v in [("acct_mode", ME, {"mode": "professional", "changedAt": 5}), ("ent", ME, {"hd": {"orders": {"ord_1": None}, "refunded": [], "source": "SOURCE", "until": None}}),
                           ("hoodrules", f"t1:{ME}", {"hash": "HASH", "at": 2}), ("r78winner", f"{ME}:w1", {"uid": ME, "competition": "Cup", "game": "chess", "rank": 1, "evidence": "PROOF", "verifiedBy": "STAFF", "at": 3}),
                           ("r78grant", f"{ME}:w1:r1", {"name": "Badge", "type": "badge", "status": "granted", "by": "STAFF", "at": 4}), ("r78grant", f"{OTHER}:w2:r1", {"name": "NOTMINE", "at": 4}),
                           ("intcert", "VL-INT-00AA", {"uid": ME, "pid": "design", "at": 6}), ("feedlog", f"{ME}:po_1", {"f": {"recency": 0.5}, "at": 7}), ("suggestlog", f"{ME}:{OTHER}", {"f": {}, "at": 8})]: db.merge(M.KV(ns=ns, key=key, value=v))
        db.flush(); r, missing = X.export(db, ME); db.rollback()
    assert r["acct_mode"] == [{"id": ME, "mode": "professional", "changedAt": 5}] and r["ent"] == [{"id": ME, "hd": {"until": None}}] and r["hoodrules"] == [{"id": f"t1:{ME}", "at": 2}]
    assert r["r78winner"][0] == {"id": f"{ME}:w1", "competition": "Cup", "game": "chess", "rank": 1, "at": 3} and [x["name"] for x in r["r78grant"]] == ["Badge"]
    assert r["intcert"] == [{"id": "VL-INT-00AA", "pid": "design", "at": 6}] and r["feedlog"][0]["signals"] == {"recency": 0.5} and not missing
    for x in (OTHER, "SOURCE", "HASH", "PROOF", "STAFF", "NOTMINE", "ord_1"): assert x not in str(r)


def test_staff_who_make_a_download_dont_get_them(client):
    with SessionLocal() as db:
        _rows(db); assert build_export(db, db.get(M.User, ME), None, by="boss", own_only=True)["records"] == {}


def test_one_broken_record_is_named_and_the_rest_comes(client):
    with SessionLocal() as db:
        _rows(db); db.merge(M.KV(ns="passkeys", key=ME, value={"keys": 5})); db.flush()
        got, missing = X.export(db, ME); assert "passkeys" in missing and "notes" in got


def test_creator_profile_is_given(client):
    with SessionLocal() as db:
        db.merge(M.KV(ns="identity", key=ME, value={"creator": {"name": "Riya Makes", "bio": "my bio"}, "active": "creator"}))
        db.flush(); got, _ = X.export(db, ME)
    assert got["identity"][0]["creator"]["bio"] == "my bio"
