"""ENT-02 / ENT-03."""


def test_staff_mfa_default_follows_env():
    from app import user_app
    import app.config as C
    assert user_app._IS_PROD is C.IS_PROD is False  # tests run ENV=dev → default off; ENV=prod → default on
    assert 'security.staffMfaRequired", "global", "Staff must use two-factor sign-in to open the admin console", "bool", _IS_PROD' in open(user_app.__file__).read()

def test_limiter_never_fails_open():
    from app.ratelimit import RedisBackend
    dead = RedisBackend("redis://localhost:1/0")
    allowed = [dead.hit("otp:+919999999999", 5, 900) is None for _ in range(8)]
    assert allowed == [True] * 5 + [False] * 3
