"""§15 Creator Passport: switch, variants, real verified tick only, no private data, never an ID card, PDF/PNG export."""
from app.db import SessionLocal
from app import models as M, passport as PP


def _switch(client, admin, on):
    assert client.put("/admin/config/base", json={"features": {"creatorPassport": on}}, headers=admin).status_code in (200, 201)


def test_passport(client, admin, riya):
    assert client.get("/me/passport", headers=riya).status_code == 403
    _switch(client, admin, True)
    try:
        db = SessionLocal(); u = db.get(M.User, "usr_riya"); u.verified = False; db.commit(); db.close()
        g = client.get("/me/passport?variant=glow", headers=riya).json()
        assert g["verified"] is False and "glow" in g and "hush" not in g and "identity document" in g["disclaimer"]
        assert not {"phone", "email", "lat", "lng", "location"} & set(g)
        c = client.get("/me/passport?variant=combined", headers=riya).json(); assert "glow" in c and "hush" in c
        h = client.get("/me/passport?variant=hush", headers=riya).json(); assert "glow" not in h
        db = SessionLocal(); u = db.get(M.User, "usr_riya"); u.verified = True; db.commit(); db.close()
        assert client.get("/me/passport", headers=riya).json()["verified"] is True
        pdf = client.get("/me/passport.pdf?variant=combined", headers=riya)
        assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF" and pdf.headers["cache-control"] == "private, no-store"
        png = client.get("/me/passport.png", headers=riya)
        assert png.status_code in (200, 503) and (png.status_code == 503 or png.content[:4] == b"\x89PNG")
        assert client.get("/me/passport?variant=id", headers=riya).status_code == 422
    finally:
        _switch(client, admin, False)
        db = SessionLocal(); u = db.get(M.User, "usr_riya"); u.verified = False; db.commit(); db.close()


def test_never_looks_like_an_id():
    src = open(PP.__file__).read().split('router = APIRouter()')[1]
    for bad in ("Aadhaar", "ID No", "Card No", "Government", "Official ID"):
        assert bad not in src
