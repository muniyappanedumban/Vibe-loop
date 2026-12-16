from app import routes_groups as RG


def test_rooms_max_is_an_admin_setting(monkeypatch):
    import app.user_app as UA
    monkeypatch.setattr(UA, "setting", lambda db, k, u=None: {"limits.groupRoomsMax": 3}.get(k))
    assert RG.rooms_max(None, None) == 3
    monkeypatch.setattr(UA, "setting", lambda db, k, u=None: None)
    assert RG.rooms_max(None, None) == 50
