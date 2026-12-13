"""LoopVib for Enterprise: the tables (contract: .coord/ENTERPRISE_PREVIEW_13DEC.md). A company IS a business account: ent_companies.id = advertisers.id; its people,
brands, campaigns, wallet and invoices stay in the tables that exist. Money is whole paise (BigInteger). Every row carries the company it belongs to."""
from sqlalchemy import JSON, BigInteger, Boolean, Float, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base
from . import models as M

def _id(p): return mapped_column(String(40), primary_key=True, default=lambda: M.nid(p))
def _s(n, default="", **k): return mapped_column(String(n), default=default, **k)
def _co(): return mapped_column(String(40), index=True)
def _at(): return mapped_column(BigInteger, default=M.now_ms)
def _big(default=0): return mapped_column(BigInteger, default=default)
def _bign(): return mapped_column(BigInteger, nullable=True)
def _js(f=dict): return mapped_column(JSON, default=f)


class EntRequest(Base):
    __tablename__ = "ent_requests"
    id: Mapped[str] = _id("enq"); user_id: Mapped[str] = mapped_column(String(40), index=True)
    company_name: Mapped[str] = _s(120); type: Mapped[str] = _s(12, "other"); brands: Mapped[int] = mapped_column(Integer, default=1); branches: Mapped[int] = mapped_column(Integer, default=1)
    gstin: Mapped[str] = _s(15); email: Mapped[str] = _s(200); need: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = _s(10, "new", index=True); note: Mapped[str] = _s(300)      # new | more | approved | rejected
    company_id: Mapped[str | None] = mapped_column(String(40), nullable=True); by: Mapped[str] = _s(120); at: Mapped[int] = _at()

class EntCompany(Base):
    __tablename__ = "ent_companies"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)                        # = advertisers.id
    type: Mapped[str] = _s(12, "other"); status: Mapped[str] = _s(8, "on", index=True)   # on | frozen | closed
    features: Mapped[dict] = _js(); limits: Mapped[dict] = _js(); settings: Mapped[dict] = _js(); contract: Mapped[dict] = _js()
    support_user: Mapped[str | None] = mapped_column(String(40), nullable=True); at: Mapped[int] = _at()

class EntBranch(Base):
    __tablename__ = "ent_branches"
    id: Mapped[str] = _id("enb"); company_id: Mapped[str] = mapped_column(String(40)); brand_id: Mapped[str] = mapped_column(String(40), index=True)
    code: Mapped[str] = _s(40); name: Mapped[str] = _s(120); zone: Mapped[str] = _s(60); address: Mapped[str] = _s(300); city: Mapped[str] = _s(80); state: Mapped[str] = _s(60); pincode: Mapped[str] = _s(6)
    lat: Mapped[float | None] = mapped_column(Float, nullable=True); lng: Mapped[float | None] = mapped_column(Float, nullable=True); radius_m: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = _s(8, "open"); batch_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True); at: Mapped[int] = _at()      # open | closed | removed
    __table_args__ = (UniqueConstraint("company_id", "code", name="uq_ent_branches_code"), Index("ix_ent_branches_list", "company_id", "name", "id"))

class EntScope(Base):
    """What one person of the company (not its owner or an admin) may see. all: the whole company. Otherwise the filled lists narrow together (brand AND zone AND
    branch). No row, or no list filled: nothing at all, so a forgotten setting never opens the company."""
    __tablename__ = "ent_scopes"
    company_id: Mapped[str] = mapped_column(String(40), primary_key=True); user_id: Mapped[str] = mapped_column(String(40), primary_key=True, index=True)
    all: Mapped[bool] = mapped_column(Boolean, default=False); brand_ids: Mapped[list] = _js(list); branch_ids: Mapped[list] = _js(list); zones: Mapped[list] = _js(list); at: Mapped[int] = _at()

class EntBatch(Base):
    __tablename__ = "ent_batches"
    id: Mapped[str] = _id("ebt"); company_id: Mapped[str] = mapped_column(String(40)); idem: Mapped[str] = _s(60); rows: Mapped[int] = mapped_column(Integer, default=0)
    saved: Mapped[int] = mapped_column(Integer, default=0); user_id: Mapped[str] = _s(40); at: Mapped[int] = _at(); undone_at: Mapped[int | None] = _bign()
    __table_args__ = (UniqueConstraint("company_id", "idem", name="uq_ent_batches_idem"),)

class EntBudget(Base):
    __tablename__ = "ent_budgets"
    id: Mapped[str] = _id("ebg"); company_id: Mapped[str] = mapped_column(String(40)); level: Mapped[str] = _s(8); ref: Mapped[str] = _s(60)      # company | brand | branch | zone
    total: Mapped[int | None] = _bign(); daily: Mapped[int | None] = _bign(); monthly: Mapped[int | None] = _bign()
    spent: Mapped[int] = _big(); day: Mapped[str] = _s(10); spent_day: Mapped[int] = _big(); month: Mapped[str] = _s(7); spent_month: Mapped[int] = _big()
    alert: Mapped[dict] = _js(); at: Mapped[int] = _at()
    __table_args__ = (UniqueConstraint("company_id", "level", "ref", name="uq_ent_budgets_ref"),)

