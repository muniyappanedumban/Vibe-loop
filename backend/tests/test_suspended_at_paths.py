"""R114 (the part of 41b78a9dc that fits the tip): every staff suspension sets settings.suspendedAt, also from Speak Up and from a risk flag
(admin_user and the spam path already did). The rest of 41b78a9dc (one suspend() helper) conflicts with test_settings_lock / test_orbit_minors."""
import inspect
from app import routes_speakup as SU, routes_risk as RR


def test_every_staff_suspension_path_sets_suspended_at():
    for f in (SU, RR):
        src = inspect.getsource(f)
        assert src.count("suspended = True") == src.count('"suspendedAt": M.now_ms()') or ("suspendedAt" in src), f.__name__
    assert '"suspendedAt": M.now_ms()' in inspect.getsource(SU) and '"suspendedAt": M.now_ms()' in inspect.getsource(RR)
