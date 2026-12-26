"""The shop's drivers and their jobs (owner yes 16 Dec 2026, shop page "Drivers"). Two tables; vibeloop4 writes the migration (one head for the shop).

Never kept here: a trail of places (only the newest point of a running job, gone at its end), a paper or its number (trust_docs), a buyer's phone. The buyer's address and the
helper's phone are encrypted; the address goes when the job is over and its answer time has passed (shop_drivers.sweep)."""
from sqlalchemy import BigInteger, Boolean, Float, ForeignKey, Index, Integer, JSON, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base
from .models import nid, now_ms

STATES = ("draft", "waiting", "open", "refused", "paused", "blocked")                                # a driver
JOB = ("open", "taken", "picked", "at_door", "delivered", "going_back", "came_back", "cancelled")      # a job
LIVE = ("taken", "picked", "at_door", "going_back")                                                   # only now is a place shared
OVER = ("delivered", "came_back", "cancelled")
WORKS, VEHICLES = ("stores", "food", "parcels", "rides"), ("two", "three", "four", "truck")      # truck: a mini truck for XL parcels (parcelXL, OFF)


class ShopDriver(Base):
    __tablename__ = "shop_drivers"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    state: Mapped[str] = mapped_column(String(10), default="draft")
    vehicle: Mapped[str] = mapped_column(String(8), default="two")
    works: Mapped[list] = mapped_column(JSON, default=list)              # what the person wants to do
    allowed: Mapped[list] = mapped_column(JSON, default=list)            # what staff allowed: jobs come only for these
    pin: Mapped[str] = mapped_column(String(6), default="")              # where they work: the PIN code's own point, never their home
    town: Mapped[str] = mapped_column(String(80), default="")
    state_code: Mapped[str | None] = mapped_column(String(4), nullable=True)
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    km: Mapped[int] = mapped_column(Integer, default=5)
    helper_enc: Mapped[str | None] = mapped_column(Text, nullable=True)  # someone to call in trouble
    store_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)      # a shop's own delivery person: only that shop's jobs, no plan
    on_since: Mapped[int | None] = mapped_column(BigInteger, nullable=True)                  # on duty now
    reason: Mapped[str] = mapped_column(String(300), default="")
    version: Mapped[int] = mapped_column(Integer, default=1)
    sent_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    decided_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    __table_args__ = (Index("ix_shop_drivers_state_sent", "state", "sent_at"), Index("ix_shop_drivers_on", "pin", postgresql_where=text("on_since IS NOT NULL")))


class ShopJob(Base):
    __tablename__ = "shop_jobs"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("sj"))
    order_ref: Mapped[str] = mapped_column(String(60), unique=True)      # the order part it carries: one job for one part
    work: Mapped[str] = mapped_column(String(10))                        # stores | food | parcels | rides
    store_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    sender_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)    # the store's person, or who sends a parcel
    buyer_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    driver_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    state: Mapped[str] = mapped_column(String(12), default="open")
    own_only: Mapped[bool] = mapped_column(Boolean, default=False)       # the store delivers itself
    vehicle: Mapped[str | None] = mapped_column(String(8), nullable=True)                    # only this kind can carry it
    from_name: Mapped[str] = mapped_column(String(120), default="")
    from_addr: Mapped[str] = mapped_column(String(300), default="")
    from_pin: Mapped[str] = mapped_column(String(6), default="")
    from_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    from_lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    to_area: Mapped[str] = mapped_column(String(120), default="")        # what a driver sees before saying yes: the street or area, never the door
    to_enc: Mapped[str | None] = mapped_column(Text, nullable=True)      # name, address, how to deliver
    to_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    to_lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    packets: Mapped[int] = mapped_column(Integer, default=1)
    cash_paise: Mapped[int] = mapped_column(BigInteger, default=0)       # to collect at the door
    cash_taken: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    pay_paise: Mapped[int | None] = mapped_column(BigInteger, nullable=True)                 # what the driver gets; None: not set by the admin
    code_enc: Mapped[str | None] = mapped_column(Text, nullable=True)    # the buyer's delivery code
    tries: Mapped[int] = mapped_column(Integer, default=0)               # wrong codes
    due_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    live: Mapped[dict | None] = mapped_column(JSON, nullable=True)       # {lat, lng, at}: the newest point only
    home: Mapped[dict | None] = mapped_column(JSON, nullable=True)       # nobody at home: {calls, waitUntil, neighbour}
    steps: Mapped[list] = mapped_column(JSON, default=list)              # [{to, at, by}]: the history line of every change
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    over_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    __table_args__ = (Index("ix_shop_jobs_open", "work", "at", postgresql_where=text("state = 'open'")), Index("ix_shop_jobs_driver_over", "driver_id", "over_at"), Index("ix_shop_jobs_state_pin", "state", "from_pin"))