class EntCharge(Base):
    __tablename__ = "ent_charges"
    company_id: Mapped[str] = mapped_column(String(40), primary_key=True); idem: Mapped[str] = mapped_column(String(160), primary_key=True); budget_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    refunded: Mapped[int] = _big(); campaign_id: Mapped[str | None] = mapped_column(String(40), nullable=True); amount: Mapped[int] = _big(); at: Mapped[int] = _at()
    __table_args__ = (Index("ix_ent_charges_campaign", "campaign_id", "at"),)

class EntCampaign(Base):
    __tablename__ = "ent_campaigns"
    id: Mapped[str] = _id("ecp"); company_id: Mapped[str] = _co(); name: Mapped[str] = _s(120); scope: Mapped[dict] = _js(); split: Mapped[str] = _s(8, "brand"); modules: Mapped[list] = _js(list)
    plan: Mapped[dict] = _js(); budget: Mapped[int] = _big(); status: Mapped[str] = _s(10, "draft"); user_id: Mapped[str] = _s(40); approved_by: Mapped[str | None] = mapped_column(String(40), nullable=True); at: Mapped[int] = _at()

class EntCampaignItem(Base):
    __tablename__ = "ent_campaign_items"
    campaign_id: Mapped[str] = mapped_column(String(40), primary_key=True); ent_id: Mapped[str] = mapped_column(String(40), index=True); company_id: Mapped[str] = _co()      # campaign_id = ad_campaigns.id
    brand_id: Mapped[str] = _s(40); branch_id: Mapped[str] = _s(40); zone: Mapped[str] = _s(60)

class EntApproval(Base):
    __tablename__ = "ent_approvals"
    id: Mapped[str] = _id("eap"); company_id: Mapped[str] = _co(); kind: Mapped[str] = _s(12); ref: Mapped[str] = _s(40); amount: Mapped[int] = _big(); data: Mapped[dict] = _js()
    status: Mapped[str] = _s(8, "waiting"); user_id: Mapped[str] = _s(40); decided_by: Mapped[str | None] = mapped_column(String(40), nullable=True); note: Mapped[str] = _s(300); at: Mapped[int] = _at(); decided_at: Mapped[int | None] = _bign()

class EntPrice(Base):
    __tablename__ = "ent_prices"
    id: Mapped[str] = _id("epr"); company_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True); brand_id: Mapped[str] = _s(40); module: Mapped[str] = _s(5); zone: Mapped[str] = _s(60)
    charge: Mapped[str] = _s(8, "branch"); model: Mapped[dict] = _js(); on: Mapped[bool] = mapped_column(Boolean, default=False)
    start_at: Mapped[int | None] = _bign(); end_at: Mapped[int | None] = _bign(); by: Mapped[str] = _s(120); approved_by: Mapped[str] = _s(120); at: Mapped[int] = _at()

class EntDeal(Base):
    __tablename__ = "ent_deals"
    id: Mapped[str] = _id("edl"); company_id: Mapped[str] = _co(); scope: Mapped[dict] = _js(); title: Mapped[str] = _s(120); text: Mapped[str] = _s(500)
    start_at: Mapped[int] = _big(); end_at: Mapped[int] = _big(); cap: Mapped[int] = _big(); used: Mapped[int] = _big(); status: Mapped[str] = _s(10, "draft"); user_id: Mapped[str] = _s(40); at: Mapped[int] = _at()

class EntPayment(Base):
    __tablename__ = "ent_payments"
    id: Mapped[str] = _id("epy"); company_id: Mapped[str] = mapped_column(String(40)); order_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True); total: Mapped[int] = _big(); split: Mapped[dict] = _js()
    po: Mapped[str] = _s(40); status: Mapped[str] = _s(10, "waiting"); idem: Mapped[str] = _s(60); user_id: Mapped[str] = _s(40); at: Mapped[int] = _at()
    __table_args__ = (UniqueConstraint("company_id", "idem", name="uq_ent_payments_idem"),)

class EntActivity(Base):
    __tablename__ = "ent_activity"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True); company_id: Mapped[str] = mapped_column(String(40)); user_id: Mapped[str] = _s(40); who: Mapped[str] = _s(120)
    action: Mapped[str] = _s(40); target: Mapped[str] = _s(60); note: Mapped[str] = _s(300); at: Mapped[int] = _at()
    __table_args__ = (Index("ix_ent_activity_company", "company_id", "id"),)
