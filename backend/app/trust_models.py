"""R123 Trust & Seals: tables (design .coord/R123_DESIGN_vibeloop8.md §2, §10, §11). Migration b2d4f6a8c0e1.

Nothing here holds a full Aadhaar number: kind "aadhaar" keeps last4 only (number_enc stays NULL). Numbers and fields are
crypto_store-encrypted; files are encrypted blobs (never in MEDIA_DIR in the clear)."""
from sqlalchemy import String, Text, Integer, BigInteger, Boolean, ForeignKey, JSON, Index, text
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base
from .models import now_ms, nid

DOC_KINDS = ("pan", "aadhaar", "passport", "driving_licence", "voter_id", "gstin", "udyam", "bank", "business_reg", "professional_licence", "charity_reg", "selfie",
             "public_proof", "mcmc_certificate", "regulator_licence", "shop_proof", "fssai", "vehicle_papers", "vehicle_insurance", "vehicle_photos", "teaching_paper")      # R132 screen 16: news or official proof · ECI/MCMC pre-certificate · SEBI, IRDAI or drug licence · screen 8: a small shop's photo with a bill or bank statement
NEVER_NEEDED = ("gstin", "udyam")   # R128 (owner): GST and Udyam are optional only, never asked of everyone
CHECK_KINDS = ("realmark", "maker", "inner_circle", "trusted_business", "seva", "pro", "teacher", "payout", "selling", "job_post", "regulated_ad")
SEAL_TYPES = ("realmark", "maker", "inner_circle", "trusted_business", "seva", "pro", "teacher")      # teacher: only where somebody teaches (teacher_check.py)


class TrustDoc(Base):
    __tablename__ = "trust_docs"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("td"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(24))
    number_enc: Mapped[str | None] = mapped_column(Text, nullable=True)        # NULL for aadhaar
    number_bidx: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)   # PAN / GSTIN only (PII_INDEX_KEY)
    last4: Mapped[str | None] = mapped_column(String(4), nullable=True)
    fields_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    files_enc: Mapped[list] = mapped_column(JSON, default=list)               # encrypted-blob names
    files_purge_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(12), default="added")          # added|in_review|accepted|refused|reupload|expired|withdrawn|old
    reason: Mapped[str] = mapped_column(String(300), default="")
    reupload_due: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    valid_until: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    decided_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    tries: Mapped[int] = mapped_column(Integer, default=0, server_default="0")      # how often this paper was sent back; a mistake of ours doesn't count
    decided_by: Mapped[str | None] = mapped_column(String(40), nullable=True)      # so that a second look is somebody else's
    second_why: Mapped[str | None] = mapped_column(String(300), nullable=True)      # "I think it is right"
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    # old: still valid while the new one is being looked at (renewing, shop papers)
    __table_args__ = (Index("uq_trust_docs_live_kind", "user_id", "kind", unique=True,
                            postgresql_where=text("status NOT IN ('withdrawn', 'refused', 'old')"), sqlite_where=text("status NOT IN ('withdrawn', 'refused', 'old')")),)


class TrustConsent(Base):
    __tablename__ = "trust_consents"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("tc"))
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    subject_ref: Mapped[str] = mapped_column(String(32))
    doc_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    check_id: Mapped[str] = mapped_column(String(40))
    purpose: Mapped[str] = mapped_column(String(40))
    notice_version: Mapped[str] = mapped_column(String(20))
    granted_at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    withdrawn_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    keep_until: Mapped[int | None] = mapped_column(BigInteger, nullable=True, index=True)


class TrustCheck(Base):
    __tablename__ = "trust_checks"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("tk"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(20))
    slab: Mapped[str | None] = mapped_column(String(12), nullable=True)
    scope: Mapped[str] = mapped_column(String(5), default="both")              # glow|hush|both
    docs: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(12), default="in_review")      # in_review|approved|refused|unable|withdrawn|expired
    reason: Mapped[str] = mapped_column(String(300), default="")
    order_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    provider: Mapped[str] = mapped_column(String(20), default="stub")
    provider_ref: Mapped[str | None] = mapped_column(String(80), nullable=True)
    decided_by: Mapped[str | None] = mapped_column(String(120), nullable=True)   # internal only, never sent to the person
    decided_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    __table_args__ = (Index("ix_trust_checks_queue", "status", "at"), Index("ix_trust_checks_user_kind", "user_id", "kind"))


class TrustSeal(Base):
    __tablename__ = "trust_seals"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    type: Mapped[str] = mapped_column(String(20), primary_key=True)
    check_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    plan: Mapped[str] = mapped_column(String(12), default="basic")
    months: Mapped[int] = mapped_column(Integer, default=0)
    scope: Mapped[str] = mapped_column(String(5), default="both")
    from_at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    until: Mapped[int | None] = mapped_column(BigInteger, nullable=True, index=True)
    show_glow: Mapped[bool] = mapped_column(Boolean, default=True)
    show_hush: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String(8), default="active")          # active|lapsed|revoked
    revoked_reason: Mapped[str] = mapped_column(String(300), default="")


class TrustSealOrder(Base):
    """One row per paid order applied to a seal: a webhook replay or a second confirm never extends twice (vibeloop2 Q2-b)."""
    __tablename__ = "trust_seal_orders"
    order_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    type: Mapped[str] = mapped_column(String(20))
    months: Mapped[int] = mapped_column(Integer)
    refunded: Mapped[bool] = mapped_column(Boolean, default=False)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
