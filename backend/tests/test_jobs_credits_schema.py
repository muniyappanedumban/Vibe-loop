"""R90 (vibeloop8): job_posts / job_applications / credit_entries. No database needed.
Owner rule (vibeloop1): credits are earned or granted only; nothing that buys, pays, pays out or refunds may touch credit_entries."""
import pathlib, re
from app import models as M, export_tables as X

APP = pathlib.Path(M.__file__).parent
MONEY = re.compile(r"(pay|payout|purchase|checkout|refund|invoice|ledger|journal|razorpay|stripe|wallet_topup|billing)", re.I)


def test_no_money_path_touches_credits():
    """No money module names CreditEntry/credit_entries, and the credits module imports no money module."""
    bad = [p.name for p in APP.rglob("*.py") if MONEY.search(p.stem) and re.search(r"CreditEntry|credit_entries", p.read_text())]
    assert bad == []
    for p in APP.rglob("credits*.py"):
        src = p.read_text()
        assert not re.search(r"^\s*(from|import)\s+\S*(ledger|journal|payments?|payouts?|refunds?|billing|razorpay)\b", src, re.M), p.name


def test_tables_are_placed_for_export_and_erasure():
    from app.routes_trust import _user_fk_columns
    fks = set(_user_fk_columns())
    assert {("job_posts", "owner_id"), ("job_applications", "applicant_id"), ("credit_entries", "user_id")} <= fks   # erased by the FK sweep
    for t in ("job_posts", "job_applications", "credit_entries"):
        assert X.unplaced(M.Base.metadata.tables[t]) == [], t
    assert "contact_enc" not in X.OWN["job_applications"]       # encrypted contact never leaves in an export


def test_job_application_cascades_with_its_post():
    fk = next(iter(M.JobApplication.__table__.c.job_id.foreign_keys))
    assert fk.ondelete == "CASCADE"


def test_credits_are_non_monetary_and_only_the_gated_module_writes_them():
    """R78/R90: credits are points, not money (no amount in rupees, no currency, no conversion), OFF until the admin switch.
    Only app/credits.py may name CreditEntry, and it must refuse every write while features["credits"] is OFF (asked through need_credits)."""
    cols = set(M.CreditEntry.__table__.c.keys())
    assert not cols & {"amount", "amount_paise", "currency", "inr", "price", "rate", "payout_id", "order_id"}
    users = sorted(p.relative_to(APP).as_posix() for p in APP.rglob("*.py") if re.search(r"\bCreditEntry\b|\bcredit_entries\b", p.read_text()))   # word boundaries: develop's separate paid ledger (service_credits.py: ServiceCreditEntry on service_credit_entries) is not these points
    assert set(users) <= {"models.py", "export_tables.py", "credits.py"}, users
    c = APP / "credits.py"
    if c.exists():
        src = c.read_text()
        assert "def need_credits" in src
        writes = [b for b in re.split(r"\n(?=def |@router)", src) if "CreditEntry(" in b]
        assert writes and all("need_credits(" in b for b in writes)


def test_nobody_spends_credits_yet():
    """vibeloop5: spend() has no caller. A use that lowers a price would make credits money (R67), so any new caller is a decision, not a drive-by."""
    callers = sorted(p.relative_to(APP).as_posix() for p in APP.rglob("*.py") if p.name not in ("credits.py", "service_credits.py") and re.search(r"credits\.spend|from \.?credits import[^\n]*\bspend\b|from app\.credits import[^\n]*\bspend\b", p.read_text()))
    assert callers == []   # service_credits.py: develop's separate prepaid service ledger (HGV2-22) with its own spend(), not these points
