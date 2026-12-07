"""Glow limits that an admin can set (defaults equal the values the app had before, so nothing changes until the admin edits them).
Read through user_app.setting, so the admin's layers apply per person. Names are the keys under BASE["limits"] (config_resolver).
glowDiscoveryDays 14 | glowLookDays 30 | glowChainMax 50 | circleMax 150 | searchHistoryMax 30 | searchHistoryKeepDays 90
The app reads the same values from app-config "limits" (merged from BASE)."""
DEFAULTS = {"glowDiscoveryDays": 14, "glowLookDays": 30, "glowChainMax": 50, "circleMax": 150, "searchHistoryMax": 30, "searchHistoryKeepDays": 90}


def lim(db, u, key: str) -> int:
    from .user_app import setting
    try:
        v = setting(db, f"limits.{key}", user=u)
        return int(v) if v not in (None, "", 0) else DEFAULTS[key]
    except Exception:
        return DEFAULTS[key]
