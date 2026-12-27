"""The free picture and film models of the engines package are in the admin's catalog with their licence and what they wait for; none is installed or fetched."""
from app import rji_models
from app.db import SessionLocal


def test_gpu_only_models_are_listed_honestly(client):
    with SessionLocal() as db: rows = {r["id"]: r for r in rji_models.others(db)}
    for k in ("isnet-cutout", "real-esrgan", "flux2-klein-4b", "z-image-turbo", "wan2.2-ti2v-5b", "ltx-2"):
        r = rows[k]; assert r["ready"] is False and "graphics card" in r["waits"] and "yes from the owner" in r["waits"] and r["licence"] and r["source"]
    assert "ask first" in rows["ltx-2"]["licence"] and "flux2-klein-9b" not in rows      # the 9B is not for business use and is never listed
    assert len(rows) == len(rji_models.others(SessionLocal()))      # no id twice
