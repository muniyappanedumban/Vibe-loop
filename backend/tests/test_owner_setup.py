"""Owner #18-23: a live, read-only checklist of what only the owner can enter. It never shows a value."""
import json
from app.db import SessionLocal
from app import models as M


def test_lists_every_item_and_leaks_nothing(client, admin):
    r = client.get("/admin/owner-setup", headers=admin); assert r.status_code == 200
    d = r.json(); keys = [x["key"] for x in d["items"]]
    assert keys == ["paymentKeys", "gstin", "grievance", "sms", "smsCap", "adminIps", "ai", "play", "firebaseKey"]
    assert all(set(x) == {"key", "title", "done", "where", "outside", "note"} and isinstance(x["done"], bool) for x in d["items"])
    assert d["total"] == 7 and 0 <= d["done"] <= 7
    by = {x["key"]: x for x in d["items"]}
    assert by["play"]["done"] is False and by["firebaseKey"]["done"] is False       # the server can't see these: never claimed done
    assert by["paymentKeys"]["done"] is False                                       # no live keys in a test database


def test_it_follows_what_is_entered_and_never_returns_it(client, admin):
    with SessionLocal() as db:
        r = db.get(M.KV, ("money", "gst")); old = dict(r.value) if r else None
        if r: r.value = {**r.value, "gstin": "33ABCDE1234F1Z5", "address": "12 Test Street, Chennai"}
        else: db.add(M.KV(ns="money", key="gst", value={"gstin": "33ABCDE1234F1Z5", "address": "12 Test Street, Chennai"}))
        db.commit()
    try:
        d = client.get("/admin/owner-setup", headers=admin).json(); g = next(x for x in d["items"] if x["key"] == "gstin")
        assert g["done"] is True and "33ABCDE1234F1Z5" not in json.dumps(d) and "Test Street" not in json.dumps(d)
    finally:
        with SessionLocal() as db:
            r = db.get(M.KV, ("money", "gst"))
            if old is None: db.delete(r)
            else: r.value = old
            db.commit()


def test_people_cannot_open_it(client):
    assert client.get("/admin/owner-setup").status_code in (401, 403)
