"""Creator Passport: OFF by default, nothing private, no link for a profile others can't open, and a PDF that also draws Indian scripts."""
from app import models as M
from app.db import SessionLocal


def test_passport(client, admin, riya):
    get = lambda v="glow": client.get(f"/me/profile-card?variant={v}", headers=riya)  # noqa: E731
    assert get().status_code == 404 and client.get("/me/profile-card.pdf", headers=riya).status_code == 404
    assert client.put("/admin/config/base", headers=admin, json={"features": {"creatorPassport": True}}).status_code == 200
    with SessionLocal() as db: db.get(M.User, "usr_riya").name = "ரியா Riya <b>"; db.commit()
    g, h, c = (get(v).json() for v in ("glow", "hush", "combined"))
    assert "glow" in g and "chatBio" not in g and "chatBio" in h and "glow" not in h and "bio" in c and "chatBio" in c and "identity document" in g["note"]
    assert h["bio"] == "" and not {"phone", "email", "lat", "lng", "place", "verified"} & (set(g) | set(h) | set(c)) and "seals" not in g      # a confirmed sign-up is no seal
    for v in ("glow", "hush", "combined"):
        r = client.get(f"/me/profile-card.pdf?variant={v}", headers=riya); assert r.status_code == 200 and r.content[:4] == b"%PDF" and r.headers["cache-control"] == "private, no-store"
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "hidden": True}; db.commit()
    assert get().json()["link"] is None and client.get("/me/profile-card.pdf", headers=riya).status_code == 200
    assert get("id").status_code == 422
    client.put("/admin/config/base", headers=admin, json={"features": {"creatorPassport": False}})


def test_pdf_with_a_link():
    from app.passport import NOTE, pdf
    assert pdf({"variant": "glow", "title": "x", "name": "नमस्ते", "handle": "@a", "note": NOTE, "bio": "b" * 160, "link": "https://example.test/@a", "glow": {"followers": 1234567, "following": 1, "posts": 2}})[:4] == b"%PDF"
