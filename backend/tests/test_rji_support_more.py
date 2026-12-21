"""RAJI help: misspelt words are fixed against the help pages' own words (features.helpSpelling, OFF)."""


def test_help_spelling_fixes_misspelt_words(client):
    from app.db import SessionLocal
    from app import models as M
    from app.config_resolver import BASE
    from app.rji_support import spelled
    pages = [{"title": "Change your password", "body": "Open Settings, then Password."}]
    with SessionLocal() as db:
        u = db.get(M.User, "u5")
        assert spelled(db, u, "chnage pasword", pages) is None          # OFF by default
        BASE["features"]["helpSpelling"] = True; db.info.clear(); __import__("app.cache", fromlist=["x"]).cache.clear()      # the switch is read once per session
        try:
            assert spelled(db, u, "chnage pasword", pages) == "change password"
            assert spelled(db, u, "change password", pages) is None    # nothing to fix
        finally:
            BASE["features"]["helpSpelling"] = False
