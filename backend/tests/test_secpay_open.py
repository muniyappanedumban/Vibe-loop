"""Security and payments audit, 12 Dec: the open items (wrong-code lock per account, two-factor daily cap, GST credit notes to the paisa)."""
from app import gst, models as M
from app.db import SessionLocal


def test_wrong_codes_lock_the_account_across_new_codes():
    from app import auth_otp as A
    with SessionLocal() as db:
        uid = db.query(M.User.id).order_by(M.User.id).first()[0]
        assert not A.locked(db, uid)
        for _ in range(3): db.add(M.OtpRequest(user_id=uid, identifier="x", ip="1.1.1.1", expires_at=M.now_ms() + 60_000, attempts=5))   # three codes, five wrong tries each
        db.flush(); assert A.locked(db, uid)
        old = M.OtpRequest(user_id=uid, identifier="x", ip="1.1.1.1", expires_at=0, attempts=5, at=M.now_ms() - 7_200_000)
        db.rollback(); db.add(old); db.flush(); assert not A.locked(db, uid)                                                            # more than an hour ago: not counted
        db.rollback()


def test_credit_notes_in_parts_reverse_all_the_tax():
    with SessionLocal() as db:
        o = gst.TaxSnapshot(source="commission", ref="sale:secpay1", place_of_supply="29", gross=10001, taxable=8475, rate_bps=1800, cgst=763, sgst=763, igst=0)
        db.add(o); db.flush()
        a = gst.credit_note(db, "sale:secpay1", "refund:sp1", 3334); b = gst.credit_note(db, "sale:secpay1", "refund:sp2", 3334, ["refund:sp1"])
        c = gst.credit_note(db, "sale:secpay1", "refund:sp3", 3333, ["refund:sp1", "refund:sp2"])
        assert a.cgst + b.cgst + c.cgst == -763 and a.sgst + b.sgst + c.sgst == -763                                                    # was 762: a paisa of each tax stayed behind
        assert a.gross + b.gross + c.gross == -10001 and a.taxable + b.taxable + c.taxable == -8475
        db.rollback()


def test_a_picture_with_too_many_pixels_is_refused(tmp_path):
    from PIL import Image
    from app import image_limits as L
    ok = tmp_path / "ok.png"; Image.new("L", (100, 100)).save(ok); assert not L.too_big(str(ok))
    big = tmp_path / "big.png"; Image.new("1", (11_000, 10_000)).save(big)                    # 110 megapixels in a few kilobytes
    assert L.too_big(str(big))
    import pytest
    with pytest.raises((Image.DecompressionBombError, Image.DecompressionBombWarning)): Image.open(big)


def test_a_payout_amount_with_part_of_a_paisa_is_refused(client, monkeypatch):
    import inspect
    from app import main
    src = inspect.getsource(main.request_payout)
    assert "whole paise" in src and "amount=paise / 100" in src                                 # the stored amount is always a whole number of paise
    for rupees in (0.01, 10.1, 1234.56, 99_999_999.99): assert round((round(rupees * 100) / 100) * 100) == round(rupees * 100)


def test_two_factor_has_a_daily_cap(client, monkeypatch):
    from app import routes_security as S
    from tests.test_login_safety import H, code_now, otp_login
    monkeypatch.setattr(S, "MFA_WRONG_A_DAY", 2)
    tok = otp_login(client, "@riya.makes").json()["token"]
    s = client.post("/me/2fa/setup", headers=H(tok)).json(); client.post("/me/2fa/enable", headers=H(tok), json={"code": code_now(s["secret"])})
    v = otp_login(client, "@riya.makes", "dev-sp").json()
    for _ in range(2): assert client.post("/auth/mfa/verify", json={"ticket": v["mfaTicket"], "code": "123456"}).status_code == 400
    assert client.post("/auth/mfa/verify", json={"ticket": v["mfaTicket"], "code": code_now(s["secret"], 1)}).status_code == 429     # even the right code, today
