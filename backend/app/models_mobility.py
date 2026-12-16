"""Stays, tours and parking places a business lists, and the one request for them or for a vehicle (owner 17 Dec, module 41; mobility.py). Every switch OFF. Paise, whole numbers; LoopVib holds no money."""
from sqlalchemy import BigInteger, Boolean, CheckConstraint, Float, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint, select
from sqlalchemy.orm import Mapped, column_property, mapped_column
from . import models_ads as A
from .db import Base
from .models_shop import _at, _dict, _id, _list, _when, _words

KINDS = ("stay", "tour", "parking")
UNITS = {"stay": ("night",), "tour": ("person",), "parking": ("hour", "day")}
HOLDS = ("yes", "out")                                                   # a place or a vehicle belongs to it
OVER = ("no", "cancelled", "missed", "done")


class TravelListing(Base):
    """`many`: rooms of this kind, seats on one start day, or parking bays. `days`: how long a tour is."""
    __tablename__ = "travel_listings"
    id: Mapped[str] = _id("tli"); org_id: Mapped[str] = mapped_column(ForeignKey("advertisers.id", ondelete="CASCADE"), index=True); kind: Mapped[str] = mapped_column(String(8)); name: Mapped[str] = _words(80); about: Mapped[str] = _words(1000)
    unit: Mapped[str] = mapped_column(String(8)); price_paise: Mapped[int] = mapped_column(BigInteger); many: Mapped[int] = mapped_column(Integer, default=1); guests: Mapped[int] = mapped_column(Integer, default=1); days: Mapped[int] = mapped_column(Integer, default=1)
    starts: Mapped[list] = _list(); closed: Mapped[list] = _list(); includes: Mapped[list] = _list(); pictures: Mapped[list] = _list(); licence: Mapped[str] = _words(60); terms: Mapped[str] = _words(1500); cancel_hours: Mapped[int] = mapped_column(Integer, default=24)
    offer_pct: Mapped[int | None] = mapped_column(Integer, nullable=True); offer_until: Mapped[str | None] = mapped_column(String(10), nullable=True)
    area: Mapped[str] = _words(120); lat: Mapped[float] = mapped_column(Float); lng: Mapped[float] = mapped_column(Float); paused: Mapped[bool] = mapped_column(Boolean, default=False)
    state: Mapped[str] = mapped_column(String(8), default="new"); reason: Mapped[str] = _words(200); at: Mapped[int] = _at(); decided_at: Mapped[int | None] = _when()
    __table_args__ = (Index("ix_travel_listings_state", "state", "at"), Index("ix_travel_listings_place", "state", "kind", "lat", "lng"), CheckConstraint("price_paise > 0 AND many > 0", name="ck_travel_listings"))
TravelListing.owner_id = column_property(select(A.Advertiser.owner_id).where(A.Advertiser.id == TravelListing.org_id).correlate_except(A.Advertiser).scalar_subquery(), deferred=True)      # whose it is (staff_security)


class TravelRequest(Base):
    """One request. `record` is for vehicles: agreement, handing over, return, damage, deposit. `steps` is the history of every change."""
    __tablename__ = "travel_requests"
    id: Mapped[str] = _id("trq"); number: Mapped[str] = mapped_column(String(20), unique=True); user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True); key: Mapped[str] = mapped_column(String(60))
    org_id: Mapped[str] = mapped_column(ForeignKey("advertisers.id", ondelete="CASCADE")); kind: Mapped[str] = mapped_column(String(8)); item_id: Mapped[str] = mapped_column(String(40)); what: Mapped[str] = _words(80)
    from_at: Mapped[int] = mapped_column(BigInteger); until_at: Mapped[int] = mapped_column(BigInteger); many: Mapped[int] = mapped_column(Integer, default=1); people: Mapped[int] = mapped_column(Integer, default=1)
    total_paise: Mapped[int] = mapped_column(BigInteger); deposit_paise: Mapped[int] = mapped_column(BigInteger, default=0); terms: Mapped[str] = _words(1500); cancel_hours: Mapped[int] = mapped_column(Integer, default=24)
    state: Mapped[str] = mapped_column(String(10), default="asked"); state_at: Mapped[int] = _at(); why: Mapped[str] = _words(300); note: Mapped[str] = _words(300); code: Mapped[str | None] = mapped_column(Text, nullable=True); tries: Mapped[int] = mapped_column(Integer, default=0)
    record: Mapped[dict] = _dict(); steps: Mapped[list] = _list(); at: Mapped[int] = _at()
    __table_args__ = (UniqueConstraint("user_id", "key", name="uq_travel_requests_once"), Index("ix_travel_requests_item", "item_id", "state", "from_at"), Index("ix_travel_requests_org", "org_id", "state", "from_at"), Index("ix_travel_requests_clock", "state", "from_at"),
                      CheckConstraint("until_at > from_at AND many > 0", name="ck_travel_requests"))
